"""Bounded arXiv Atom discovery. Fetch uses only the cached response."""
from datetime import datetime, timezone
import hashlib
import re
import time
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from papertrail.contracts import (
    AcquisitionMode, Availability, Candidate, CanonicalSegment, CancelledError,
    DiscoveryBatch, Document, RecordIssue,
)
from .evidence import document_digest
from . import network

FROZEN_QUERY = network.FROZEN_QUERY
ENDPOINT = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
PARSER_ERRORS = frozenset({"invalid_utf8", "xml_encoding", "xml_declaration",
                          "malformed_xml", "xml_limit", "invalid_feed",
                          "invalid_record", "duplicate_source", "live_bounds",
                          "request_budget", "unknown_candidate", "config_mismatch"})
ID = re.compile(r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z][a-z0-9.-]{0,31}/[0-9]{7})(?:v[1-9][0-9]{0,3})?\Z", re.ASCII)


class ArxivError(ValueError):
    def __init__(self, code):
        self.code = code if code in PARSER_ERRORS else "invalid_feed"
        super().__init__(self.code)


def validate_config(config):
    if (config.acquisition_mode is not AcquisitionMode.LIVE or
            config.query != FROZEN_QUERY or config.max_items != 3 or
            config.timeout_seconds != 10 or config.deadline_seconds != 15 or
            config.max_bytes > 2_000_000 or config.max_text_chars > 200_000):
        raise ArxivError("live_bounds")


def request_url(config):
    validate_config(config)
    return ENDPOINT + "?" + urlencode({"search_query": config.query, "start": 0, "max_results": 3})


def _field(entry, tag, limit, required=False):
    elements = entry.findall(tag)
    if len(elements) > 1:
        raise ArxivError("invalid_record")
    if not elements:
        if required:
            raise ArxivError("invalid_record")
        return None
    node = elements[0]
    value = (node.text or "").strip()
    if len(node) or len(value) > limit or any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise ArxivError("invalid_record")
    if not value:
        if required:
            raise ArxivError("invalid_record")
        return None
    return value


def _candidate(entry, config, digest):
    identifier = _field(entry, ATOM + "id", 200, True)
    # Atom identifiers are data only. Never open any supplied link, even PDFs.
    match = re.fullmatch(r"https?://arxiv\.org/abs/(.+)", identifier, re.ASCII)
    if not match or not ID.fullmatch(match[1]):
        raise ArxivError("invalid_record")
    identifier = match[1]
    version = re.search(r"v([1-9][0-9]{0,3})$", identifier)
    authors = entry.findall(ATOM + "author")
    if len(authors) > 64:
        raise ArxivError("invalid_record")
    url = "https://arxiv.org/abs/" + identifier
    return Candidate(
        source_id="arxiv:" + identifier,
        source_version="v" + version[1] if version else "unknown",
        title=_field(entry, ATOM + "title", 1000, True),
        abstract=_field(entry, ATOM + "summary", min(config.max_text_chars, 200_000)),
        doi=_field(entry, ARXIV + "doi", 300),
        published_date=_field(entry, ATOM + "published", 64),
        authors=tuple(_field(author, ATOM + "name", 300, True) for author in authors),
        source_url=url, urls=(url,), provenance_digest=digest,
    )


