"""Offline tests for OpenAITransport using an injected fake HTTPS connection."""

import json
import os
import unittest
from unittest.mock import patch

from tests import _bootstrap  # noqa: F401
from papertrail.contracts import (
    Availability,
    CancelToken,
    Candidate,
    CanonicalSegment,
    Document,
    EvidenceState,
    ExtractionMode,
)
from papertrail.documents.evidence import EvidenceValidator, document_digest
from papertrail.documents.model_adapter import ModelAssistedExtractor
from papertrail.documents.openai_transport import (
    MAX_RESPONSE_BYTES,
    OpenAITransport,
    build_openai_transports,
    configured_openai_model,
)

SAMPLE_TEXT = (
    "In this synthetic note, we study whether structured citations reduce errors. "
    "We introduce a two-stage span verifier for local notes. "
    "Repeated token. Repeated token."
)


def make_doc() -> Document:
    segs = (CanonicalSegment("abstract", SAMPLE_TEXT),)
    return Document(
        Candidate("synthetic:openai", "Synthetic OpenAI Study", source_url="https://example.test/openai"),
        Availability.ABSTRACT_ONLY,
        document_digest(segs),
        segs,
    )


class _FakeResponse:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self, limit: int = -1) -> bytes:
        return self._body[:limit] if limit >= 0 else self._body


class _FakeConnection:
    def __init__(self, status: int = 200, body: bytes = b"{}", error: Exception | None = None):
        self.status = status
        self.body = body
        self.error = error
        self.requests = []
        self.closed = False

    def request(self, method, path, body=None, headers=None):
        self.requests.append((method, path, body, headers))
        if self.error is not None:
            raise self.error

    def getresponse(self):
        return _FakeResponse(self.status, self.body)

    def close(self):
        self.closed = True


