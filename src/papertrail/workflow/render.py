"""Atomic private Markdown snapshots generated solely from committed records.

Validated quotes belong in private reading outputs, never diagnostic exports.
Each file replacement is atomic; the two outputs are not a multi-file transaction.
"""

import html
import json
import os
from pathlib import Path
from uuid import uuid4

from .store import FIELDS


def _text(value):
    """Render untrusted values as one line of literal Markdown text."""
    # Character references display punctuation without making it Markdown syntax.
    # Include URL/email delimiters to prevent automatic links in Markdown viewers.
    punctuation = "\\`*_{}[]()#+-.!|~:=@"
    whitespace = "\r\n\t\v\f\x1c\x1d\x1e\x85\u2028\u2029"
    text = str(value)
    escaped = []
    for index, char in enumerate(text):
        # Markdown does not treat intraword underscores as emphasis delimiters.
        intraword = (char == "_" and 0 < index < len(text) - 1
                     and text[index - 1].isalnum() and text[index + 1].isalnum())
        if char in whitespace:
            escaped.append(" ")
        elif char in punctuation and not intraword:
            escaped.append(f"&#{ord(char)};")
        else:
            escaped.append(html.escape(char, quote=True))
    return "".join(escaped)


def _atomic_write(store, relative, content):
    path = store.confined_path(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path = store.confined_path(relative)
    temporary = path.with_name("." + uuid4().hex + ".tmp")
    store.confined_path(temporary.relative_to(store.root))
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        store.confined_path(relative)
        store.confined_path(temporary.relative_to(store.root))
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            store.confined_path(temporary.relative_to(store.root))
            temporary.unlink()
    return path


def render_run(store, run_id):
    """Return confined paths; never accept a source-derived output destination."""
    summary = store.get_summary(run_id)
    records = store.committed_records()
    lines = ["# PaperTrail private reading list", "",
             "Validated excerpts are author claims, not independent verification.", ""]
    for row in records:
        candidate = json.loads(row["candidate"])
        document = json.loads(row["document"])
        extraction = json.loads(row["extraction"])
        lines.extend([
            "## " + _text(candidate["title"]), "",
            "Source: " + _text(candidate["source_id"]),
            "Version: " + _text(row["source_version"]),
            "Acquisition: " + json.loads(row["run_config"])["acquisition_mode"],
            "Coverage: " + _text(document["availability"]),
            "Extraction: " + _text(extraction["mode"]) + " / " + _text(extraction["version"]),
        ])
        if extraction["fallback_reason"]:
            lines.append("Fallback: " + _text(extraction["fallback_reason"]))
        if candidate["source_url"]:
            lines.append("Source URL: " + _text(candidate["source_url"]))
        lines.append("")
        for name in FIELDS:
            field = extraction[name]
            lines.extend(["### " + name + ": " + field["state"], ""])
            for span in field["spans"]:
                lines.extend([
                    "> " + _text(span["quote"]), "",
                    "Locator: " + _text(span["locator"]) +
                    " [" + str(span["start"]) + ":" + str(span["end"]) + "]",
                    "Digest: " + _text(span["document_digest"]),
                    "Source URL: " + _text(span["source_url"]), "",
                ])
    brief = [
        "# PaperTrail committed item snapshot", "",
        "Run: " + summary.run_id,
        "Acquisition: " + summary.acquisition_mode.value,
        "Requested extraction: " + summary.extraction_mode.value,
        "Terminal run state and run-level issues are available in persisted status.",
        "This snapshot contains committed outcomes only.", "",
    ]
    for state, count in summary.counts:
        brief.append(state + ": " + str(count))
    brief.append("")
    for outcome in store.get_outcomes(run_id):
        brief.append("- " + _text(outcome.record_id) + ": " + outcome.state.value +
                     " (" + _text(outcome.reason_code) + ")")
    reading = _atomic_write(store, Path("reading-list.md"), "\n".join(lines) + "\n")
    brief_path = store.brief_path(run_id)
    brief_output = _atomic_write(store, brief_path.relative_to(store.root), "\n".join(brief) + "\n")
    return reading, brief_output
