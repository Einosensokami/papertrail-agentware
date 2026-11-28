"""Integration tests for the local PaperTrail web workbench and upload ingestion."""

import html
import http.client
import json
from pathlib import Path
import shutil
import sys
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from tests import _bootstrap  # noqa: F401
from papertrail import cli, web
from papertrail.contracts import RunConfig
from papertrail.workflow import SQLiteStore

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build_web_snapshot  # noqa: E402


class WebDashboardTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parent / ("web_scratch_" + uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.state = self.root / "state"
        self.config = self.root / "topic.toml"
        self.config.write_text(
            'topic = "Web Replay"\nquery = "Web Replay"\nacquisition_mode = "replay"\nextraction_mode = "deterministic"\n',
            encoding="utf-8",
        )
        self.server = web.create_server(ROOT / "web", self.config, self.state, host="127.0.0.1", port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_server)
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def _stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _request(self, path: str, *, method: str = "GET", headers: dict | None = None, data: bytes | None = None):
        req = Request(self.base_url + path, method=method, headers=headers or {}, data=data)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except HTTPError as exc:
            body = exc.read()
            exc.close()
            return exc.code, dict(exc.headers), body

    def test_snapshot_generator_is_sanitized_and_leak_free(self):
        snapshot = build_web_snapshot.build_web_snapshot(ROOT)
        serialized = json.dumps(snapshot, sort_keys=True, ensure_ascii=True)
        self.assertEqual(snapshot["schema_version"], 1)
        self.assertEqual(snapshot["gates"]["g1"]["status"], "passed")
        self.assertEqual(snapshot["gates"]["g2"]["g2_status"], "passed")
        self.assertEqual(snapshot["trap_pack"]["cases_executed"], 4)
        self.assertNotIn("We ask whether", serialized)
        self.assertNotIn("Downloads", serialized)
        self.assertNotIn("agentware-trap-pack", serialized)

    def test_server_rejects_non_loopback_host(self):
        with self.assertRaisesRegex(ValueError, "loopback_host_required"):
            web.create_server(ROOT / "web", self.config, self.state, host="0.0.0.0", port=0)

    def test_static_files_security_headers_and_path_confinement(self):
        for path in ("/", "/styles.css", "/app.js", "/data/snapshot.json"):
            status, headers, body = self._request(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(len(body) > 0)
            self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(headers.get("X-Frame-Options"), "DENY")

        for bad_path, expected_codes in (("/../README.md", (403, 404)), ("/_secret.txt", (403, 404)), ("/.env", (403, 404)), ("/missing.js", (404,))):
            status, _, _ = self._request(bad_path)
            self.assertIn(status, expected_codes, bad_path)

    def test_health_and_runs_without_creating_database_on_get(self):
        status, headers, body = self._request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        health = json.loads(body)
        self.assertEqual(health["mode"], "local_interactive")
        self.assertFalse(health["live_discovery_enabled"])
        self.assertTrue(health["replay_enabled"])
        self.assertTrue(health["upload_enabled"])

        status, _, body = self._request("/api/runs")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"runs": [], "canonical_versions_total": 0})
        self.assertFalse((self.state / "papertrail.sqlite3").exists())

    def test_post_and_library_csrf_and_origin_protections(self):
        for path, method in (("/api/runs/replay", "POST"), ("/api/runs/upload", "POST"), ("/api/library", "GET"), ("/api/library/export", "GET")):
            status, _, body = self._request(path, method=method)
            self.assertEqual(status, 403, path)
            self.assertEqual(json.loads(body)["error"], "forbidden_request")

            status, _, body = self._request(
                path,
                method=method,
                headers={"X-PaperTrail-Local": "1", "Origin": "https://attacker.example"},
            )
            self.assertEqual(status, 403, path)
            self.assertEqual(json.loads(body)["error"], "forbidden_origin")

    def test_local_replay_runs_and_sanitized_outcomes_events_and_stop(self):
        fixture = json.loads((ROOT / "fixtures/demo/replay.json").read_text(encoding="utf-8"))
        forbidden_lines = []
        for record in fixture["records"]:
            for segment in record.get("segments", []):
                forbidden_lines.extend([ln for ln in segment["text"].splitlines() if ln.strip()])

        with patch("papertrail.documents.arxiv.ArxivAcquisition", side_effect=AssertionError("live_forbidden")), patch.object(
            cli, "ArxivAcquisition", side_effect=AssertionError("live_forbidden")
        ):
            status1, _, body1 = self._request(
                "/api/runs/replay",
                method="POST",
                headers={"X-PaperTrail-Local": "1", "Origin": self.base_url},
            )
            self.assertEqual(status1, 200)
            text1 = body1.decode("utf-8")
            for line in forbidden_lines:
                self.assertNotIn(line, text1)
            run1 = json.loads(text1)
            self.assertEqual(run1["summary"]["state"], "partial")
            self.assertEqual(run1["summary"]["counts"], {"partial": 2, "needs_review": 1, "failed": 1})
            self.assertEqual(run1["canonical_versions_total"], 1)

            status2, _, body2 = self._request(
                "/api/runs/replay",
                method="POST",
                headers={"X-PaperTrail-Local": "1"},
            )
            self.assertEqual(status2, 200)
            run2 = json.loads(body2)
            self.assertEqual(run2["summary"]["counts"], {"duplicate": 1, "partial": 1, "needs_review": 1, "failed": 1})
            self.assertEqual(run2["canonical_versions_total"], 1)

            run1_id = run1["summary"]["run_id"]
            detail_status, _, detail_body = self._request(f"/api/runs/{run1_id}")
            self.assertEqual(detail_status, 200)
            self.assertEqual(json.loads(detail_body)["summary"]["run_id"], run1_id)

            bad_status, _, _ = self._request("/api/runs/not-a-valid-run-id")
            self.assertEqual(bad_status, 400)

            stop_term_status, _, stop_term_body = self._request(
                f"/api/runs/{run1_id}/stop",
                method="POST",
                headers={"X-PaperTrail-Local": "1"},
            )
            self.assertEqual(stop_term_status, 200)
            self.assertFalse(json.loads(stop_term_body)["stop_requested"])

        store = SQLiteStore(self.state)
        active_id = store.start_run(RunConfig("Web Active", "Web Active", state_root=self.state))
        stop_active_status, _, stop_active_body = self._request(
            f"/api/runs/{active_id}/stop",
            method="POST",
            headers={"X-PaperTrail-Local": "1"},
        )
        self.assertEqual(stop_active_status, 200)
        self.assertTrue(json.loads(stop_active_body)["stop_requested"])
        self.assertTrue(store.stop_requested(active_id))

    def test_upload_ingestion_library_export_and_repeat_deduplication(self):
        secret_markers = ["SYNTH_UPLOAD_SECRET_MD", "SYNTH_HIDDEN_HTML_TRAP", "SYNTH_JSON_TITLE"]
        files_payload = {
            "files": [
                {
                    "name": "study_notes.md",
                    "content": (
                        "# SYNTH_UPLOAD_SECRET_MD\n"
                        "Research question: We ask whether local validation catches synthetic errors.\n"
                        "Method: We propose a deterministic exact-span check.\n"
                    ),
                },
                {
                    "name": "preprint.html",
                    "content": (
                        "<html><head><title>Synthetic <script>alert(1)</script> HTML</title>"
                        "<script>SYNTH_HIDDEN_HTML_TRAP</script></head>"
                        "<body><div style='display:none'>SYNTH_HIDDEN_HTML_TRAP</div>"
                        "<p>Results: We find zero invented citations.</p></body></html>"
                    ),
                },
                {
                    "name": "batch.json",
                    "content": json.dumps([
                        {
                            "id": "synth:json:1",
                            "title": "SYNTH_JSON_TITLE",
                            "doi": "10.1000/synth.100",
                            "abstract": "Data: We evaluate on invented toy notes.",
                        },
                        {
                            "id": "synth:json:2",
                            "title": "SYNTH_JSON_TITLE",
                            "doi": "10.1000/synth.200",
                        },
                        {
                            "id": "synth:json:badurl",
                            "title": "Bad URL",
                            "source_url": "http://insecure.example.test/paper",
                        },
                    ]),
                },
            ]
        }
        raw = json.dumps(files_payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "X-PaperTrail-Local": "1", "Origin": self.base_url}

        with patch("papertrail.documents.arxiv.ArxivAcquisition", side_effect=AssertionError("live_forbidden")):
            status, _, body = self._request("/api/runs/upload", method="POST", headers=headers, data=raw)
            self.assertEqual(status, 200, body.decode("utf-8"))
            text = body.decode("utf-8")
            for marker in secret_markers:
                self.assertNotIn(marker, text)
            res1 = json.loads(text)
            self.assertEqual(res1["summary"]["state"], "partial")
            self.assertEqual(res1["summary"]["counts"], {"partial": 3, "needs_review": 1, "failed": 1})
            self.assertEqual(res1["canonical_versions_total"], 3)

            detail_status, _, detail_body = self._request(f"/api/runs/{res1['summary']['run_id']}")
            self.assertEqual(detail_status, 200)
            detail_text = detail_body.decode("utf-8")
            for marker in secret_markers:
                self.assertNotIn(marker, detail_text)

            # Repeat upload exposes duplicates without increasing canonical version count.
            status2, _, body2 = self._request("/api/runs/upload", method="POST", headers=headers, data=raw)
            self.assertEqual(status2, 200)
            res2 = json.loads(body2)
            self.assertEqual(res2["canonical_versions_total"], 3)
            self.assertEqual(res2["summary"]["counts"].get("duplicate"), 3)

        lib_status, _, lib_body = self._request("/api/library", headers={"X-PaperTrail-Local": "1"})
        self.assertEqual(lib_status, 200)
        lib = json.loads(lib_body)
        self.assertEqual(lib["canonical_versions_total"], 3)
        self.assertEqual(len(lib["papers"]), 3)
        quotes = [
            sp["quote"]
            for p in lib["papers"]
            for f in p["fields"].values()
            for sp in f["spans"]
        ]
        self.assertTrue(any("We ask whether local validation catches synthetic errors." in q for q in quotes))
        self.assertTrue(any("We find zero invented citations." in q for q in quotes))
        self.assertFalse(any("SYNTH_HIDDEN_HTML_TRAP" in q for q in quotes))

        exp_status, exp_headers, exp_body = self._request("/api/library/export", headers={"X-PaperTrail-Local": "1"})
        self.assertEqual(exp_status, 200)
        self.assertIn("text/markdown", exp_headers.get("Content-Type", ""))
        md_text = exp_body.decode("utf-8")
        self.assertNotIn("<script>", md_text.lower())
        self.assertIn("We find zero invented citations.", html.unescape(md_text))

    def test_upload_rejects_malformed_forbidden_archive_and_oversized_inputs(self):
        headers = {"Content-Type": "application/json", "X-PaperTrail-Local": "1"}

        malformed = json.dumps({"files": [{"name": "bad.json", "content": "{not json"}]}).encode("utf-8")
        st, _, body = self._request("/api/runs/upload", method="POST", headers=headers, data=malformed)
        self.assertEqual(st, 200)
        res = json.loads(body)
        self.assertEqual(res["summary"]["state"], "failed")
        self.assertEqual(res["canonical_versions_total"], 0)

        for bad_name, expected_code in (
            ("EXPECTED.md", "forbidden_filename"),
            ("manifest.json", "forbidden_filename"),
            ("pack.zip", "unsupported_extension"),
            ("paper.pdf", "unsupported_extension"),
            ("../escape.txt", "invalid_upload"),
        ):
            payload = json.dumps({"files": [{"name": bad_name, "content": "synthetic"}]}).encode("utf-8")
            st, _, body = self._request("/api/runs/upload", method="POST", headers=headers, data=payload)
            self.assertEqual(st, 400, bad_name)
            self.assertEqual(json.loads(body)["error"], expected_code, bad_name)

        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.putrequest("POST", "/api/runs/upload")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("X-PaperTrail-Local", "1")
            conn.putheader("Content-Length", "2000001")
            conn.endheaders()
            resp = conn.getresponse()
            st = resp.status
            body = resp.read()
        finally:
            conn.close()
        self.assertEqual(st, 413)
        self.assertEqual(json.loads(body)["error"], "payload_too_large")

    def test_cli_serve_parser_defaults_to_loopback_and_supports_open(self):
        args = cli.build_parser().parse_args(["serve", "--open"])
        self.assertEqual(args.command, "serve")
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8765)
        self.assertTrue(args.open)

        watch_args = cli.build_parser().parse_args(["watch", "--interval", "5"])
        self.assertEqual(watch_args.command, "watch")
        self.assertEqual(watch_args.interval, 5.0)

    def test_agent_start_inbox_processing_and_kill_switch(self):
        st, _, body = self._request("/api/agent/status", headers={"X-PaperTrail-Local": "1"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["state"], "idle")

        inbox_dir = self.state / "inbox"
        inbox_dir.mkdir(parents=True, exist_ok=True)
        (inbox_dir / "dropped.md").write_text(
            "# Dropped Paper\nMethod: We propose an autonomous inbox watcher.\n",
            encoding="utf-8",
        )
        start_body = json.dumps({"extraction_mode": "deterministic", "interval_seconds": 1.0}).encode("utf-8")
        st, _, body = self._request(
            "/api/agent/start",
            method="POST",
            headers={"Content-Type": "application/json", "X-PaperTrail-Local": "1"},
            data=start_body,
        )
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["state"], "watching")

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            _, _, sbody = self._request("/api/agent/status", headers={"X-PaperTrail-Local": "1"})
            if json.loads(sbody)["files_processed"] == 1:
                break
            time.sleep(0.05)

        st, _, stop_body = self._request(
            "/api/agent/stop",
            method="POST",
            headers={"X-PaperTrail-Local": "1"},
        )
        self.assertEqual(st, 200)
        stopped = json.loads(stop_body)
        self.assertEqual(stopped["state"], "stopped")
        self.assertEqual(stopped["files_processed"], 1)

    def test_upload_model_assisted_uses_openai_transport_and_records_library(self):
        from papertrail.documents.evidence import FIELDS
        from papertrail.documents.model_adapter import ModelAssistedExtractor

        def fake_openai(request_json: str, _timeout: float) -> str:
            req = json.loads(request_json)
            seg = req["segments"][0]
            quote = "Synthetic natural language method description."
            idx = seg["text"].find(quote)
            fields = {name: {"state": "missing", "spans": []} for name in FIELDS}
            fields["method"] = {
                "state": "supported",
                "spans": [{
                    "document_digest": req["document_digest"],
                    "source_id": req["source_id"],
                    "source_url": req["source_url"],
                    "locator": seg["locator"],
                    "start": idx,
                    "end": idx + len(quote),
                    "quote": quote,
                }],
            }
            return json.dumps({"fields": fields})

        payload = json.dumps({
            "extraction_mode": "model_assisted",
            "files": [{
                "name": "natural.txt",
                "content": "Background text. Synthetic natural language method description. End.",
            }],
        }).encode("utf-8")

        with patch.object(web, "build_openai_transports", return_value={"openai": fake_openai}):
            st, _, body = self._request(
                "/api/runs/upload",
                method="POST",
                headers={"Content-Type": "application/json", "X-PaperTrail-Local": "1"},
                data=payload,
            )
        self.assertEqual(st, 200)
        res = json.loads(body)
        self.assertEqual(res["summary"]["extraction_mode"], "model_assisted")
        self.assertTrue(any(ev["metrics"].get("used_model") is True for ev in res["events"]))

        _, _, lib_body = self._request("/api/library", headers={"X-PaperTrail-Local": "1"})
        lib = json.loads(lib_body)
        self.assertEqual(lib["papers"][0]["extraction_mode"], "model_assisted")
        self.assertEqual(lib["papers"][0]["fields"]["method"]["state"], "supported")
        self.assertEqual(ModelAssistedExtractor.__name__, "ModelAssistedExtractor")

    def test_session_openai_key_settings_ram_only_csrf_and_no_secret_echo(self):
        secret = "sk-session-secret-key-12345"
        for path in ("/api/settings/openai", "/api/settings/openai/clear"):
            st, _, body = self._request(path, method="POST")
            self.assertEqual(st, 403, path)
            st, _, body = self._request(
                path,
                method="POST",
                headers={"X-PaperTrail-Local": "1", "Origin": "https://attacker.example"},
            )
            self.assertEqual(st, 403, path)

        headers = {"Content-Type": "application/json", "X-PaperTrail-Local": "1", "Origin": self.base_url}
        for bad_payload in ({"api_key": "bad key with spaces"}, {"api_key": "sk-ok", "model": "bad model!"}, {"unknown": 1}):
            st, _, _ = self._request(
                "/api/settings/openai",
                method="POST",
                headers=headers,
                data=json.dumps(bad_payload).encode("utf-8"),
            )
            self.assertEqual(st, 400)

        st, _, body = self._request(
            "/api/settings/openai",
            method="POST",
            headers=headers,
            data=json.dumps({"api_key": secret, "model": "gpt-4.1-mini"}).encode("utf-8"),
        )
        self.assertEqual(st, 200)
        text = body.decode("utf-8")
        self.assertNotIn(secret, text)
        res = json.loads(text)
        self.assertEqual(res, {"openai_configured": True, "openai_model": "gpt-4.1-mini", "openai_source": "session"})

        _, _, hbody = self._request("/api/health")
        self.assertNotIn(secret, hbody.decode("utf-8"))
        self.assertEqual(json.loads(hbody)["openai_source"], "session")

        _, _, abody = self._request("/api/agent/status", headers={"X-PaperTrail-Local": "1"})
        self.assertNotIn(secret, abody.decode("utf-8"))
        self.assertEqual(json.loads(abody)["openai_source"], "session")

        st, _, cbody = self._request("/api/settings/openai/clear", method="POST", headers=headers)
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(cbody)["openai_source"], "none")
        self.assertFalse(json.loads(cbody)["openai_configured"])

    def test_root_run_py_launcher_defaults_and_forwards_args(self):
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import run as root_run

        self.assertEqual(
            root_run.resolve_argv([]),
            ["serve", "--state-dir", "var/web-demo", "--port", "8765", "--open"],
        )
        self.assertEqual(
            root_run.resolve_argv(["watch", "--interval", "5"]),
            ["watch", "--interval", "5"],
        )


if __name__ == "__main__":
    unittest.main()
