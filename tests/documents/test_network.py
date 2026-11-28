"""Original synthetic Atom and mocked adapters only; never live HTTP."""
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from io import StringIO
import json
import subprocess
import sys
import os
from pathlib import Path
import shutil
import socket
import time
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from tests import _bootstrap  # noqa: F401
from papertrail import cli
from papertrail.contracts import AcquisitionMode, Availability, CancelToken, CancelledError, RunConfig
from papertrail.documents import arxiv, network
from papertrail.documents.evidence import document_digest

ROOT = Path(__file__).resolve().parents[2]
SECRET = "Original invented abstract text must remain private."


def entry(identifier="2611.00001v1", abstract=SECRET):
    summary = "" if abstract is None else "<summary>" + abstract + "</summary>"
    return ('<entry><id>http://arxiv.org/abs/' + identifier + '</id>'
            '<title>Invented toy metadata study</title><author><name>Invented Author</name></author>'
            '<published>2026-11-01T00:00:00Z</published>' + summary +
            '<link rel="related" href="http://127.0.0.1/private"/>'
            '<link title="pdf" href="https://elsewhere.invalid/file.pdf"/></entry>')


def atom(*records):
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<feed xmlns="http://www.w3.org/2005/Atom">' + "".join(records) + '</feed>').encode()


def live_config(**kwargs):
    return RunConfig("Toy", arxiv.FROZEN_QUERY, acquisition_mode=AcquisitionMode.LIVE, **kwargs)


def dns(address="93.184.216.34"):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    sockaddr = (address, 443, 0, 0) if family == socket.AF_INET6 else (address, 443)
    return [(family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)]


class OfflineCase(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "var" / ("unit3-tests-" + uuid4().hex)
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root)
        for name in ("socket.socket", "socket.getaddrinfo"):
            guard = patch(name, side_effect=AssertionError("live network forbidden"))
            guard.start()
            self.addCleanup(guard.stop)
        coordinator = patch.object(network, "COORDINATOR", self.root / "coordinator")
        coordinator.start()
        self.addCleanup(coordinator.stop)
        self.config = live_config(state_root=self.root / "state")
        self.cancel = CancelToken()

    def parse(self, payload, config=None):
        return arxiv.parse_atom(payload, config or self.config, self.cancel,
                                time.monotonic() + 15, {})

    def transport(self, payload=None, status=200, headers=None, limit=2_000_000):
        response = Mock()
        response.status = status
        headers = headers or {}
        response.getheader.side_effect = lambda key, default=None: headers.get(key, default)
        data = atom(entry()) if payload is None else payload
        pieces = [data, b""]
        def read(size):
            piece = pieces.pop(0)
            self.assertLessEqual(len(piece), size)
            return piece
        response.read1.side_effect = read
        connection = Mock()
        connection.getresponse.return_value = response
        messages = []
        with patch.object(network, "resolve_destination", return_value=(socket.AF_INET, ("93.184.216.34", 443))):
            with patch.object(network, "PinnedHTTPSConnection", return_value=connection) as factory:
                try:
                    network._exchange(arxiv.request_url(self.config), limit, messages.append)
                finally:
                    self.connection, self.response = connection, response
                    self.factory, self.messages = factory, messages
        return b"".join(value for kind, value in messages if kind == "chunk")

    def mocked_request(self, payload):
        def request(url, cap, cancel, deadline, metrics):
            network.check(cancel, deadline)
            metrics.update(request_count=1, byte_count=len(payload), http_status=200)
            return payload
        return request


