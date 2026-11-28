"""Original synthetic workflow fakes; no fixture or network dependencies."""

from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from papertrail.contracts import (
    Availability, CanonicalSegment, Candidate, DiscoveryBatch, Document,
    EvidenceState, FieldEvidence, PaperExtraction, SourceSpan,
)


@contextmanager
def temporary_state():
    # Python 3.13+ on Windows gives mkdir(mode=0o700) a private ACL which can
    # exclude the managed sandbox identity. These test-only, non-secret temp
    # directories inherit repository ACLs instead. Production uses no patch.
    original = os.mkdir
    with patch("os.mkdir", lambda path, mode=0o777, **kwargs:
               original(path, 0o777 if os.name == "nt" else mode, **kwargs)):
        temporary = tempfile.TemporaryDirectory(prefix="state_", dir=Path(__file__).parent)
    try:
        yield Path(temporary.name)
    finally:
        temporary.cleanup()


def candidate(source="arxiv:2611.00001v1", title="Synthetic retrieval study", **kwargs):
    return Candidate(source, title, source_version="v1",
                     source_url="https://example.test/abstract", **kwargs)


def document(paper, availability=Availability.FULLTEXT):
    text = "Authors ask how retrieval helps. Authors report an improvement."
    return Document(paper, availability, sha256(text.encode()).hexdigest(),
                    (CanonicalSegment("test_line_1", text),))


def extraction(doc):
    text = doc.segments[0].text
    span = SourceSpan(doc.digest, doc.candidate.source_id, doc.candidate.source_url,
                      "test_line_1", 0, len(text), text)
    evidence = FieldEvidence(EvidenceState.SUPPORTED, (span,))
    return PaperExtraction(evidence, evidence, evidence, evidence, evidence)


class Acquisition:
    def __init__(self, candidates=(), issues=(), truncated=False):
        self.candidates = tuple(candidates)
        self.issues = tuple(issues)
        self.truncated = truncated
        self.fetches = []

    def discover(self, config, cancel):
        cancel.raise_if_cancelled()
        return DiscoveryBatch("synthetic", "v1", self.candidates, self.issues, self.truncated)

    def fetch(self, paper, config, cancel):
        cancel.raise_if_cancelled()
        self.fetches.append(paper.source_id)
        return document(paper)


class Extractor:
    def extract(self, doc, cancel):
        cancel.raise_if_cancelled()
        return extraction(doc)


class Validator:
    def validate(self, doc, result):
        return []
