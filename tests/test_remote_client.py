import json
import hashlib
import hmac
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from mordecai.engineering.remote_client import RemoteClient


class PairHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    challenge = "fixture-challenge"

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/pair/challenge":
            response = {"status": "challenge", "client_id": payload.get("client_id"), "challenge": self.challenge}
        elif self.path == "/pair/response":
            expected = hmac.new(
                b"pair-secret",
                f"{payload.get('client_id')}.{self.challenge}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if payload.get("response") != expected:
                response = {"status": "denied", "error": "pairing response mismatch"}
            else:
                response = {"status": "approved", "host_id": "host-1", "token": "token-1"}
        else:
            response = {"status": "denied", "error": "unsupported route"}
        body = json.dumps(response).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_remote_pair_requires_approval_and_pairing_succeeds(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), PairHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = RemoteClient()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with pytest.raises(RuntimeError, match="approval is required"):
            client.pair_with_host(base, "pair-secret")
        host = client.pair_with_host(base, "pair-secret", approve_on_host=lambda: True)
        assert host.host_id == "host-1"
        assert host.token == "token-1"
    finally:
        server.shutdown()


def test_remote_certificate_fingerprint_mismatch_is_rejected(monkeypatch):
    client = RemoteClient()
    monkeypatch.setattr(client, "_peer_certificate_fingerprint", lambda _url: "a" * 64)

    try:
        client.pair_with_host(
            "https://127.0.0.1:8765",
            "pair-secret",
            approve_on_host=lambda: True,
            expected_certificate_fingerprint="b" * 64,
        )
    except RuntimeError as exc:
        assert "fingerprint mismatch" in str(exc)
    else:
        raise AssertionError("TLS certificate mismatch was accepted")


def test_remote_discovery_is_bounded_and_uses_verified_local_metadata(monkeypatch):
    import json
    import socket
    from mordecai.engineering.remote_client import RemoteClient

    class FakeSocket:
        def settimeout(self, timeout_s):
            self.timeout_s = timeout_s
        def setsockopt(self, *args):
            pass
        def sendto(self, data, address):
            assert data == b"MORDECAI_WORKER_DISCOVER"
        def recvfrom(self, size):
            payload = json.dumps({
                "service": "mordecai-worker",
                "host_id": "worker-local",
                "base_url": "http://127.0.0.1:8765",
                "capabilities": {"engineering": True},
            }).encode("utf-8")
            return payload, ("127.0.0.1", 8765)
        def close(self):
            pass

    monkeypatch.setattr(socket, "socket", lambda *args: FakeSocket())
    client = RemoteClient()

    hosts = client.discover_hosts(timeout_s=0.5)

    assert len(hosts) == 1
    assert hosts[0].host_id == "worker-local"
    assert hosts[0].token == ""


def test_remote_rejects_external_plain_http_and_response_credentials():
    client = RemoteClient()
    with pytest.raises(RuntimeError, match="loopback"):
        client._request("POST", "http://example.com/pair", data={"x": 1})
    with pytest.raises(RuntimeError, match="credentials"):
        client._request("GET", "https://user:password@example.com/api")