class TransportTests(OfflineCase):
    def test_query_parameters_and_fixed_bounds(self):
        url = arxiv.request_url(self.config)
        self.assertEqual(urlsplit(url).netloc, "export.arxiv.org")
        self.assertEqual(parse_qs(urlsplit(url).query),
                         {"search_query": [arxiv.FROZEN_QUERY], "start": ["0"], "max_results": ["3"]})
        for change in ({"query": "other"}, {"max_items": 4}, {"timeout_seconds": 11},
                       {"deadline_seconds": 16}, {"max_bytes": 2_000_001},
                       {"max_text_chars": 200_001}, {"acquisition_mode": AcquisitionMode.REPLAY}):
            with self.subTest(change=change), self.assertRaises(arxiv.ArxivError):
                arxiv.request_url(replace(self.config, **change))

    def test_allowlist_before_resolution(self):
        url = arxiv.request_url(self.config)
        invalid = [url.replace("https:", "http:"), url.replace("export.arxiv.org", "arxiv.org"),
                   url.replace("export.arxiv.org", "export.arxiv.org:444"),
                   url.replace("export.arxiv.org", "name:password@export.arxiv.org"),
                   url.replace("/api/query", "/pdf/123"), url + "#fragment",
                   url.replace("start=0", "start=1"), url.replace("max_results=3", "max_results=4"),
                   url + "&start=0", url + "&other=1", url + "\n",
                   url.replace("export.arxiv.org", "export.arxiv.org.evil.invalid")]
        with patch.object(network, "resolve_destination") as resolve:
            for value in invalid:
                with self.subTest(url=value), self.assertRaises(network.NetworkError):
                    network._exchange(value, 100, Mock())
            resolve.assert_not_called()

    def test_non_global_dns_and_mixed_answers_fail_closed(self):
        for value in ("127.0.0.1", "10.0.0.2", "169.254.169.254", "192.168.1.1",
                      "0.0.0.0", "192.0.2.1", "224.0.0.1", "240.0.0.1",
                      "::1", "fe80::1", "fc00::1", "2001:db8::1", "::ffff:93.184.216.34"):
            with self.subTest(ip=value), patch("socket.getaddrinfo", return_value=dns(value)):
                with self.assertRaisesRegex(network.NetworkError, "^destination_blocked$"):
                    network.resolve_destination()
        with patch("socket.getaddrinfo", return_value=dns() + dns("10.0.0.1")):
            with self.assertRaises(network.NetworkError):
                network.resolve_destination()

    def test_dns_once_and_numeric_tls_hostname_verified(self):
        with patch("socket.getaddrinfo", return_value=dns()) as resolve:
            family, address = network.resolve_destination()
        resolve.assert_called_once_with(network.HOST, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
        try:
            import ssl
        except ImportError:
            self.skipTest("native _ssl DLL unavailable in this runtime")
        context = ssl.create_default_context()
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        wrapped, raw = Mock(wraps=context), Mock(); wrapped.wrap_socket = Mock(return_value=Mock())
        with patch.object(ssl, "create_default_context", return_value=wrapped), patch(
                "socket.socket", return_value=raw) as opened:
            network.PinnedHTTPSConnection(family, address, 10).connect()
        opened.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
        raw.connect.assert_called_once_with(("93.184.216.34", 443))
        wrapped.wrap_socket.assert_called_once_with(raw, server_hostname="export.arxiv.org")
        self.assertEqual(resolve.call_count, 1)

    def test_one_get_no_environment_proxy_and_no_pdf(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:9999",
                                     "HTTP_PROXY": "http://127.0.0.1:9999"}):
            self.assertEqual(self.transport(), atom(entry()))
        self.connection.connect.assert_called_once()
        self.connection.request.assert_called_once()
        args, kwargs = self.connection.request.call_args
        self.assertEqual(args[0], "GET")
        self.assertTrue(args[1].startswith("/api/query?"))
        self.assertEqual(kwargs["headers"]["Connection"], "close")
        self.connection.close.assert_called_once()
        self.factory.assert_called_once_with(socket.AF_INET, ("93.184.216.34", 443), 10.0)

    def test_redirect_and_status_do_not_follow_or_retry(self):
        for status in (301, 302, 303, 307, 308, 403, 429, 500):
            code = "redirect_blocked" if status < 400 else "http_status"
            with self.subTest(status=status), self.assertRaisesRegex(network.NetworkError, "^" + code + "$"):
                self.transport(status=status, headers={"Location": "https://arxiv.org/api/query"})
            self.connection.request.assert_called_once()
            self.connection.close.assert_called_once()
            self.response.read1.assert_not_called()

    def test_streaming_cap_missing_or_misleading_length(self):
        response = Mock(status=200)
        response.getheader.side_effect = lambda key, default=None: default
        data, sizes = b"x" * 11, []
        def read(size):
            nonlocal data
            sizes.append(size)
            result, data = data[:size], data[size:]
            return result
        response.read1.side_effect = read
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.object(network, "resolve_destination", return_value=(socket.AF_INET, ("93.184.216.34", 443))), patch.object(
                network, "PinnedHTTPSConnection", return_value=connection):
            with self.assertRaisesRegex(network.NetworkError, "^response_byte_limit$"):
                network._exchange(arxiv.request_url(self.config), 10, Mock())
        self.assertEqual(sizes, [11])
        for headers, code in (({"Content-Length": "999"}, "response_byte_limit"),
                              ({"Content-Length": "bad"}, "response_byte_limit"),
                              ({"Content-Encoding": "gzip"}, "response_encoding"),
                              ({"Content-Type": "application/atom+xml; charset=latin-1"}, "response_encoding")):
            with self.subTest(headers=headers), self.assertRaisesRegex(network.NetworkError, "^" + code + "$"):
                self.transport(headers=headers, limit=10)
            self.response.read1.assert_not_called()
        with self.assertRaisesRegex(network.NetworkError, "^network_failed$"):
            self.transport(payload=b"x", headers={"Content-Length": "2"})

    def test_worker_sanitizes_errors_and_does_not_retry(self):
        for error, code in ((OSError("private hostile details"), "network_failed"),
                            (network.NetworkError("tls_failed"), "tls_failed"),
                            (TimeoutError("private timeout details"), "request_timeout")):
            pipe = Mock()
            with patch.object(network, "_exchange", side_effect=error) as exchange:
                network._worker(pipe, arxiv.request_url(self.config), 100)
            exchange.assert_called_once()
            pipe.send.assert_called_once_with(("error", code))
            pipe.close.assert_called_once()
        self.assertEqual(str(network.NetworkError("SECRET")), "network_failed")

    def test_precancelled_or_expired_never_launches_worker(self):
        with patch.object(network.subprocess, "Popen") as context:
            with self.assertRaises(CancelledError):
                network.bounded_request(arxiv.request_url(self.config), 100, CancelToken(True),
                                        time.monotonic() + 15, {})
            with self.assertRaises(network.NetworkError):
                network.bounded_request(arxiv.request_url(self.config), 100, self.cancel,
                                        time.monotonic() - 1, {})
            context.assert_not_called()

    def test_blocked_local_worker_is_terminated_on_deadline_and_cancel(self):
        # Real subprocess, but its only operation is sleep, never HTTP.
        for cancelled in (False, True):
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            token, checks = Mock(), 0
            def check():
                nonlocal checks
                checks += 1
                if cancelled and checks > 3:
                    raise CancelledError("cancelled")
            token.raise_if_cancelled.side_effect = check
            with patch.object(network.subprocess, "Popen", return_value=child):
                start = time.monotonic()
                with self.assertRaises(CancelledError if cancelled else network.NetworkError):
                    network.bounded_request(arxiv.request_url(self.config), 100, token, start + 0.3, {})
            self.assertLess(time.monotonic() - start, 3)
            self.assertIsNotNone(child.poll())

    def test_mocked_tls_socket_uses_verified_context_and_no_second_resolution(self):
        context, raw = Mock(), Mock()
        fake_ssl = Mock()
        fake_ssl.create_default_context.return_value = context
        fake_ssl.SSLError = type("SyntheticTLSError", (Exception,), {})
        with patch.dict(sys.modules, {"ssl": fake_ssl}), patch("socket.socket", return_value=raw), patch(
                "socket.getaddrinfo", side_effect=AssertionError("must stay pinned")):
            connection = network.PinnedHTTPSConnection(socket.AF_INET, ("93.184.216.34", 443), 10)
            connection.connect()
        fake_ssl.create_default_context.assert_called_once_with()
        raw.connect.assert_called_once_with(("93.184.216.34", 443))
        context.wrap_socket.assert_called_once_with(raw, server_hostname=network.HOST)

    def test_synthetic_child_protocol_and_bounded_tiny_chunks(self):
        # Exercise actual child stdout/parent decoding without running _exchange.
        code = ("from papertrail.documents.network import _OutputPipe; "
                "p=_OutputPipe(); p.send(('request',1)); p.send(('status',200)); "
                "p.send(('bytes',3)); p.send(('chunk',b'toy')); p.send(('done',None))")
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL,
                                 env=dict(os.environ, PYTHONPATH=str(ROOT / "src")))
        metrics = {}
        with patch.object(network.subprocess, "Popen", return_value=child):
            payload = network.bounded_request(arxiv.request_url(self.config), 100,
                                              self.cancel, time.monotonic() + 15, metrics)
        self.assertEqual(payload, b"toy")
        self.assertEqual(metrics, {"request_count": 1, "http_status": 200, "byte_count": 3})
        output = StringIO()
        with patch.object(network.sys, "stdout", output):
            pipe = network._OutputPipe()
            for index in range(10_000):
                pipe.send(("bytes", index + 1))
                pipe.send(("chunk", b"x"))
            pipe.send(("done", None))
        self.assertLess(len(output.getvalue()), 20_000)
        self.assertEqual(network._consume_output(output.getvalue().encode(), 10_000, {}, True), b"x" * 10_000)

    def test_one_attempt_on_send_failure_and_no_tls_fallback(self):
        connection, pipe = Mock(), Mock()
        connection.request.side_effect = OSError("SECRET")
        with patch.object(network, "resolve_destination", return_value=(socket.AF_INET, ("93.184.216.34", 443))), patch.object(
                network, "PinnedHTTPSConnection", return_value=connection):
            network._worker(pipe, arxiv.request_url(self.config), 100)
        connection.connect.assert_called_once()
        connection.request.assert_called_once()
        connection.close.assert_called_once()
        self.assertEqual(pipe.send.call_args_list[-1].args, (("error", "network_failed"),))
        with patch.dict(sys.modules, {"ssl": None}):
            with self.assertRaisesRegex(network.NetworkError, "^tls_unavailable$"):
                network.PinnedHTTPSConnection(socket.AF_INET, ("93.184.216.34", 443), 10)


