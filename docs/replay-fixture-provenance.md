# Offline replay fixture provenance

## Source work

- **Title:** BERGEN: A Benchmarking Library for Retrieval-Augmented Generation
- **Authors:** David Rau, Hervé Déjean, Nadezhda Chirkova, Thibault Formal, Shuai Wang, Stéphane Clinchant, and Vassilina Nikoulina
- **Publication:** Findings of the Association for Computational Linguistics: EMNLP 2024
- **DOI:** `10.18653/v1/2024.findings-emnlp.449`
- **Official record / abstract:** [ACL Anthology 2024.findings-emnlp.449](https://aclanthology.org/2024.findings-emnlp.449/)
- **Rights status:** article-page footer evidence captured 2026-11-28 supports CC BY 4.0 for the documented authored abstract excerpts; see [`evidence/acl-license-footer.md`](../evidence/acl-license-footer.md).
- **G1 status:** `passed` on 2026-11-28 after fresh isolated, pip-free Windows validation on Python 3.11.9 and 3.14.2; see [`evidence/g1-replay.json`](../evidence/g1-replay.json). Rights evidence applies only to the documented authored abstract excerpts.
- **Redistribution:** retain attribution, CC BY 4.0 notice/link, and changes. The repository MIT license does not relicense ACL excerpt content.

## What the fixture contains

The fixture stores only two short, verbatim excerpts from the paper's abstract (25 whitespace-delimited words total) in its canonical segment. The `Research question:` and `Method:` prefixes are curator-added labels, not words from the paper. The fixture does not populate `candidate.abstract` or include the complete abstract. The source locator is `abstract`, and the source URL points to the official record.

The excerpts are attributed author statements used to demonstrate exact-span evidence in a paper directly about RAG evaluation. They are not independent scientific verification. Other fixture records are synthetic and exercise ambiguous identity, unavailable content, and malformed metadata.

## Changes and limits

- Selected two minimal excerpts; did not include the full abstract or paper.
- Added field labels and canonicalized line breaks for deterministic offline replay.
- No PDF was downloaded. Replay uses the checked-in snapshot and makes no network requests.
- Console diagnostics and public G2 evidence omit source excerpts; generated reading-list/brief files remain under ignored local `var/`.
- Redistribution must retain attribution, the CC BY 4.0 license notice/link, and the change description. No ACL endorsement is implied.

## Authoritative rights evidence — accessed 2026-11-28

The controller loaded the official ACL Anthology article record and captured only its footer's copyright/license text and links. The exact footer-only record, capture method, source metadata, scope, attribution, and changes are preserved in [`evidence/acl-license-footer.md`](../evidence/acl-license-footer.md). The article page identifies the 2024 ACL Anthology publication and DOI, and its footer states the post-2016 CC BY 4.0 policy while distinguishing ACL materials from other third-party material. The footer links directly to the Creative Commons Attribution 4.0 deed. The separate `/info/License/` route returned 404 on the access date; the captured evidence relies on the article page's own footer, not that route.

The rights assessment is limited to the two documented authored abstract excerpts. It does not cover any third-party figure, asset, PDF, or full paper. The fixture was not opened to create this capture; the documented scope above is preserved from the pre-existing provenance record. No application network request was made, and both G1 reruns remained offline.
