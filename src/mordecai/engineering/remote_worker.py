"""Authenticated stdlib HTTP worker server for Mordecai engineering tasks."""

from __future__ import annotations

import asyncio
import hmac
import json
import threading
import ssl
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from mordecai.engineering.permissions import TaskPermissions
from mordecai.engineering.worker_auth import WorkerAuthError, WorkerAuthStore, WorkerIdentity


class RemoteWorkerServer:
    def __init__(
        self,
        engineering_service,
        state_dir: Path,
        pairing_secret: str,
        *,
        approve_pairing: Callable[[str], bool] | None = None,
        host: str = "127.0.0.1",
        port: int = 0,
        tls_cert: Path | None = None,
        tls_key: Path | None = None,
        tls_ca: Path | None = None,
    ) -> None:
        if not pairing_secret.strip():
            raise ValueError("pairing_secret is required")
        self.engineering_service = engineering_service
        self.auth = WorkerAuthStore(state_dir)
        self.pairing_secret = pairing_secret
        self.approve_pairing = approve_pairing or (lambda _worker_id: False)
        self.task_owners: dict[str, str] = {}
        self.task_idempotency: dict[str, str] = {}
        self.task_lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "MordecaiWorker/1.0"

            def log_message(self, format: str, *args) -> None:
                return

            def _json(self, status: int, payload: dict) -> None:
                body = json.dumps(payload, sort_keys=True).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _body(self) -> dict:
                length = int(self.headers.get("Content-Length") or "0")
                if length > 1_048_576:
                    raise ValueError("request body exceeds 1048576 bytes")
                raw = self.rfile.read(length)
                if not raw:
                    return {}
                value = json.loads(raw.decode("utf-8"))
                if not isinstance(value, dict):
                    raise ValueError("JSON body must be an object")
                return value

            def _authorized(self, scope: str):
                authorization = self.headers.get("Authorization", "")
                if not authorization.startswith("Bearer "):
                    raise PermissionError("bearer token required")
                nonce = self.headers.get("X-Worker-Nonce", "")
                return owner.auth.verify_token(
                    authorization[7:].strip(), scope, nonce,
                )

            def do_POST(self):
                try:
                    body = self._body()
                    path = urlsplit(self.path).path
                    if path == "/pair/challenge":
                        secret = str(body.get("secret") or "")
                        worker_id = str(body.get("client_id") or "")
                        if not hmac.compare_digest(secret, owner.pairing_secret):
                            self._json(403, {"status": "denied", "error": "pairing secret rejected"})
                            return
                        if not worker_id or any(ch in worker_id for ch in "/\\\n\r\x00"):
                            self._json(400, {"status": "error", "error": "invalid client_id"})
                            return
                        challenge = owner.auth.create_pairing_challenge(worker_id)
                        self._json(200, {"status": "challenge", "client_id": worker_id, "challenge": challenge})
                        return

                    if path == "/pair/response":
                        worker_id = str(body.get("client_id") or "")
                        challenge = str(body.get("challenge") or "")
                        response = str(body.get("response") or "")
                        owner.auth.verify_pairing_challenge(worker_id, challenge, response, owner.pairing_secret)
                        if not owner.approve_pairing(worker_id):
                            self._json(403, {"status": "denied", "error": "host approval required"})
                            return
                        fingerprint = ""
                        if getattr(owner, "require_client_cert", False):
                            cert = getattr(self.connection, "getpeercert", lambda binary_form=False: None)(binary_form=True)
                            if not cert:
                                self._json(403, {"status": "denied", "error": "TLS client certificate required"})
                                return
                            fingerprint = hashlib.sha256(cert).hexdigest()
                        grant = owner.auth.pair(
                            WorkerIdentity(worker_id, fingerprint, "remote-http", ("engineering",)),
                            ("tasks.write", "tasks.read", "tasks.control"),
                        )
                        token = owner.auth.issue_token(grant)
                        self._json(200, {"status": "approved", "host_id": worker_id, "token": token,
                                         "certificate_fingerprint": fingerprint or None})
                        return

                    if path == "/tasks":
                        identity = self._authorized("tasks.write")
                        goal = str(body.get("goal") or "").strip()
                        if not goal:
                            self._json(400, {"status": "error", "error": "goal is required"})
                            return
                        permissions = TaskPermissions(
                            allow_file_reads=True,
                            allow_file_writes=bool(body.get("allow_file_writes", False)),
                            allow_commands=bool(body.get("allow_commands", False)),
                            allow_network=bool(body.get("allow_network", False)),
                            allow_git_write=bool(body.get("allow_git_write", False)),
                            allow_package_install=bool(body.get("allow_package_install", False)),
                            allow_deployment=bool(body.get("allow_deployment", False)),
                            allow_paid_models=bool(body.get("allow_paid_models", False)),
                        )
                        idempotency_key = str(body.get("idempotency_key") or "")
                        with owner.task_lock:
                            task_id = owner.task_idempotency.get(f"{identity.worker_id}:{idempotency_key}") if idempotency_key else None
                        if task_id:
                            result = asyncio.run(owner.engineering_service.run_task(task_id))
                        else:
                            task_id = owner.engineering_service.create_task(
                                goal,
                                idempotency_key=idempotency_key or None,
                                permissions=permissions,
                            )
                            result = asyncio.run(owner.engineering_service.run_task(task_id))
                            with owner.task_lock:
                                owner.task_owners[task_id] = identity.worker_id
                                if idempotency_key:
                                    owner.task_idempotency[f"{identity.worker_id}:{idempotency_key}"] = task_id
                        self._json(200, {"status": "submitted", "task_id": task_id, "result": result})
                        return

                    parts = path.strip("/").split("/")
                    if len(parts) == 3 and parts[0] == "tasks" and parts[2] in {"pause", "resume", "cancel"}:
                        identity = self._authorized("tasks.control")
                        task_id = parts[1]
                        with owner.task_lock:
                            owner_id = owner.task_owners.get(task_id)
                        if owner_id != identity.worker_id:
                            self._json(403, {"status": "denied", "error": "task ownership denied"})
                            return
                        action = parts[2]
                        if action == "pause":
                            payload = owner.engineering_service.pause_task(task_id)
                        elif action == "cancel":
                            payload = owner.engineering_service.cancel_task(task_id)
                        else:
                            payload = asyncio.run(owner.engineering_service.resume_task(task_id))
                        self._json(200, payload)
                        return
                    self._json(404, {"status": "error", "error": "route not found"})
                except (PermissionError, WorkerAuthError) as exc:
                    self._json(403, {"status": "denied", "error": str(exc)})
                except (ValueError, json.JSONDecodeError) as exc:
                    self._json(400, {"status": "error", "error": str(exc)})
                except Exception as exc:
                    self._json(500, {"status": "error", "error": type(exc).__name__})

            def do_GET(self):
                try:
                    path = urlsplit(self.path).path
                    parts = path.strip("/").split("/")
                    if len(parts) == 3 and parts[0] == "tasks" and parts[2] == "checkpoint":
                        identity = self._authorized("tasks.read")
                        with owner.task_lock:
                            owner_id = owner.task_owners.get(parts[1])
                        if owner_id != identity.worker_id:
                            self._json(403, {"status": "denied", "error": "task ownership denied"})
                            return
                        modifications = owner.engineering_service.get_task_modifications(parts[1])
                        self._json(200, {"checkpoint": {"task_id": parts[1], "modifications": modifications}})
                        return
                    if len(parts) == 2 and parts[0] == "tasks":
                        identity = self._authorized("tasks.read")
                        with owner.task_lock:
                            owner_id = owner.task_owners.get(parts[1])
                        if owner_id != identity.worker_id:
                            self._json(403, {"status": "denied", "error": "task ownership denied"})
                            return
                        task = owner.engineering_service.get_task(parts[1])
                        self._json(200, task.summary())
                        return
                    if len(parts) == 3 and parts[0] == "tasks" and parts[2] == "events":
                        identity = self._authorized("tasks.read")
                        with owner.task_lock:
                            owner_id = owner.task_owners.get(parts[1])
                        if owner_id != identity.worker_id:
                            self._json(403, {"status": "denied", "error": "task ownership denied"})
                            return
                        events = owner.engineering_service.get_task_events(parts[1])
                        self._json(200, {"events": events})
                        return
                    self._json(404, {"status": "error", "error": "route not found"})
                except (PermissionError, WorkerAuthError) as exc:
                    self._json(403, {"status": "denied", "error": str(exc)})
                except Exception as exc:
                    self._json(404 if isinstance(exc, KeyError) else 500,
                               {"status": "error", "error": type(exc).__name__})

        self.httpd = ThreadingHTTPServer((host, port), Handler)
        self._tls = False
        self.require_client_cert = bool(tls_ca)
        if tls_cert or tls_key:
            if not tls_cert or not tls_key:
                raise ValueError("tls_cert and tls_key are required together")
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certfile=str(tls_cert), keyfile=str(tls_key))
            if tls_ca:
                context.load_verify_locations(cafile=str(tls_ca))
                context.verify_mode = ssl.CERT_REQUIRED
            self.httpd.socket = context.wrap_socket(self.httpd.socket, server_side=True)
            self._tls = True
        self.thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address[:2]
        scheme = "https" if self._tls else "http"
        return f"{scheme}://{host}:{port}"

    def start(self) -> str:
        if self.thread and self.thread.is_alive():
            return self.base_url
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self.base_url

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        if self.thread:
            self.thread.join(timeout=5)
            self.thread = None
