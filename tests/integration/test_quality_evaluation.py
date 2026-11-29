"""Offline checks for the evaluation utility's source parsing and score claims."""

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class QualityEvaluationTests(unittest.TestCase):
    def test_abstract_excludes_heading_preserves_inline_text_and_paragraph_boundary(self):
        page = _load("prepare_quality_corpus").AbstractPage()
        page.feed('<div class="card-body acl-abstract"><h5>Abstract</h5>'
                  '<div class="acl-markup-paragraphs"><p>First <b>study</b>.</p>'
                  '<p>Second finding.</p></div></div><p>Unrelated footer.</p>')
        text = " ".join("".join(page.abstract_parts).split())
        self.assertEqual(text, "First study. Second finding.")

    def test_matching_quote_in_wrong_field_is_not_semantic_success(self):
        summarize = _load("evaluate_quality").summarize
        result = summarize([{
            "exact_valid_spans": 2, "total_spans": 2,
            "fields": {
                "method": {"predicted_supported": True, "expected_present": True, "verdict": "correct"},
                "results": {"predicted_supported": True, "expected_present": False, "verdict": "wrong_field"},
                "data": {"predicted_supported": False, "expected_present": True, "verdict": "missed"},
                "limitations": {"predicted_supported": False, "expected_present": False, "verdict": "correct_missing"},
            },
        }])
        self.assertEqual(result["exact_valid_spans"], 2)
        self.assertEqual(result["semantic_precision"], .5)
        self.assertEqual(result["semantic_recall"], .5)
        self.assertEqual(result["field_decision_agreement"], .5)
        self.assertEqual(result["incorrect_or_insufficient_supported"], 1)

    def test_abstaining_on_every_field_has_undefined_precision_and_zero_recall(self):
        summarize = _load("evaluate_quality").summarize
        result = summarize([{
            "exact_valid_spans": 0, "total_spans": 0,
            "fields": {
                "method": {"predicted_supported": False, "expected_present": True, "verdict": "missed"},
                "limitations": {"predicted_supported": False, "expected_present": False, "verdict": "correct_missing"},
            },
        }])
        self.assertIsNone(result["semantic_precision"])
        self.assertEqual(result["semantic_recall"], 0)
        self.assertEqual(result["field_decision_agreement"], .5)


if __name__ == "__main__":
    unittest.main()
