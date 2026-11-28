from dataclasses import replace
from hashlib import sha256
import html
import re
import unittest
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import CanonicalSegment, ItemOutcome, ItemState, RunConfig, RunState
from papertrail.workflow import SQLiteStore
from papertrail.workflow.render import _text, render_run
from tests.workflow.helpers import candidate, document, extraction, temporary_state


class RenderingTests(unittest.TestCase):
    def test_untrusted_text_is_inert_and_display_preserving(self):
        payloads = (
            "![synthetic](https://pixel.invalid/track)",
            "[synthetic](https://link.invalid/path)",
            "[synthetic][ref]\n[ref]: https://link.invalid/path",
            "# Synthetic heading\r\n> Synthetic quote\n---",
            "`synthetic` ``code`` *emphasis* __strong__ ~~strike~~",
            "\\![synthetic](https://pixel.invalid/track)",
            '<img src="https://pixel.invalid/track"> & &#33; &#x5b;',
            "https://link.invalid/path www.link.invalid synthetic@mail.invalid",
            "| synthetic | table |\n| --- | --- |",
            "line\rbreak\nnext\tcolumn\u2028last",
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                escaped = _text(payload)
                for delimiter in "\\`*_{}[]()#+-.!|~:=@<>\r\n\t\u2028":
                    self.assertNotIn(delimiter, re.sub(r"&#[0-9]+;", "", escaped))
                expected = payload.replace("\r", " ").replace("\n", " ")
                expected = expected.replace("\t", " ").replace("\u2028", " ")
                self.assertEqual(html.unescape(escaped), expected)
        self.assertEqual(_text("test_line_1"), "test_line_1")
        self.assertEqual(_text('<synthetic> & "quoted"'),
                         '&lt;synthetic&gt; &amp; &quot;quoted&quot;')

    def test_supported_source_quote_cannot_inject_links_or_images(self):
        payload = "![synthetic](https://pixel.invalid/track) [study](https://link.invalid/path)"
        safe = ("&#33;&#91;synthetic&#93;&#40;https&#58;//pixel&#46;invalid/track&#41; "
                "&#91;study&#93;&#40;https&#58;//link&#46;invalid/path&#41;")
        with temporary_state() as root:
            store = SQLiteStore(root)
            run_id = store.start_run(RunConfig("topic", "query", state_root=root))
            paper = candidate()
            doc = replace(document(paper), digest=sha256(payload.encode()).hexdigest(),
                          segments=(CanonicalSegment("test_line_1", payload),))
            evidence = extraction(doc)
            span = evidence.research_question.spans[0]
            self.assertEqual(span.quote, doc.segments[0].text[span.start:span.end])
            store.record_item(run_id, ItemOutcome("item_0", ItemState.ADDED, "validated", store.resolve(paper)),
                              doc, evidence)
            reading = render_run(store, run_id)[0].read_text(encoding="utf-8")
            self.assertNotIn("![", reading)
            self.assertNotIn("](", reading)
            self.assertEqual(reading.count("> " + safe + "\n"), 5)
            self.assertEqual(html.unescape(safe), payload)

    def test_source_metadata_and_urls_cannot_inject_links_or_images(self):
        payload = "![synthetic](https://pixel.invalid/track) [study](https://link.invalid/path)"
        safe = ("&#33;&#91;synthetic&#93;&#40;https&#58;//pixel&#46;invalid/track&#41; "
                "&#91;study&#93;&#40;https&#58;//link&#46;invalid/path&#41;")
        with temporary_state() as root:
            store = SQLiteStore(root)
            run_id = store.start_run(RunConfig("topic", "query", state_root=root))
            paper = replace(candidate(), title=payload, source_id=payload,
                            source_version=payload, source_url=payload)
            doc = document(paper)
            store.record_item(run_id, ItemOutcome("item_0", ItemState.ADDED, "validated", store.resolve(paper)),
                              doc, extraction(doc))
            reading = render_run(store, run_id)[0].read_text(encoding="utf-8")
            self.assertNotIn("![", reading)
            self.assertNotIn("](", reading)
            for prefix in ("## ", "Source: ", "Version: ", "Source URL: "):
                self.assertIn(prefix + safe + "\n", reading)
            self.assertEqual(reading.count("Source URL: " + safe + "\n"), 6)
            self.assertEqual(html.unescape(safe), payload)

    def test_failed_replace_preserves_previous_reading_output(self):
        with temporary_state() as root:
            store = SQLiteStore(root)
            run_id = store.start_run(RunConfig("topic", "query", state_root=root))
            paper = candidate()
            doc = document(paper)
            outcome = ItemOutcome("item_0", ItemState.ADDED, "validated", store.resolve(paper))
            store.record_item(run_id, outcome, doc, extraction(doc))
            path = root / "reading-list.md"
            path.write_text("previous snapshot", encoding="utf-8")
            with patch("papertrail.workflow.render.os.replace", side_effect=OSError("synthetic")):
                with self.assertRaises(OSError):
                    render_run(store, run_id)
            self.assertEqual(path.read_text(encoding="utf-8"), "previous snapshot")
            self.assertFalse(list(root.glob(".*.tmp")))
            self.assertEqual(len(store.committed_records()), 1)

    def test_link_checks_execute_even_when_host_cannot_create_symlinks(self):
        with temporary_state() as root:
            store = SQLiteStore(root)
            link = root / "linked"
            original = type(root).is_symlink
            with patch.object(type(root), "is_symlink", lambda path: path == link or original(path)):
                with self.assertRaises(ValueError):
                    store.confined_path("linked/output.md")
                with self.assertRaises(ValueError):
                    SQLiteStore(link)

    def test_outputs_are_from_committed_evidence_not_caller_memory(self):
        with temporary_state() as root:
            store = SQLiteStore(root)
            run_id = store.start_run(RunConfig("topic", "query", state_root=root))
            paper = candidate(title="<script>Synthetic title</script>")
            doc = document(paper)
            store.record_item(run_id, ItemOutcome("item_0", ItemState.ADDED, "validated", store.resolve(paper)),
                              doc, extraction(doc))
            store.finish_run(run_id, RunState.SUCCEEDED)
            paths = render_run(SQLiteStore(root), run_id)
            reading = paths[0].read_text(encoding="utf-8")
            self.assertNotIn("<script>", reading)
            self.assertIn("&lt;script&gt;", reading)
            self.assertIn("Acquisition: replay", reading)
            self.assertIn("test_line_1", reading)
