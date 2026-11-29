"""Capture one real inbox run, its duplicate replay, and an idle watcher stop.

Uses an already configured localhost workbench; never reads API credentials.
Source text and optional screenshot video remain private under var/. Public
evidence contains structural metrics only. No application mocking is used.
Optional recording requires operator-installed Selenium, Chrome, and FFmpeg;
PaperTrail itself and its tests still require only the standard library.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--corpus", default="var/quality-eval/corpus.json")
    parser.add_argument("--output-dir", required=True, help="New directory under var/")
    parser.add_argument("--ffmpeg", help="Explicit installed FFmpeg path; enables screenshot recording")
    parser.add_argument("--chromedriver", help="Explicit installed ChromeDriver path")
    args = parser.parse_args()
    parsed = urlsplit(args.base_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.path not in ("", "/"):
        parser.error("only a loopback HTTP workbench is allowed")
    output = (ROOT / args.output_dir).resolve()
    if not output.is_relative_to(ROOT / "var") or output.exists():
        parser.error("output must be a new directory under var/")
    output.mkdir(parents=True)
    corpus_path = (ROOT / args.corpus).resolve()
    if not corpus_path.is_relative_to(ROOT / "var"):
        parser.error("private corpus must be under var/")
    records = json.loads(corpus_path.read_text(encoding="utf-8"))
    if not 1 <= len(records) <= 5 or len({r["source_id"] for r in records}) != len(records):
        parser.error("expected one to five distinct source records")
    source_ids = {r["source_id"] for r in records}
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(path, payload=None):
        headers = {"X-PaperTrail-Local": "1", "Origin": args.base_url.rstrip("/")}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        req = Request(args.base_url.rstrip("/") + path, data=body, headers=headers)
        with opener.open(req, timeout=10) as response:
            raw = response.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("response_limit")
        return json.loads(raw)

    health = request("/api/health")
    agent_before = request("/api/agent/status")
    before = request("/api/library")
    if not health.get("openai_configured"):
        raise ValueError("configure_openai_in_local_workbench_first")
    if agent_before["state"] in ("watching", "processing"):
        raise ValueError("existing_watcher_is_active")
    if source_ids & {p["source_id"] for p in before["papers"]}:
        raise ValueError("corpus_already_present_use_a_fresh_workbench")
    reference = ROOT / "fixtures/quality/reference.json"
    reference_hash = sha256(reference)
    driver = None
    screenshots: list[tuple[float, Path]] = []
    timeline = []
    started = monotonic()

    if args.ffmpeg:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1200")
        options.add_argument("--force-device-scale-factor=1")
        service = Service(args.chromedriver) if args.chromedriver else Service()
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False,
        })
        driver.get(args.base_url)
        sleep(1)
        driver.find_element("id", "lang-en").click()

    def observe(phase, extra=None):
        status = request("/api/agent/status")
        runs = request("/api/runs")
        active = next((r["run_id"] for r in runs["runs"] if r["state"] == "running"), None)
        elapsed = round(monotonic() - started, 3)
        item = {
            "elapsed_seconds": elapsed, "phase": phase, "agent_state": status["state"],
            "active_run_id": active, "last_run_id": status["last_run_id"],
            "canonical_versions_total": runs["canonical_versions_total"],
        }
        if extra:
            item.update(extra)
        timeline.append(item)
        if driver:
            text = (
                f"AUTOMATED OBSERVER | {elapsed:.1f}s elapsed | {phase} | "
                f"agent: {status['state']} | saved versions: {runs['canonical_versions_total']} | "
                f"run: {active or status['last_run_id'] or 'none'}"
            )
            driver.execute_script("""
                let bar = document.getElementById('capture-observer');
                if (!bar) {
                    bar = document.createElement('div'); bar.id = 'capture-observer';
                    bar.style.cssText = 'position:fixed;bottom:0;left:0;right:0;z-index:99999;background:#10212b;color:white;padding:18px;font:17px monospace;min-height:26px';
                    document.body.appendChild(bar);
                }
                bar.textContent = arguments[0];
            """, text)
            path = output / f"frame_{len(screenshots):04d}.png"
            driver.save_screenshot(str(path))
            screenshots.append((monotonic() - started, path))
        return status

    def wait_for_run(previous_run, phase):
        deadline = monotonic() + 100
        while monotonic() < deadline:
            status = observe(phase)
            if status["last_run_id"] and status["last_run_id"] != previous_run and status["state"] != "processing":
                return request("/api/runs/" + status["last_run_id"])
            sleep(1)
        raise TimeoutError("autonomous_cycle_not_finished")

    payload = {
        "files": [{"name": "quality_" + output.name + ".json", "content": json.dumps(records, ensure_ascii=False)}],
        "extraction_mode": "model_assisted", "interval_seconds": 1,
    }
    watcher_started = False
    try:
        observe("before trigger")
        baseline_last = agent_before["last_run_id"]
        trigger_started = monotonic()
        staged = request("/api/agent/inbox", payload)
        watcher_started = True
        if driver:
            # A browser that was idle before an external API trigger has no
            # active polling timer. Reload its read-only view so it observes
            # this running watcher; this does not alter the processing task.
            driver.refresh()
        first = wait_for_run(baseline_last, "autonomous extraction; no manual intervention")
        first_seconds = monotonic() - trigger_started
        library = request("/api/library")
        selected = [p for p in library["papers"] if p["source_id"] in source_ids]
        (output / "library-private.json").write_text(json.dumps(selected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        # Restaging the same input is a second explicit trigger, after the first
        # unattended run is terminal. It tests persistent paper deduplication.
        request("/api/agent/inbox", payload)
        repeat = wait_for_run(first["summary"]["run_id"], "second trigger: duplicate check")
        versions_after_repeat = request("/api/runs")["canonical_versions_total"]
        idle_stop = request("/api/agent/stop", {})
        observe("watcher stopped after completion; not an in-flight cancellation")
        if driver:
            driver.refresh()
            sleep(1)
            driver.find_element("css selector", '[data-tab="library"]').click()
            sleep(1)
            # Show only this corpus, avoiding unrelated private workspace papers.
            search = driver.find_element("css selector", '#panel-library input')
            search.send_keys(records[0]["source_id"] if len(records) == 1 else "acl:")
            for _ in range(3):
                observe("result: source-matched quotes; missing fields retained")
                sleep(1)
        checks = {
            "all_input_papers_saved": len(selected) == len(records),
            "all_model_assisted_without_fallback": len(selected) == len(records) and all(p["extraction_mode"] == "model_assisted" and p["fallback_reason"] is None for p in selected),
            "abstract_only_honestly_partial": first["summary"]["state"] == "partial" and all(p["availability"] == "abstract_only" for p in selected),
            "repeat_all_duplicates": repeat["summary"]["counts"] == {"duplicate": len(records)},
            "version_count_unchanged_on_repeat": versions_after_repeat == library["canonical_versions_total"],
            "watcher_stopped": idle_stop["state"] == "stopped",
            "reference_unchanged": sha256(reference) == reference_hash,
        }
        for label, run in (("first", first), ("repeat", repeat)):
            events = run["events"]
            checks[label + "_contiguous_events"] = [e["sequence"] for e in events] == list(range(1, len(events) + 1))
            checks[label + "_terminal_trace"] = events[-1]["code"] == "run_" + run["summary"]["state"]
        report = {
            "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
            "kind": "real localhost autonomous inbox run; existing session-configured OpenAI transport",
            "model": health["openai_model"], "credential_source": health["openai_source"],
            "provider_receipt_captured": False,
            "corpus_sha256": sha256(corpus_path), "reference_sha256_before_run": reference_hash,
            "input_records": len(records), "staged_files": staged["staged_count"],
            "first_run_elapsed_seconds": round(first_seconds, 3),
            "human_actions_during_first_run": 0,
            "observer_actions": "Read-only API polls, screenshots, and browser reload; no processing decisions or data edits during the first run",
            "trigger": "single POST /api/agent/inbox by capture script",
            "baseline_canonical_versions": before["canonical_versions_total"],
            "first": first, "repeat": repeat, "checks": checks,
            "idle_stop_only": True,
            "source_acquisition": "previously cached ACL abstracts; no arXiv discovery during capture",
            "timeline": timeline,
            "limitations": [
                "Observer polls and screenshots are sampled, not a continuous desktop capture.",
                "Run trace plus video supports this observed workflow, not a universal autonomy guarantee.",
                "No in-flight kill-switch claim is made by this capture.",
                "No provider response IDs or billing receipts are retained; mode records alone do not prove a provider call.",
            ],
        }
        (output / "autonomy.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if not all(checks.values()):
            raise ValueError("autonomy_acceptance_failed_see_private_report")
    finally:
        if watcher_started:
            request("/api/agent/stop", {})
        if driver:
            driver.quit()

    if screenshots:
        lines = []
        for index, (at, path) in enumerate(screenshots):
            end = screenshots[index + 1][0] if index + 1 < len(screenshots) else at + 1
            lines.extend((f"file '{path.name}'", f"duration {max(.04, end - at):.6f}"))
        lines.append(f"file '{screenshots[-1][1].name}'")
        concat = output / "frames.txt"
        concat.write_text("\n".join(lines) + "\n", encoding="utf-8")
        video = output / "continuous-autonomy.mp4"
        subprocess.run([
            args.ffmpeg, "-hide_banner", "-loglevel", "error", "-n", "-f", "concat", "-safe", "0",
            "-i", str(concat), "-vf", "fps=15", "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video),
        ], check=True, timeout=120)
        report["recording"] = {
            "path": str(video.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256(video), "screenshots": len(screenshots),
            "sampled_span_seconds": round(screenshots[-1][0] - screenshots[0][0] + 1, 3),
            "timing": "frames held for measured monotonic intervals; no cuts or time compression; silent",
        }
        (output / "autonomy.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks": checks, "run_id": first["summary"]["run_id"], "output_dir": str(output.relative_to(ROOT))}))


if __name__ == "__main__":
    main()
