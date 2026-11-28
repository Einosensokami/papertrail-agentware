"""Single-attempt DNS-pinned TLS transport; checkout-local exclusive pacing."""
from contextlib import contextmanager
import http.client
import ipaddress
import json
import math
import base64
import subprocess
import sys
import os
from pathlib import Path
import socket
import stat
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[3]
COORDINATOR = ROOT / "var" / "live-check"
HOST = "export.arxiv.org"
FROZEN_QUERY = 'all:"retrieval-augmented generation" AND all:evaluation'
ERRORS = frozenset({"invalid_url", "dns_failed", "destination_blocked", "tls_failed",
                    "network_failed", "request_timeout", "deadline_exceeded",
                    "redirect_blocked", "http_status", "response_encoding",
                    "response_byte_limit", "worker_failed", "lock_busy",
                    "unsafe_state", "invalid_pacing", "state_io", "tls_unavailable"})


class NetworkError(ValueError):
    def __init__(self, code):
        self.code = code if code in ERRORS else "network_failed"
        super().__init__(self.code)


def check(cancel, deadline):
    cancel.raise_if_cancelled()
    if time.monotonic() >= deadline:
        raise NetworkError("deadline_exceeded")


def safe_path(path):
    path = Path(path).absolute()
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise NetworkError("unsafe_state")
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise NetworkError("unsafe_state")
    if path.resolve() != path:
        raise NetworkError("unsafe_state")
    if path.exists():
        info = path.stat()
        if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise NetworkError("unsafe_state")
    return path


def _read_pacing(path):
    safe_path(path)
    if not path.exists():
        return None
    before = path.stat()
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise NetworkError("unsafe_state")
        raw = stream.read(257)
    try:
        value = json.loads(raw)
        stamp = value["last_finished"]
        monotonic_stamp = value["monotonic_finished"]
        # Canonical encoding also rejects duplicate/extra keys and trailing junk.
        if (len(raw) > 256 or set(value) != {"last_finished", "monotonic_finished"} or
                type(stamp) not in (int, float) or not math.isfinite(stamp) or
                stamp <= 0 or stamp > time.time() or
                type(monotonic_stamp) not in (int, float) or not math.isfinite(monotonic_stamp) or
                monotonic_stamp <= 0 or monotonic_stamp > time.monotonic() or
                raw != json.dumps(value, sort_keys=True).encode("ascii")):
            raise ValueError
        return stamp, monotonic_stamp
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise NetworkError("invalid_pacing") from None