def parse_atom(payload, config, cancel, deadline, metrics):
    network.check(cancel, deadline)
    if len(payload) > config.max_bytes:
        raise network.NetworkError("response_byte_limit")
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeError:
        raise ArxivError("invalid_utf8") from None
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.I):
        raise ArxivError("xml_declaration")
    declaration = re.match(r"\ufeff?<\?xml\s+([^?]*)\?>", text)
    if declaration:
        encoding = re.search(r"encoding\s*=\s*['\"]([^'\"]+)['\"]", declaration[1], re.I)
        if encoding and encoding[1].lower() != "utf-8":
            raise ArxivError("xml_encoding")
    digest = "sha256:" + hashlib.sha256(payload).hexdigest()
    metrics["digest"] = digest
    parser = ET.XMLPullParser(events=("start", "end"))
    root = None
    depth = nodes = chars = 0
    try:
        for offset in range(0, len(text), 4096):
            network.check(cancel, deadline)
            parser.feed(text[offset:offset + 4096])
            for event, node in parser.read_events():
                if event == "start":
                    if root is None:
                        root = node
                    depth += 1
                    nodes += 1
                    if depth > 16 or nodes > 4096 or len(node.attrib) > 16:
                        raise ArxivError("xml_limit")
                else:
                    depth -= 1
                    chars += len(node.text or "") + len(node.tail or "")
                    chars += sum(len(k) + len(v) for k, v in node.attrib.items())
                    if chars > min(config.max_text_chars, 200_000):
                        raise ArxivError("xml_limit")
        parser.close()
    except ET.ParseError:
        raise ArxivError("malformed_xml") from None
    network.check(cancel, deadline)
    if root is None or root.tag != ATOM + "feed":
        raise ArxivError("invalid_feed")
    records = root.findall(ATOM + "entry")
    metrics["result_count"] = len(records)
    candidates, issues = [], []
    for index, entry in enumerate(records[:3]):
        network.check(cancel, deadline)
        try:
            candidate = _candidate(entry, config, digest)
            if any(c.source_id == candidate.source_id for c in candidates):
                raise ArxivError("duplicate_source")
            candidates.append(candidate)
        except (ValueError, TypeError):
            issues.append(RecordIssue("invalid_record", index))
    metrics["candidate_count"] = len(candidates)
    metrics["rejection_count"] = len(issues)
    metrics["truncated"] = len(records) > 3
    return DiscoveryBatch("arxiv", "atom_v1", tuple(candidates), tuple(issues), len(records) > 3)


class ArxivAcquisition:
    def __init__(self):
        self._attempted = False
        self._config = None
        self._candidates = ()
        self._deadline = None
        self.metrics = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "query": FROZEN_QUERY, "endpoint": ENDPOINT,
            "provenance": "arxiv_legacy_atom_metadata",
            "status": "not_run", "error_code": None, "request_count": 0,
            "http_status": None, "byte_count": 0, "result_count": 0,
            "candidate_count": 0, "rejection_count": 0, "digest": None,
            "truncated": False, "bounds": {"max_items": 3, "max_requests": 1,
                "retries": 0, "request_timeout_seconds": 10, "deadline_seconds": 15,
                "response_byte_cap": None},
        }

    def discover(self, config, cancel):
        self._config = None
        self._candidates = ()
        if self._attempted:
            raise ArxivError("request_budget")
        validate_config(config)
        self._attempted = True
        self.metrics["bounds"]["response_byte_cap"] = config.max_bytes
        self._deadline = time.monotonic() + config.deadline_seconds
        self.metrics["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        try:
            with network.coordinated(cancel, self._deadline):
                payload = network.bounded_request(request_url(config), config.max_bytes,
                                                  cancel, self._deadline, self.metrics)
            batch = parse_atom(payload, config, cancel, self._deadline, self.metrics)
            self._candidates = batch.candidates
            self._config = config
            self.metrics["status"] = "partial" if batch.issues or batch.truncated else "metadata_ok"
            return batch
        except CancelledError:
            self.metrics.update(status="cancelled", error_code="cancelled")
            raise
        except Exception as exc:
            code = exc.code if isinstance(exc, (ArxivError, network.NetworkError)) else "acquisition_failed"
            self.metrics.update(status="blocked", error_code=code)
            raise

    def fetch(self, candidate, config, cancel):
        network.check(cancel, self._deadline or 0)
        if config != self._config:
            raise ArxivError("config_mismatch")
        if candidate not in self._candidates:
            raise ArxivError("unknown_candidate")
        segments = (CanonicalSegment("abstract", candidate.abstract),) if candidate.abstract else ()
        return Document(candidate, Availability.ABSTRACT_ONLY if segments else Availability.UNAVAILABLE,
                        document_digest(segments), segments)