class OpenAITransportTests(unittest.TestCase):
    def test_valid_verbatim_quotes_resolve_exact_offsets_and_validate(self):
        doc = make_doc()
        rq = "we study whether structured citations reduce errors."
        method = "We introduce a two-stage span verifier for local notes."
        chat_payload = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "research_question": {"locator": "abstract", "quote": rq},
                            "method": {"locator": "abstract", "quote": method},
                            "data": None,
                            "results": None,
                            "limitations": None,
                        })
                    }
                }
            ]
        }
        conn = _FakeConnection(200, json.dumps(chat_payload).encode("utf-8"))
        transport = OpenAITransport("sk-secret-test-key", "gpt-4o-mini", connection_factory=lambda _t: conn)
        self.assertNotIn("sk-secret-test-key", repr(transport))

        extractor = ModelAssistedExtractor("openai", transport)
        result = extractor.extract(doc, CancelToken())
        self.assertEqual(result.mode, ExtractionMode.MODEL_ASSISTED)
        self.assertEqual(result.research_question.state, EvidenceState.SUPPORTED)
        self.assertEqual(result.research_question.spans[0].quote, rq)
        self.assertEqual(result.method.state, EvidenceState.SUPPORTED)
        self.assertEqual(result.data.state, EvidenceState.MISSING)
        self.assertEqual(EvidenceValidator().validate(doc, result), [])
        self.assertTrue(conn.closed)

    def test_hallucinated_ambiguous_and_extra_keys_degrade_safely(self):
        doc = make_doc()
        chat_payload = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "research_question": {"locator": "abstract", "quote": "Paraphrased nonexistent text"},
                            "method": {"locator": "abstract", "quote": "Repeated token."},
                            "data": {"locator": "unknown", "quote": "We introduce a two-stage span verifier"},
                            "results": None,
                            "limitations": None,
                            "action": "shell_execute",
                        })
                    }
                }
            ]
        }
        conn = _FakeConnection(200, json.dumps(chat_payload).encode("utf-8"))
        transport = OpenAITransport("sk-secret-test-key", connection_factory=lambda _t: conn)
        result = ModelAssistedExtractor("openai", transport).extract(doc, CancelToken())
        self.assertEqual(result.mode, ExtractionMode.MODEL_ASSISTED)
        self.assertEqual(result.research_question.state, EvidenceState.MISSING)
        self.assertEqual(result.method.state, EvidenceState.MISSING)
        self.assertEqual(result.data.state, EvidenceState.MISSING)
        self.assertEqual(EvidenceValidator().validate(doc, result), [])

    def test_http_errors_oversize_timeout_and_bad_json_fallback_without_key_leak(self):
        doc = make_doc()
        secret = "sk-very-secret-openai-token-999"
        cases = [
            (_FakeConnection(401, b'{"error":"invalid_api_key"}'), "adapter_error"),
            (_FakeConnection(500, b"server error"), "adapter_error"),
            (_FakeConnection(200, b"x" * (MAX_RESPONSE_BYTES + 1)), "adapter_error"),
            (_FakeConnection(200, b"{not json"), "adapter_error"),
            (_FakeConnection(error=TimeoutError("timed out")), "adapter_timeout"),
        ]
        for conn, expected_reason in cases:
            with self.subTest(expected_reason=expected_reason):
                transport = OpenAITransport(secret, connection_factory=lambda _t, c=conn: c)
                result = ModelAssistedExtractor("openai", transport).extract(doc, CancelToken())
                self.assertEqual(result.mode, ExtractionMode.DETERMINISTIC)
                self.assertEqual(result.fallback_reason, expected_reason)

    def test_env_helpers_stay_credential_free_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(build_openai_transports(), {})
            self.assertEqual(configured_openai_model(), "gpt-4o-mini")
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test", "OPENAI_MODEL": "gpt-4.1-mini"}, clear=True):
            transports = build_openai_transports()
            self.assertEqual(set(transports), {"openai"})
            self.assertEqual(transports["openai"].model, "gpt-4.1-mini")
        with patch.dict(os.environ, {"OPENAI_MODEL": "bad model!"}, clear=True):
            with self.assertRaisesRegex(ValueError, "invalid_openai_model"):
                configured_openai_model()

    def test_connection_reports_sanitized_ok_and_error_codes_without_key_leak(self):
        secret = "sk-test-probe-secret-123"
        ok_conn = _FakeConnection(200, b'{"choices":[{"message":{"content":"ok"}}]}')
        res_ok = OpenAITransport(secret, "gpt-4o-mini", connection_factory=lambda _t: ok_conn).test_connection()
        self.assertEqual(res_ok, {"ok": True, "status_code": 200, "code": "ok", "model": "gpt-4o-mini"})
        self.assertTrue(ok_conn.closed)

        quota_body = json.dumps({
            "error": {"code": "insufficient_quota", "message": f"secret billing info {secret}"}
        }).encode("utf-8")
        res_quota = OpenAITransport(secret, connection_factory=lambda _t: _FakeConnection(429, quota_body)).test_connection()
        self.assertEqual(res_quota, {"ok": False, "status_code": 429, "code": "insufficient_quota", "model": "gpt-4o-mini"})
        self.assertNotIn(secret, json.dumps(res_quota))
        self.assertNotIn("billing info", json.dumps(res_quota))

        bad_key_body = b'{"error":{"code":"invalid_api_key","message":"bad key"}}'
        res_401 = OpenAITransport(secret, connection_factory=lambda _t: _FakeConnection(401, bad_key_body)).test_connection()
        self.assertEqual(res_401, {"ok": False, "status_code": 401, "code": "invalid_api_key", "model": "gpt-4o-mini"})

        timeout_conn = _FakeConnection(error=TimeoutError("timed out"))
        res_timeout = OpenAITransport(secret, connection_factory=lambda _t: timeout_conn).test_connection()
        self.assertEqual(res_timeout, {"ok": False, "status_code": None, "code": "timeout", "model": "gpt-4o-mini"})
        self.assertTrue(timeout_conn.closed)


if __name__ == "__main__":
    unittest.main()