class ParserTests(OfflineCase):
    def test_metadata_and_fetch_without_second_request(self):
        acquisition = arxiv.ArxivAcquisition()
        with patch.object(network, "bounded_request", side_effect=self.mocked_request(atom(entry()))) as request:
            batch = acquisition.discover(self.config, self.cancel)
            document = acquisition.fetch(batch.candidates[0], self.config, self.cancel)
            self.assertEqual(acquisition.fetch(batch.candidates[0], self.config, self.cancel), document)
            with self.assertRaisesRegex(arxiv.ArxivError, "^request_budget$"):
                acquisition.discover(self.config, self.cancel)
            request.assert_called_once()
        self.assertEqual(document.availability, Availability.ABSTRACT_ONLY)
        self.assertEqual(document.segments[0].text, SECRET)
        self.assertEqual(document.digest, document_digest(document.segments))
        candidate = document.candidate
        self.assertEqual(candidate.source_url, "https://arxiv.org/abs/2611.00001v1")
        self.assertEqual(candidate.urls, (candidate.source_url,))
        self.assertIsNone(candidate.pdf_url)
        self.assertEqual(candidate.source_version, "v1")
        self.assertEqual(acquisition.metrics["candidate_count"], 1)

    def test_declarations_rejected_before_elementtree(self):
        for prefix in (b'<!DOCTYPE feed>', b'<!DOCTYPE feed [<!ENTITY x "secret">]>',
                       b'<!ENTITY x SYSTEM "file:///outside">', b'<!doctype feed>'):
            with self.subTest(prefix=prefix), patch.object(arxiv.ET, "XMLPullParser") as parser:
                with self.assertRaisesRegex(arxiv.ArxivError, "^xml_declaration$"):
                    self.parse(prefix + atom(entry()))
                parser.assert_not_called()

    def test_encoding_size_and_malformed_xml(self):
        cases = [(b"\xff", "invalid_utf8"), (atom().replace(b"UTF-8", b"ISO-8859-1"), "xml_encoding"),
                 (b"<feed>", "malformed_xml"), (b"<root/>", "invalid_feed"),
                 (atom().replace(b"UTF-8", b"UTF-16"), "xml_encoding"),
                 (b"<feed>\x00</feed>", "malformed_xml")]
        for payload, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(arxiv.ArxivError, "^" + code + "$"):
                self.parse(payload)
        with self.assertRaisesRegex(network.NetworkError, "^response_byte_limit$"):
            self.parse(atom(entry()), replace(self.config, max_bytes=10))
        self.assertEqual(len(self.parse(b"\xef\xbb\xbf" + atom(entry())).candidates), 1)

    def test_max_three_entries_and_structural_bounds(self):
        batch = self.parse(atom(*(entry(f"2611.{index:05}v1") for index in range(5))))
        self.assertEqual(len(batch.candidates), 3)
        self.assertTrue(batch.truncated)
        cases = [atom(entry(abstract="x" * 201)), b'<feed>' + b'<x>' * 17 + b'</x>' * 17 + b'</feed>',
                 b'<feed>' + b'<x/>' * 4096 + b'</feed>']
        for payload in cases:
            with self.assertRaisesRegex(arxiv.ArxivError, "^xml_limit$"):
                self.parse(payload, replace(self.config, max_text_chars=200))
        self.assertEqual(self.parse(atom()).candidates, ())

    def test_bad_fields_safe_rejections_and_missing_abstract(self):
        bad = [entry(identifier="../../outside"),
               entry().replace("<title>", "<title>" + "x" * 1001),
               entry().replace("<summary>", "<summary><nested/>"),
               entry().replace("<title>", "<title>one</title><title>"),
               entry().replace("</entry>", "<author><name>" + "x" * 301 + "</name></author></entry>"),
               entry().replace("</entry>", "<author><name>A</name></author>" * 65 + "</entry>")]
        for record in bad:
            batch = self.parse(atom(record))
            self.assertEqual(batch.candidates, ())
            self.assertEqual([(i.code, i.record_index) for i in batch.issues], [("invalid_record", 0)])
        batch = self.parse(atom(entry(), entry()))
        self.assertEqual(len(batch.candidates), 1)
        self.assertEqual(batch.issues[0].record_index, 1)
        acquisition = arxiv.ArxivAcquisition()
        with patch.object(network, "bounded_request", side_effect=self.mocked_request(atom(entry(abstract=None)))):
            batch = acquisition.discover(self.config, self.cancel)
        self.assertEqual(acquisition.fetch(batch.candidates[0], self.config, self.cancel).availability,
                         Availability.UNAVAILABLE)

    def test_fetch_rejects_foreign_config_candidate_and_cancellation(self):
        acquisition = arxiv.ArxivAcquisition()
        with patch.object(network, "bounded_request", side_effect=self.mocked_request(atom(entry()))):
            candidate = acquisition.discover(self.config, self.cancel).candidates[0]
        for other, config in ((replace(candidate, title="changed"), self.config),
                              (candidate, replace(self.config, max_bytes=1))):
            with self.assertRaises(arxiv.ArxivError):
                acquisition.fetch(other, config, self.cancel)
        with self.assertRaises(CancelledError):
            acquisition.fetch(candidate, self.config, CancelToken(True))
        with self.assertRaises(CancelledError):
            arxiv.ArxivAcquisition().discover(self.config, CancelToken(True))
        with self.assertRaises(CancelledError):
            arxiv.parse_atom(atom(entry()), self.config, CancelToken(True), time.monotonic() + 15, {})

    def test_failure_clears_cache_and_records_sanitized_metrics(self):
        acquisition = arxiv.ArxivAcquisition()
        with patch.object(network, "bounded_request", side_effect=OSError("SECRET private")):
            with self.assertRaises(OSError):
                acquisition.discover(self.config, self.cancel)
        self.assertEqual(acquisition.metrics["error_code"], "acquisition_failed")
        self.assertNotIn("SECRET", json.dumps(acquisition.metrics))
        self.assertEqual(acquisition._candidates, ())

    def test_cancellation_during_xml_chunks_and_expired_parse(self):
        token = Mock()
        token.raise_if_cancelled.side_effect = [None, None, CancelledError("cancelled")]
        with self.assertRaises(CancelledError):
            arxiv.parse_atom(atom(entry(abstract="x" * 10_000)), self.config, token,
                             time.monotonic() + 15, {})
        with self.assertRaisesRegex(network.NetworkError, "^deadline_exceeded$"):
            arxiv.parse_atom(atom(), self.config, self.cancel, time.monotonic() - 1, {})


