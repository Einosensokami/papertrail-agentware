"""Fetch allowlisted ACL abstract pages for a private, natural-text evaluation.

This is an operator evaluation utility, not PaperTrail live discovery. It never
requests arXiv or PDFs. Cached HTML and source text stay in ignored var/.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]
PAPERS = (
    "2024.findings-emnlp.449",  # BERGEN
    "2024.eacl-demo.16",       # RAGAs
    "2024.naacl-long.20",      # ARES
    "2024.acl-long.585",       # RAGTruth
    "2024.tacl-1.9",           # Lost in the Middle
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AbstractPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, list[str]] = {}
        self.abstract_parts: list[str] = []
        self.depth = 0
        self.in_heading = False
        self.license_links: list[str] = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "meta" and attr.get("name") and attr.get("content"):
            self.meta.setdefault(attr["name"], []).append(attr["content"])
        if tag == "a" and "creativecommons.org/licenses/" in attr.get("href", ""):
            self.license_links.append(attr["href"])
        if self.depth:
            if tag == "h5":
                self.in_heading = True
            if tag not in ("br", "hr", "img", "input", "meta", "link"):
                self.depth += 1
        elif "acl-abstract" in attr.get("class", "").split():
            self.depth = 1

    def handle_endtag(self, tag):
        if tag == "h5":
            self.in_heading = False
        if self.depth and tag == "p":
            self.abstract_parts.append("\n")
        if self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth and not self.in_heading:
            self.abstract_parts.append(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="var/quality-eval")
    parser.add_argument("--fetch", action="store_true", help="Explicitly allow up to five ACL HTTPS GETs")
    parser.add_argument("--paper", action="append", choices=(*PAPERS, "2024.findings-acl.890"), help="Optional fixed-allowlist subset; default is the five-paper quality corpus")
    args = parser.parse_args()
    output = (ROOT / args.output_dir).resolve()
    if not output.is_relative_to(ROOT / "var"):
        parser.error("output must remain under var/")
    output.mkdir(parents=True, exist_ok=True)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    records, sources = [], []
    requests = 0
    papers = args.paper or PAPERS
    if len(papers) > 5 or len(set(papers)) != len(papers):
        parser.error("choose one to five distinct allowlisted papers")
    for paper in papers:
        url = f"https://aclanthology.org/{paper}/"
        cache = output / f"{paper}.html"
        if not cache.exists():
            if not args.fetch:
                parser.error("missing cache; --fetch is required for source access")
            request = Request(url, headers={"User-Agent": "PaperTrail-Quality-Evaluation/1.0"})
            with opener.open(request, timeout=15) as response:
                raw = response.read(2_000_001)
            requests += 1
            if len(raw) > 2_000_000:
                raise ValueError("source_page_limit")
            cache.write_bytes(raw)
        raw = cache.read_bytes()
        page = AbstractPage()
        page.feed(raw.decode("utf-8"))
        abstract = " ".join("".join(page.abstract_parts).split())
        title = page.meta.get("citation_title", [None])[0]
        if not title or not abstract or not page.license_links:
            raise ValueError("missing_title_abstract_or_license")
        record = {
            "source_id": "acl:" + paper,
            "title": title,
            "source_url": url,
            "source_version": "abstract_snapshot_20261129",
            "authors": page.meta.get("citation_author", []),
            "abstract": abstract,
        }
        if page.meta.get("citation_doi"):
            record["doi"] = page.meta["citation_doi"][0]
        records.append(record)
        sources.append({
            "source_id": record["source_id"], "title": title, "source_url": url,
            "authors": record["authors"],
            "license_links": sorted(set(page.license_links)),
            "html_sha256": hashlib.sha256(raw).hexdigest(),
            "abstract_sha256": hashlib.sha256(abstract.encode()).hexdigest(),
            "abstract_characters": len(abstract),
            "modification": "HTML text decoded and whitespace collapsed; no labels added or prose rewritten",
        })
    (output / "corpus.json").write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest = {
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "purposively selected natural English abstracts; not full papers or a representative benchmark",
        "application_arxiv_requests": 0,
        "source_page_gets_this_invocation": requests,
        "papers": sources,
    }
    (output / "sources.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"papers": len(records), "source_page_gets": requests, "corpus": str(output.relative_to(ROOT) / "corpus.json")}))


if __name__ == "__main__":
    main()
