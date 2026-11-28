"""DOI-first identity with conservative title-assisted review.

Title corroboration requires an exact normalized title, complete nonempty
ordered author tuple and equal four-digit year. Fuzzy titles only propose review.
"""

from dataclasses import dataclass
from difflib import SequenceMatcher
from hashlib import sha256
import re

from papertrail.contracts import Candidate, IdentityDecision, IdentityState


@dataclass(frozen=True)
class IdentityRecord:
    key: str
    candidate: Candidate


def normalize_doi(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip().casefold()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/",
                   "http://dx.doi.org/", "doi:"):
        if value.startswith(prefix):
            value = value[len(prefix):].strip()
            break
    return value if re.fullmatch(r"10\.\d{4,9}/[^\s]+", value) else None


def source_identity(candidate: Candidate) -> tuple[str, str]:
    value = candidate.source_id.strip()
    for prefix in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "arXiv:", "arxiv:"):
        if value.startswith(prefix):
            value = value[len(prefix):]
            break
    match = re.fullmatch(r"(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v([1-9]\d*))?", value)
    if match:
        return "arxiv:" + match[1], "v" + match[2] if match[2] else candidate.source_version
    return candidate.source_id, candidate.source_version


def canonical_key(candidate: Candidate) -> str:
    doi = normalize_doi(candidate.doi)
    basis = "doi:" + doi if doi else "source:" + source_identity(candidate)[0]
    return sha256(basis.encode("utf-8")).hexdigest()


def _text(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def _year(candidate):
    value = candidate.published_date or ""
    return value[:4] if re.match(r"^\d{4}(?:-|$)", value) else None


def resolve_identity(candidate: Candidate, records) -> IdentityDecision:
    records = tuple(records)
    doi = normalize_doi(candidate.doi)
    base, version = source_identity(candidate)
    if candidate.doi and doi is None:
        return IdentityDecision(IdentityState.AMBIGUOUS, reason_code="invalid_doi")
    doi_matches = [r for r in records if doi and normalize_doi(r.candidate.doi) == doi]
    source_matches = [r for r in records if source_identity(r.candidate)[0] == base]
    matched = doi_matches + source_matches
    keys = tuple(sorted({r.key for r in matched}))
    if len(keys) > 1 or any(doi and normalize_doi(r.candidate.doi) not in (None, doi)
                            for r in source_matches):
        return IdentityDecision(IdentityState.CONFLICT, keys, "identity_conflict")
    if matched:
        same = [r.candidate for r in matched if source_identity(r.candidate) == (base, version)]
        if same:
            if any(candidate.provenance_digest and old.provenance_digest and
                   candidate.provenance_digest != old.provenance_digest for old in same):
                return IdentityDecision(IdentityState.CONFLICT, keys, "version_content_conflict")
            return IdentityDecision(IdentityState.DUPLICATE, keys, "known_version")
        if source_matches:
            known = [source_identity(r.candidate)[1] for r in source_matches]
            if re.fullmatch(r"v[1-9]\d*", version) and all(re.fullmatch(r"v[1-9]\d*", v) for v in known):
                state = IdentityState.REVISION if int(version[1:]) > max(int(v[1:]) for v in known) else IdentityState.AMBIGUOUS
                return IdentityDecision(state, keys, "source_revision" if state is IdentityState.REVISION else "older_version")
            return IdentityDecision(IdentityState.AMBIGUOUS, keys, "unknown_version")
        return IdentityDecision(IdentityState.DUPLICATE, keys, "doi_match")
    suggestions = []
    for record in records:
        old = record.candidate
        if SequenceMatcher(None, _text(candidate.title), _text(old.title)).ratio() < .92:
            continue
        suggestions.append(record.key)
        if doi and normalize_doi(old.doi) and doi != normalize_doi(old.doi):
            return IdentityDecision(IdentityState.CONFLICT, (record.key,), "title_doi_conflict")
    if suggestions:
        keys = tuple(sorted(set(suggestions)))
        corroborated = [r for r in records if r.key in keys and
                        _text(candidate.title) == _text(r.candidate.title) and
                        candidate.authors and all(map(_text, candidate.authors)) and
                        bool(_text(candidate.title)) and
                        tuple(map(_text, candidate.authors)) == tuple(map(_text, r.candidate.authors)) and
                        _year(candidate) is not None and _year(candidate) == _year(r.candidate)]
        if len(keys) == 1 and corroborated:
            return IdentityDecision(IdentityState.DUPLICATE, keys, "title_corroborated")
        return IdentityDecision(IdentityState.AMBIGUOUS, keys, "title_suggestion")
    return IdentityDecision(IdentityState.NEW, (canonical_key(candidate),), "new_identity")