class CoordinatorTests(OfflineCase):
    def test_exclusive_across_states_and_three_second_window(self):
        deadline = time.monotonic() + 15
        with network.coordinated(self.cancel, deadline):
            with self.assertRaisesRegex(network.NetworkError, "^lock_busy$"):
                with network.coordinated(self.cancel, deadline):
                    self.fail("overlap")
        record = network.COORDINATOR / "arxiv-pacing.json"
        self.assertGreater(json.loads(record.read_text())["last_finished"], time.time() - 1)
        clock = Mock()
        origin = json.loads(record.read_text())["monotonic_finished"]
        clock.value = origin
        clock.side_effect = lambda: clock.value
        sleeps = []
        def advance(seconds):
            sleeps.append(seconds)
            clock.value += seconds
        with patch.object(network.time, "monotonic", clock), patch.object(
                network.time, "time", return_value=json.loads(record.read_text())["last_finished"]), patch.object(
                network.time, "sleep", side_effect=advance):
            with network.coordinated(self.cancel, origin + 15):
                self.assertGreaterEqual(clock.value, origin + 3)
        self.assertGreaterEqual(sum(sleeps), 3 - 1e-9)

    def test_malformed_pacing_and_stale_lock_fail_closed(self):
        network.COORDINATOR.mkdir()
        path = network.COORDINATOR / "arxiv-pacing.json"
        for raw in (b'{}', b'[]', b'bad', b'{"last_finished": NaN}', b'{"last_finished": true}',
                    b'{"last_finished": 1, "extra": 2}', b'{"last_finished": 1, "last_finished": 2}',
                    b'{"last_finished": 1e999}', b'{"last_finished": 9999999999999}', b'x' * 300):
            path.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaisesRegex(network.NetworkError, "^invalid_pacing$"):
                with network.coordinated(self.cancel, time.monotonic() + 15):
                    self.fail("malformed pacing accepted")
        path.unlink()
        lock = network.COORDINATOR / "arxiv.lock"
        lock.write_text("malformed lock remains exclusive")
        with self.assertRaisesRegex(network.NetworkError, "^lock_busy$"):
            with network.coordinated(self.cancel, time.monotonic() + 15):
                self.fail("stale lock accepted")
        self.assertTrue(lock.exists())

    def test_cancel_and_deadline_in_rate_window(self):
        with network.coordinated(self.cancel, time.monotonic() + 15):
            pass
        with self.assertRaises(network.NetworkError):
            with network.coordinated(self.cancel, time.monotonic() + 0.05):
                self.fail("rate bypass")
        with self.assertRaises(CancelledError):
            with network.coordinated(CancelToken(True), time.monotonic() + 15):
                self.fail("cancel bypass")

    def test_state_link_and_hardlink_rejected_before_write(self):
        with patch.object(Path, "is_symlink", return_value=True):
            with self.assertRaisesRegex(network.NetworkError, "^unsafe_state$"):
                with network.coordinated(self.cancel, time.monotonic() + 15):
                    self.fail("unsafe state")
        original, linked = self.root / "original", self.root / "linked"
        original.write_text("untouched")
        try:
            os.link(original, linked)
        except OSError:
            self.skipTest("host disallows hardlinks")
        with self.assertRaisesRegex(network.NetworkError, "^unsafe_state$"):
            network.safe_path(linked)
        self.assertEqual(original.read_text(), "untouched")

    def test_other_acquisition_state_cannot_bypass_coordinator(self):
        with network.coordinated(self.cancel, time.monotonic() + 15), patch.object(
                network, "bounded_request") as request:
            with self.assertRaisesRegex(network.NetworkError, "^lock_busy$"):
                arxiv.ArxivAcquisition().discover(replace(self.config, state_root=self.root / "alternate"), self.cancel)
            request.assert_not_called()

    def test_forward_wall_clock_jump_still_waits_monotonic_window(self):
        with network.coordinated(self.cancel, time.monotonic() + 15):
            pass
        record = json.loads((network.COORDINATOR / "arxiv-pacing.json").read_text())
        clock = Mock()
        clock.value = record["monotonic_finished"]
        clock.side_effect = lambda: clock.value
        def advance(seconds):
            clock.value += seconds
        with patch.object(network.time, "time", return_value=record["last_finished"] + 3600), patch.object(
                network.time, "monotonic", clock), patch.object(network.time, "sleep", side_effect=advance):
            with network.coordinated(self.cancel, clock.value + 15):
                self.assertGreaterEqual(clock.value, record["monotonic_finished"] + 3)


