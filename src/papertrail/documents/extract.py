"""Conservative label-based proposals; validate independently before storing.

Only explicit single-line labels with narrow author-claim cues are recognized.
No inference, instruction execution, or scientific verification occurs.
"""

import re

from papertrail.contracts import (
    Availability, Cancellation, Document, EvidenceState, FieldEvidence, PaperExtraction, SourceSpan,
)
from papertrail.documents.evidence import FIELDS, MAX_SEGMENTS, MAX_TEXT_CHARS

_LABELS = {
    "research question": ("research_question", ("we ask whether ", "we investigate whether ", "in this work, we study ")),
    "method": ("method", ("we use ", "we propose ", "we compare ", "we benchmark ")),
    "data": ("data", ("we evaluate on ", "we use ", "our dataset ")),
    "results": ("results", ("we find ", "we observe ", "our results show ")),
    "limitations": ("limitations", ("our study is limited ", "we did not ", "we only ")),
}
_LINE = re.compile(r"(?im)^[ \t]*(research question|method|data|results|limitations)[ \t]*:[ \t]*(\S[^\r\n]*)", re.ASCII)


class DeterministicExtractor:
    def extract(self, document: Document, cancel: Cancellation) -> PaperExtraction:
        cancel.raise_if_cancelled()
        if (len(document.segments) > MAX_SEGMENTS or
                sum(len(s.text) for s in document.segments) > MAX_TEXT_CHARS):
            raise ValueError("document_limit")
        matches = {name: [] for name in FIELDS}
        if document.availability is not Availability.UNAVAILABLE:
            for segment in document.segments:
                cancel.raise_if_cancelled()
                for match in _LINE.finditer(segment.text):
                    cancel.raise_if_cancelled()
                    name, cues = _LABELS[match.group(1).lower()]
                    start = match.start(2)
                    quote = match.group(2).rstrip()
                    span = None
                    if (quote.lower().startswith(cues) and len(quote) <= 4000 and
                            document.candidate.source_url and document.digest):
                        span = SourceSpan(document.digest, document.candidate.source_id,
                                          document.candidate.source_url, segment.locator,
                                          start, start + len(quote), quote)
                    if len(matches[name]) < 2:
                        matches[name].append(span)
        fields = {}
        for name in FIELDS:
            cancel.raise_if_cancelled()
            proposals = matches[name]
            if len(proposals) == 1 and proposals[0] is not None:
                fields[name] = FieldEvidence(EvidenceState.SUPPORTED, (proposals[0],), "author_claim")
            elif proposals:
                fields[name] = FieldEvidence(EvidenceState.AMBIGUOUS, reason="uncertain_field")
            else:
                fields[name] = FieldEvidence(reason="no_explicit_evidence")
        return PaperExtraction(**fields, version="deterministic_labels_v1")