@contextmanager
def coordinated(cancel, deadline):
    """All states share this lock. Stale locks are never automatically broken."""
    check(cancel, deadline)
    root = safe_path(COORDINATOR)
    root.mkdir(parents=True, exist_ok=True)
    safe_path(root)
    lock = safe_path(root / "arxiv.lock")
    pacing = safe_path(root / "arxiv-pacing.json")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise NetworkError("lock_busy") from None
    preserve_lock = False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(b'{"version":1}')
            stream.flush()
            os.fsync(stream.fileno())
        stamp = _read_pacing(pacing)
        if stamp is not None:
            wall_stamp, monotonic_stamp = stamp
            wait_until = time.monotonic() + max(
                0.0, 3.0 - (time.time() - wall_stamp),
                3.0 - (time.monotonic() - monotonic_stamp))
            while time.monotonic() < wait_until:
                check(cancel, deadline)
                time.sleep(max(0, min(0.05, wait_until - time.monotonic())))
        check(cancel, deadline)
        try:
            yield
        finally:
            # Lock stays held until the child has stopped and pacing is durable.
            preserve_lock = True
            safe_path(pacing)
            temporary = safe_path(root / "arxiv-pacing.tmp")
            with temporary.open("xb") as stream:
                stream.write(json.dumps({"last_finished": time.time(),
                                         "monotonic_finished": time.monotonic()}, sort_keys=True).encode("ascii"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, pacing)
            preserve_lock = False
    finally:
        if not preserve_lock:
            safe_path(lock).unlink()


def validate_url(url):
    try:
        if not isinstance(url, str) or len(url) > 2048 or any(ord(c) <= 32 or ord(c) >= 127 for c in url):
            raise ValueError
        parsed = urlsplit(url)
        query = parse_qs(parsed.query, strict_parsing=True)
        if (parsed.scheme != "https" or parsed.netloc != HOST or
                parsed.hostname != HOST or parsed.port not in (None, 443) or
                parsed.username is not None or parsed.password is not None or
                parsed.path != "/api/query" or parsed.fragment or
                set(query) != {"search_query", "start", "max_results"} or
                query["search_query"] != [FROZEN_QUERY] or query["start"] != ["0"] or
                query["max_results"] != ["3"]):
            raise ValueError
        return parsed.path + "?" + parsed.query
    except (ValueError, TypeError):
        raise NetworkError("invalid_url") from None


def resolve_destination():
    try:
        addresses = socket.getaddrinfo(HOST, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    except OSError:
        raise NetworkError("dns_failed") from None
    if not addresses or len(addresses) > 64:
        raise NetworkError("destination_blocked")
    for family, kind, proto, _, address in addresses:
        try:
            ip = ipaddress.ip_address(address[0])
            if (family not in (socket.AF_INET, socket.AF_INET6) or
                    kind != socket.SOCK_STREAM or proto != socket.IPPROTO_TCP or
                    address[1] != 443 or not ip.is_global or ip.is_multicast or ip.is_reserved or
                    (family == socket.AF_INET and ip.version != 4) or
                    (family == socket.AF_INET6 and ip.version != 6)):
                raise ValueError
            if family == socket.AF_INET6 and (
                    ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip.scope_id or address[2:] != (0, 0)):
                raise ValueError
        except (ValueError, TypeError, IndexError):
            raise NetworkError("destination_blocked") from None
    # No address fallback, even if DNS supplies several addresses.
    return addresses[0][0], addresses[0][4]


class PinnedHTTPSConnection(http.client.HTTPConnection):
    def __init__(self, family, address, timeout):
        # SSL is deliberately lazy: an unavailable native TLS runtime must not
        # disable offline replay/help. Live access fails closed before DNS.
        try:
            import ssl
        except ImportError:
            raise NetworkError("tls_unavailable") from None
        super().__init__(HOST, port=443, timeout=timeout)
        self._context = ssl.create_default_context()
        self.family, self.address = family, address

    def connect(self):
        import ssl
        raw = socket.socket(self.family, socket.SOCK_STREAM, socket.IPPROTO_TCP)
        try:
            raw.settimeout(self.timeout)
            raw.connect(self.address)  # Numeric sockaddr; no hostname re-resolution.
            self.sock = self._context.wrap_socket(raw, server_hostname=HOST)
        except ssl.SSLError:
            raw.close()
            raise NetworkError("tls_failed") from None
        except BaseException:
            raw.close()
            raise


def _exchange(url, max_bytes, send):
    """Worker-only function; direct http.client has no proxies/redirects/retries."""
    target = validate_url(url)
    family, address = resolve_destination()
    connection = PinnedHTTPSConnection(family, address, 10.0)
    try:
        connection.connect()
        send(("request", 1))
        connection.request("GET", target, headers={"Host": HOST, "Accept": "application/atom+xml",
                           "Accept-Encoding": "identity", "Connection": "close",
                           "User-Agent": "PaperTrail/0.1 metadata-only research check"})
        response = connection.getresponse()
        send(("status", response.status))
        if 300 <= response.status < 400:
            raise NetworkError("redirect_blocked")
        if response.status != 200:
            raise NetworkError("http_status")
        if response.getheader("Content-Encoding", "identity").lower() != "identity":
            raise NetworkError("response_encoding")
        content_type = response.getheader("Content-Type", "").lower()
        if "charset=" in content_type and content_type.split("charset=", 1)[1].strip(' "') != "utf-8":
            raise NetworkError("response_encoding")
        length = response.getheader("Content-Length")
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length) > 10):
            raise NetworkError("response_byte_limit")
        if length is not None and int(length) > max_bytes:
            raise NetworkError("response_byte_limit")
        total = 0
        while True:
            chunk = response.read1(min(65536, max_bytes + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            send(("bytes", total))
            if total > max_bytes:
                raise NetworkError("response_byte_limit")
            send(("chunk", chunk))
        if length is not None and total != int(length):
            raise NetworkError("network_failed")
    finally:
        connection.close()


def _worker(pipe, url, max_bytes):
    try:
        _exchange(url, max_bytes, pipe.send)
        pipe.send(("done", None))
    except Exception as exc:
        code = (exc.code if isinstance(exc, NetworkError) else
                "request_timeout" if isinstance(exc, TimeoutError) else "network_failed")
        pipe.send(("error", code))
    finally:
        pipe.close()


class _OutputPipe:
    """Bounded child protocol: coalesce tiny HTTP chunks before base64 output."""
    def __init__(self):
        self.body = bytearray()
        self.byte_count = 0
        self.reported_bytes = 0

    def _emit(self, kind, value):
        sys.stdout.write(json.dumps([kind, value], separators=(",", ":")) + "\n")
        sys.stdout.flush()

    def send(self, message):
        kind, value = message
        if kind == "chunk":
            self.body.extend(value)
        elif kind == "bytes":
            self.byte_count = value
            if value - self.reported_bytes >= 65536:
                self._emit("bytes", value)
                self.reported_bytes = value
        elif kind in ("done", "error"):
            self._emit("bytes", self.byte_count)
            if kind == "done":
                self._emit("chunk", base64.b64encode(self.body).decode("ascii"))
            self._emit(kind, value)
        else:
            self._emit(kind, value)

    def close(self):
        pass


def _consume_output(output, max_bytes, metrics, complete):
    if len(output) > max_bytes * 2 + 65536:
        raise NetworkError("worker_failed")
    chunks, total, done, error = [], 0, False, None
    # A killed worker may leave an incomplete final line. Only complete messages
    # count as observations; the budget is always consumed by starting the child.
    lines = output.splitlines()
    if output and not output.endswith(b"\n"):
        lines = lines[:-1]
    try:
        for line in lines:
            kind, value = json.loads(line)
            if kind == "chunk":
                chunk = base64.b64decode(value, validate=True)
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError
                chunks.append(chunk)
            elif kind in ("request", "status", "bytes"):
                key = {"request": "request_count", "status": "http_status", "bytes": "byte_count"}[kind]
                if type(value) is not int or value < 0:
                    raise ValueError
                metrics[key] = value
            elif kind == "error":
                error = value
            elif kind == "done":
                done = True
            else:
                raise ValueError
    except (ValueError, TypeError):
        raise NetworkError("worker_failed") from None
    if complete:
        if error:
            raise NetworkError(error)
        if not done:
            raise NetworkError("worker_failed")
    return b"".join(chunks)


def bounded_request(url, max_bytes, cancel, deadline, metrics):
    validate_url(url)
    check(cancel, deadline)
    end = min(deadline, time.monotonic() + 10.0)
    # Anonymous subprocess pipes avoid multiprocessing's Windows named-pipe ACL
    # dependency. A controlled child emits at most the byte cap plus base64 framing.
    command = [sys.executable, "-c",
               "from papertrail.documents.network import _worker, _OutputPipe; "
               "import sys; _worker(_OutputPipe(), sys.argv[1], int(sys.argv[2]))",
               url, str(max_bytes)]
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, cwd=ROOT, env=env)
    output = b""
    try:
        while True:
            check(cancel, deadline)
            if time.monotonic() >= end:
                raise NetworkError("request_timeout")
            try:
                output, _ = process.communicate(timeout=0.025)
                break
            except subprocess.TimeoutExpired:
                pass
        result = _consume_output(output, max_bytes, metrics, complete=True)
        check(cancel, deadline)
        return result
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            # Drain even if the child exited between the last poll and a stop.
            output, _ = process.communicate(timeout=1.0)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        try:
            if output:
                _consume_output(output, max_bytes, metrics, complete=False)
        finally:
            if process.stdout:
                process.stdout.close()