class LiveCLITests(OfflineCase):
    def args(self, **changes):
        values = {"mode": "live", "max-items": 3, "max-requests": 1, "retries": 0,
                  "request-timeout": 10, "deadline": 15, "config": self.root / "topic.toml",
                  "state-dir": self.root / "var/live-check"}
        values.update(changes)
        args = ["discover", "--metadata-only"]
        for key, value in values.items():
            args.extend(["--" + key, str(value)])
        return args

    def test_mocked_dry_run_real_workflow_and_sanitized_evidence(self):
        # Redirect ALL runtime and evidence into a disposable ignored root.
        (self.root / "topic.toml").write_text(
            'topic="Toy"\nquery=' + json.dumps(arxiv.FROZEN_QUERY) +
            '\nacquisition_mode="replay"\n', encoding="utf-8")
        output = StringIO()
        with patch.object(cli, "ROOT", self.root), patch.object(network, "ROOT", self.root), patch.object(
                network, "bounded_request", side_effect=self.mocked_request(atom(entry()))) as request, redirect_stdout(output):
            code = cli.main(self.args())
        self.assertEqual(code, 2)
        request.assert_called_once()
        result = json.loads(output.getvalue())
        self.assertEqual(result["state"], "partial")
        self.assertEqual(result["mode"], "live")
        self.assertEqual(result["counts"], {"partial": 1})
        evidence = (self.root / "evidence/live-metadata.json").read_text()
        self.assertNotIn(SECRET, evidence + output.getvalue())
        self.assertNotIn("Invented Author", evidence + output.getvalue())
        self.assertEqual(json.loads(evidence)["request_count"], 1)
        self.assertEqual(json.loads(evidence)["g2_status"], "not_assessed")
        private = self.root / "var/live-check/reading-list.md"
        self.assertTrue(private.is_file())
        self.assertIn("Acquisition: live", private.read_text())

    def test_cli_rejects_weakened_bounds_and_wrong_state(self):
        for option, value in (("max-items", 4), ("max-requests", 2), ("retries", 1),
                              ("request-timeout", 11), ("deadline", 16)):
            with self.subTest(option=option), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.build_parser().parse_args(self.args(**{option: value}))
        with patch.object(cli, "ROOT", self.root), patch.object(cli, "ArxivAcquisition") as acquire, redirect_stdout(StringIO()):
            self.assertEqual(cli.main(self.args(**{"state-dir": self.root / "alternate"})), 1)
            acquire.assert_not_called()

    def test_cli_config_cannot_weaken_bounds_or_change_query(self):
        path = self.root / "topic.toml"
        for addition in ('max_items=4\n', 'timeout_seconds=11\n', 'deadline_seconds=16\n',
                         'max_bytes=2000001\n', 'max_text_chars=200001\n'):
            path.write_text('topic="Toy"\nquery=' + json.dumps(arxiv.FROZEN_QUERY) + "\n" + addition)
            with patch.object(cli, "ROOT", self.root), self.assertRaises(ValueError):
                cli._config(path, self.root / "var/live-check", live=True)
        path.write_text('topic="Toy"\nquery="different"\n')
        with patch.object(cli, "ROOT", self.root), self.assertRaises(ValueError):
            cli._config(path, self.root / "var/live-check", live=True)


if __name__ == "__main__":
    unittest.main()
