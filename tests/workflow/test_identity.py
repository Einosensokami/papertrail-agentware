import unittest
from dataclasses import replace

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import IdentityState
from papertrail.workflow.identity import IdentityRecord, normalize_doi, resolve_identity, source_identity
from tests.workflow.helpers import candidate


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.paper = candidate(doi="10.1234/ABC", authors=("A. Writer",), published_date="2026-01-02")
        self.records = [IdentityRecord("canonical", self.paper)]

    def resolve(self, paper, state):
        decision = resolve_identity(paper, self.records)
        self.assertEqual(decision.state, state)
        return decision

    def test_doi_normalization_is_conservative(self):
        for value in (" DOI: 10.1234/ABC ", "https://doi.org/10.1234/aBc",
                      "http://dx.doi.org/10.1234/ABC"):
            self.assertEqual(normalize_doi(value), "10.1234/abc")
        self.assertIsNone(normalize_doi("10.1234/a b"))
        self.assertIsNone(normalize_doi("arbitrary text"))
        self.assertEqual(normalize_doi("10.1234/a."), "10.1234/a.")

    def test_new_and_doi_first_duplicate(self):
        self.assertEqual(resolve_identity(self.paper, ()).state, IdentityState.NEW)
        self.resolve(replace(self.paper, source_id="another", title="Different metadata",
                             doi="https://doi.org/10.1234/abc"), IdentityState.DUPLICATE)

    def test_source_revision_and_retained_old_version(self):
        revised = replace(self.paper, source_id="https://arxiv.org/abs/2611.00001v2", source_version="v2")
        self.resolve(revised, IdentityState.REVISION)
        self.records.append(IdentityRecord("canonical", revised))
        self.resolve(self.paper, IdentityState.DUPLICATE)
        self.resolve(replace(revised, source_id="arxiv:2611.00001v3", source_version="v3"), IdentityState.REVISION)

    def test_unknown_or_older_unseen_versions_need_review(self):
        self.records = [IdentityRecord("canonical", replace(self.paper, source_id="arxiv:2611.00001v3"))]
        self.resolve(self.paper, IdentityState.AMBIGUOUS)
        self.resolve(replace(self.paper, source_id="arxiv:2611.00001", source_version="unknown"), IdentityState.AMBIGUOUS)

    def test_doi_source_split_and_changed_doi_are_conflicts(self):
        other = candidate("arxiv:2611.00002v1", "Other work", doi="10.1234/other")
        self.records.append(IdentityRecord("other", other))
        self.resolve(replace(self.paper, doi=other.doi), IdentityState.CONFLICT)
        self.resolve(replace(self.paper, doi="10.1234/changed"), IdentityState.CONFLICT)

    def test_same_version_changed_digest_is_conflict(self):
        self.records = [IdentityRecord("canonical", replace(self.paper, provenance_digest="old"))]
        self.resolve(replace(self.paper, provenance_digest="new"), IdentityState.CONFLICT)

    def test_title_needs_authors_and_year(self):
        new = replace(self.paper, source_id="other", doi=None)
        self.resolve(new, IdentityState.DUPLICATE)
        self.resolve(replace(new, authors=()), IdentityState.AMBIGUOUS)
        self.resolve(replace(new, published_date=None), IdentityState.AMBIGUOUS)
        self.resolve(replace(new, title="Synthetic retrieval studies"), IdentityState.AMBIGUOUS)
        self.resolve(replace(new, doi="10.1234/different"), IdentityState.CONFLICT)
        self.resolve(replace(new, doi="invalid"), IdentityState.AMBIGUOUS)

    def test_multiple_title_matches_stay_ambiguous(self):
        self.records.append(IdentityRecord("another", replace(self.paper, source_id="different")))
        self.resolve(replace(self.paper, source_id="other", doi=None), IdentityState.AMBIGUOUS)

    def test_source_base_supports_old_and_new_arxiv_ids(self):
        self.assertEqual(source_identity(candidate("https://arxiv.org/abs/2611.00001v2")),
                         ("arxiv:2611.00001", "v2"))
        self.assertEqual(source_identity(candidate("arXiv:cs/0601001v2")),
                         ("arxiv:cs/0601001", "v2"))

    def test_empty_normalized_authors_cannot_corroborate(self):
        from dataclasses import replace
        old = replace(self.paper, authors=("...",))
        self.records = [IdentityRecord("canonical", old)]
        self.resolve(replace(old, source_id="other", doi=None), IdentityState.AMBIGUOUS)
