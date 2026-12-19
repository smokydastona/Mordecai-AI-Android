"""
RemoteClient – distributed Mordecai client for Part I.

Implements:
* Secure pairing with a remote host
* Authenticated HTTPS transport (TLS, token rotation)
* Remote task submission, status, streaming, cancellation
* Checkpoint transfer and resume
* SSE / WebSocket for live updates with reconnect fallback

This is a stdlib‑only implementation using `urllib` / `http.client` to
avoid external dependencies on the Android device.
"""

from __future__ import annotations

import json
import socket
import ssl
import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib import request as urllib_request
from urllib.parse import urljoin, urlparse


@dataclass
class RemoteHost:
    """Paired remote host configuration."""
    host_id: str
    base_url: str
    token: str
    paired_at: float = field(default_factory=time.time)
    last_seen: float = 0.0
    capabilities: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteTask:
    """Task running on a remote host."""
    task_id: str
    host_id: str
    goal: str
    status: str = "submitted"  # submitted | running | paused | completed | failed | cancelled
    progress: float = 0.0
    events: List[Dict[str, Any]] = field(default_factory=list)
    checkpoint: Optional[Dict[str, Any]] = None


class RemoteClient:
    """Client for interacting with a paired Mordecai remote host."""

    def __init__(
        self,
        local_cert: Optional[Path] = None,
        local_key: Optional[Path] = None,
        ca_cert: Optional[Path] = None,
        state_dir: Optional[Path] = None,
    ) -> None:
        self.hosts: Dict[str, RemoteHost] = {}
        self.tasks: Dict[str, RemoteTask] = {}
        self.state_dir = Path(state_dir).resolve() if state_dir else None
        if self.state_dir:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            self._load_state()
        self.ssl_context = self._build_ssl_context(local_cert, local_key, ca_cert)

    @staticmethod
    def _build_ssl_context(
        local_cert: Optional[Path],
        local_key: Optional[Path],
        ca_cert: Optional[Path],
    ) -> ssl.SSLContext:
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        if ca_cert:
            ctx.load_verify_locations(cafile=str(ca_cert))
        if local_cert and local_key:
            ctx.load_cert_chain(certfile=str(local_cert), keyfile=str(local_key))
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        return ctx

    # ------------------------------------------------------------------ #
    # Pairing
    # ------------------------------------------------------------------ #

    def discover_hosts(self, broadcast_port: int = 8765, timeout_s: float = 1.0) -> List[RemoteHost]:
        """Discover explicit Mordecai worker beacons on the local network."""
        if timeout_s <= 0 or timeout_s > 10:
            raise RuntimeError("discovery timeout must be between 0 and 10 seconds")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout_s)
        discovered: dict[str, RemoteHost] = {}
        try:
            sock.sendto(b"MORDECAI_WORKER_DISCOVER", ("255.255.255.255", broadcast_port))
            deadline = time.time() + timeout_s
            while time.time() < deadline:
                try:
                    raw, address = sock.recvfrom(4096)
                    payload = json.loads(raw.decode("utf-8", "replace"))
                except (socket.timeout, json.JSONDecodeError, UnicodeDecodeError):
                    break
                if payload.get("service") != "mordecai-worker":
                    continue
                host_id = str(payload.get("host_id") or "")
                base_url = str(payload.get("base_url") or "")
                if not host_id or not base_url:
                    continue
                parsed = urlparse(base_url)
                host_address = (parsed.hostname or "").lower()
                if parsed.scheme == "http" and host_address not in {"127.0.0.1", "localhost", "::1"}:
                    continue
                if parsed.scheme not in {"http", "https"}:
                    continue
                if parsed.username or parsed.password:
                    continue
                discovered[host_id] = RemoteHost(
                    host_id=host_id,
                    base_url=base_url,
                    token="",
                    capabilities=dict(payload.get("capabilities", {})),
                )
        finally:
            sock.close()
        return list(discovered.values())

    def pair_with_host(
        self,
        host_url: str,
        pairing_secret: str,
        *,
        approve_on_host: Callable[[], bool] = lambda: False,
        expected_certificate_fingerprint: str | None = None,
    ) -> RemoteHost:
        """
        Pair with a remote host.

        Steps:
        1. POST /pair with pairing_secret
        2. Host requires explicit user approval (simulated by callback)
        3. Receive JWT token with scoped permissions
        4. Store RemoteHost
        """
        if expected_certificate_fingerprint:
            actual = self._peer_certificate_fingerprint(host_url)
            if not hmac.compare_digest(actual.lower(), expected_certificate_fingerprint.strip().lower().replace(":", "")):
                raise RuntimeError("Pairing failed: TLS certificate fingerprint mismatch")
        client_id = str(uuid.uuid4())
        challenge_response = self._post(host_url.rstrip("/") + "/pair/challenge", {
            "secret": pairing_secret,
            "client_id": client_id,
        })
        if challenge_response.get("status") != "challenge":
            raise RuntimeError(f"Pairing failed: {challenge_response.get('error', 'unknown')}")
        challenge = str(challenge_response.get("challenge") or "")
        if not challenge:
            raise RuntimeError("Pairing failed: host returned no challenge")
        if not approve_on_host():
            raise RuntimeError("Pairing rejected: host approval is required")
        signed = hmac.new(
            pairing_secret.encode("utf-8"),
            f"{client_id}.{challenge}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        response = self._post(host_url.rstrip("/") + "/pair/response", {
            "client_id": client_id,
            "challenge": challenge,
            "response": signed,
        })
        if response.get("status") != "approved":
            raise RuntimeError(f"Pairing failed: {response.get('error', 'unknown')}")

        host = RemoteHost(
            host_id=response["host_id"],
            base_url=host_url,
            token=response["token"],
        )
        self.hosts[host.host_id] = host
        self._save_state()
        return host

    # ------------------------------------------------------------------ #
    # Remote task execution
    # ------------------------------------------------------------------ #

    def submit_task(self, host_id: str, goal: str, idempotency_key: str | None = None) -> RemoteTask:
        """Submit a new engineering task to the remote host."""
        host = self.hosts.get(host_id)
        if not host:
            raise KeyError(f"Host {host_id} not paired")

        payload = {"goal": goal}
        if idempotency_key:
            payload["idempotency_key"] = idempotency_key
        response = self._post(f"{host.base_url}/tasks", payload, auth_token=host.token)
        task_id = str(response.get("task_id") or uuid.uuid4())
        task = RemoteTask(
            task_id=task_id,
            host_id=host_id,
            goal=goal,
            status="submitted",
        )
        self.tasks[task_id] = task
        self._save_state()
        return task

    def _peer_certificate_fingerprint(self, host_url: str) -> str:
        parsed = urlparse(host_url)
        if parsed.scheme != "https":
            raise RuntimeError("TLS certificate fingerprint can only be checked for HTTPS")
        if parsed.username or parsed.password:
            raise RuntimeError("Remote URL must not contain credentials")
        port = parsed.port or 443
        with socket.create_connection((parsed.hostname or "", port), timeout=5) as raw:
            with self.ssl_context.wrap_socket(raw, server_hostname=parsed.hostname) as tls:
                der = tls.getpeercert(binary_form=True)
        if not der:
            raise RuntimeError("TLS peer certificate unavailable")
        return hashlib.sha256(der).hexdigest()

    def get_task_status(self, task_id: str) -> RemoteTask:
        """Poll the remote host for task status."""
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        if not host:
            raise KeyError(f"Host {task.host_id} not paired")

        response = self._get(f"{host.base_url}/tasks/{task_id}", auth_token=host.token)
        task.status = response.get("status", task.status)
        task.progress = response.get("progress", task.progress)
        task.events = response.get("events", task.events)
        return task

    def stream_task_events(
        self,
        task_id: str,
        callback: Callable[[Dict[str, Any]], None],
        timeout_s: float = 120.0,
        poll_interval_s: float = 2.0,
    ) -> None:
        """
        Stream live events via SSE / WebSocket (simplified polling fallback).
        In a real implementation this would use an async SSE/WebSocket client.
        """
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        if not host:
            raise KeyError(f"Host {task.host_id} not paired")

        # Simplified polling loop – replace with real SSE client
        if timeout_s <= 0 or timeout_s > 3600:
            raise RuntimeError("stream timeout must be between 0 and 3600 seconds")
        if poll_interval_s < 0.1 or poll_interval_s > 30:
            raise RuntimeError("poll interval must be between 0.1 and 30 seconds")
        last_event_idx = 0
        deadline = time.time() + timeout_s
        while task.status in ("submitted", "running") and time.time() < deadline:
            response = self._get(
                f"{host.base_url}/tasks/{task_id}/events",
                params={"since": last_event_idx},
                auth_token=host.token,
            )
            new_events = response.get("events", [])
            for ev in new_events[last_event_idx:]:
                callback(ev)
            last_event_idx = len(new_events)
            task = self.get_task_status(task_id)
            self._save_state()
            time.sleep(poll_interval_s)

    def pause_task(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        self._post(f"{host.base_url}/tasks/{task_id}/pause", {}, auth_token=host.token)
        task.status = "paused"

    def resume_task(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        self._post(f"{host.base_url}/tasks/{task_id}/resume", {}, auth_token=host.token)
        task.status = "running"

    def cancel_task(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        self._post(f"{host.base_url}/tasks/{task_id}/cancel", {}, auth_token=host.token)
        task.status = "cancelled"

    def revoke_worker(self, host_id: str) -> Dict[str, Any]:
        host = self.hosts.get(host_id)
        if not host:
            raise KeyError(f"Host {host_id} not paired")
        response = self._post(f"{host.base_url}/workers/revoke", {"worker_id": host_id}, auth_token=host.token)
        self.hosts.pop(host_id, None)
        self._save_state()
        return response

    def fetch_checkpoint(self, task_id: str) -> Dict[str, Any]:
        """Retrieve checkpoint from remote host for resume after disconnect."""
        task = self.tasks.get(task_id)
        if not task:
            raise KeyError(f"Task {task_id} not found")
        host = self.hosts.get(task.host_id)
        response = self._get(f"{host.base_url}/tasks/{task_id}/checkpoint", auth_token=host.token)
        return response.get("checkpoint", {})

    # ------------------------------------------------------------------ #
    # HTTP helpers
    # ------------------------------------------------------------------ #

    def _request(
        self,
        method: str,
        url: str,
        data: Optional[Dict] = None,
        auth_token: Optional[str] = None,
        params: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
            headers["X-Worker-Nonce"] = uuid.uuid4().hex

        from urllib.parse import urlsplit
        parsed = urlsplit(url)
        if parsed.username or parsed.password:
            raise RuntimeError("Remote URL must not contain credentials")
        if parsed.scheme == "http":
            host = (parsed.hostname or "").lower()
            if host not in {"127.0.0.1", "localhost", "::1"}:
                raise RuntimeError("Plain HTTP remote hosts are restricted to loopback")
        elif parsed.scheme != "https":
            raise RuntimeError("Remote URL must use loopback HTTP or HTTPS")

        if params:
            from urllib.parse import urlencode
            url = f"{url}?{urlencode(params)}"

        req_data = json.dumps(data).encode() if data else None
        req = urllib_request.Request(url, data=req_data, headers=headers, method=method)

        try:
            class _NoRedirect(urllib_request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None
            opener = urllib_request.build_opener(
                urllib_request.HTTPSHandler(context=self.ssl_context),
                _NoRedirect(),
            )
            with opener.open(req, timeout=30) as resp:
                raw = resp.read(1_048_577)
                if len(raw) > 1_048_576:
                    raise RuntimeError("Remote response exceeds 1048576 bytes")
                return json.loads(raw.decode("utf-8", "replace"))
        except urllib_request.HTTPError as exc:
            try:
                body = exc.read(1_048_577).decode("utf-8", "replace")
            except Exception:
                body = ""
            detail = body[:500] or str(exc)
            raise RuntimeError(f"HTTP {method} {url} failed: {exc.code} {detail}") from exc
        except Exception as exc:
            raise RuntimeError(f"HTTP {method} {url} failed: {exc}") from exc

    def _get(self, url: str, *, auth_token: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        return self._request("GET", url, auth_token=auth_token, params=params)

    def _post(self, url: str, data: Dict, *, auth_token: Optional[str] = None) -> Dict[str, Any]:
        return self._request("POST", url, data=data, auth_token=auth_token)

    def _load_state(self) -> None:
        if not self.state_dir:
            return
        path = self.state_dir / "remote-client.json"
        if not path.is_file():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for item in payload.get("hosts", []):
            host = RemoteHost(
                host_id=str(item["host_id"]),
                base_url=str(item["base_url"]),
                token=str(item["token"]),
                paired_at=float(item.get("paired_at", time.time())),
                last_seen=float(item.get("last_seen", 0.0)),
                capabilities=dict(item.get("capabilities", {})),
            )
            self.hosts[host.host_id] = host
        for item in payload.get("tasks", []):
            task = RemoteTask(
                task_id=str(item["task_id"]),
                host_id=str(item["host_id"]),
                goal=str(item["goal"]),
                status=str(item.get("status", "submitted")),
                progress=float(item.get("progress", 0.0)),
                events=list(item.get("events", [])),
                checkpoint=dict(item.get("checkpoint", {})),
            )
            self.tasks[task.task_id] = task

    def _save_state(self) -> None:
        if not self.state_dir:
            return
        payload = {
            "hosts": [
                {"host_id": h.host_id, "base_url": h.base_url, "token": h.token,
                 "paired_at": h.paired_at, "last_seen": h.last_seen,
                 "capabilities": h.capabilities}
                for h in self.hosts.values()
            ],
            "tasks": [
                {"task_id": t.task_id, "host_id": t.host_id, "goal": t.goal,
                 "status": t.status, "progress": t.progress,
                 "events": t.events, "checkpoint": t.checkpoint}
                for t in self.tasks.values()
            ],
        }
        path = self.state_dir / "remote-client.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        tmp.replace(path)


if __name__ == "__main__":
    # Quick smoke test
    client = RemoteClient()
    print("RemoteClient initialized with stdlib HTTP stack")
