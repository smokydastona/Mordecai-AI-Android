from __future__ import annotations

import asyncio
import hashlib
from collections import deque
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter
from typing import Any, Callable
from urllib.parse import quote_plus, urljoin, urlparse
from uuid import uuid4

import httpx

from mordecai.config import Settings
from mordecai.models import ProxyRequestRecord, RuntimeEvent
from mordecai.policy import PolicyEngine
from mordecai.store import StateStore


class DownloadProgress:
    """Progress callback for downloads.

    on_bytes_downloaded(bytes_downloaded, total_bytes) is called for each
    chunk. Return False to cancel the download.
    """

    def __init__(
        self,
        on_bytes_downloaded: Callable[[int, int | None], bool] | None = None,
    ) -> None:
        self.on_bytes_downloaded = on_bytes_downloaded
        self.bytes_downloaded = 0
        self.total_bytes: int | None = None
        self.cancelled = False


class SafeHttpClient:
    def __init__(
        self,
        settings: Settings,
        policy: PolicyEngine,
        store: StateStore,
        client_factory: callable | None = None,
    ) -> None:
        self.settings = settings
        self.policy = policy
        self.store = store
        self._request_times: deque[datetime] = deque()
        self._lock = asyncio.Lock()
        self._client_factory = client_factory or self._default_client_factory

    async def fetch_text(self, url: str) -> str:
        response = await self._request("GET", url)
        return response.text

    async def fetch_json(self, url: str) -> Any:
        return await self.request_json("GET", url)

    async def request_json(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        request_headers = {
            "User-Agent": "Mordecai/0.1",
            "Accept": "application/json",
        }
        if payload is not None:
            request_headers["Content-Type"] = "application/json"
        if headers:
            request_headers.update(headers)
        response = await self._request(method.upper(), url, headers=request_headers, json=payload)
        return response.json()

    async def post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
        return await self.request_json("POST", url, payload=payload, headers=headers)

    async def put_json(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> Any:
        return await self.request_json("PUT", url, payload=payload, headers=headers)

    async def download_file(
        self,
        url: str,
        destination: Path,
        *,
        sha256: str | None = None,
        max_bytes: int | None = None,
        executable: bool = False,
        progress: DownloadProgress | None = None,
    ) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_path = destination.with_name(f"{destination.name}.download")
        request_id = uuid4().hex[:12]
        started = perf_counter()
        if temp_path.exists():
            temp_path.unlink()

        headers = {"User-Agent": "Mordecai/0.1", "Accept": "application/octet-stream"}
        async with self._client_factory() as client:
            current_url = url
            redirect_count = 0
            for _ in range(6):
                await self._gate_request(current_url, "GET", request_id=request_id)
                async with client.stream("GET", current_url, headers=headers, follow_redirects=False) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise RuntimeError("Redirect response did not include a location header")
                        current_url = urljoin(str(response.request.url), location)
                        redirect_count += 1
                        continue
                    response.raise_for_status()

                    content_length = response.headers.get("content-length")
                    if max_bytes is not None and content_length:
                        if int(content_length) > max_bytes:
                            raise RuntimeError(f"Download exceeds size limit of {max_bytes} bytes")

                    total_bytes = 0
                    digest = hashlib.sha256() if sha256 else None
                    if progress is not None:
                        progress.total_bytes = int(content_length) if content_length else None
                    try:
                        with temp_path.open("wb") as handle:
                            async for chunk in response.aiter_bytes():
                                if progress is not None and progress.cancelled:
                                    raise asyncio.CancelledError("download cancelled by caller")
                                if not chunk:
                                    continue
                                handle.write(chunk)
                                total_bytes += len(chunk)
                                if progress is not None:
                                    progress.bytes_downloaded = total_bytes
                                    if progress.on_bytes_downloaded is not None:
                                        if not progress.on_bytes_downloaded(total_bytes, progress.total_bytes):
                                            progress.cancelled = True
                                            raise asyncio.CancelledError("download cancelled by progress callback")
                                if max_bytes is not None and total_bytes > max_bytes:
                                    raise RuntimeError(f"Download exceeds size limit of {max_bytes} bytes")
                                if digest is not None:
                                    digest.update(chunk)
                    except asyncio.CancelledError:
                        if temp_path.exists():
                            temp_path.unlink()
                        raise
                    except Exception:
                        if temp_path.exists():
                            temp_path.unlink()
                        raise

                    if digest is not None and digest.hexdigest().lower() != sha256.lower():
                        temp_path.unlink(missing_ok=True)
                        raise RuntimeError(f"SHA-256 mismatch while downloading {destination.name}")

                    temp_path.replace(destination)
                    if executable:
                        destination.chmod(0o755)
                    duration_ms = (perf_counter() - started) * 1000
                    self.store.append_proxy_record(
                        ProxyRequestRecord(
                            request_id=request_id,
                            method="GET",
                            url=current_url,
                            allowed=True,
                            reason="downloaded",
                            status_code=response.status_code,
                            latency_ms=duration_ms,
                            response_bytes=total_bytes,
                            redirect_count=redirect_count,
                            tags=[urlparse(current_url).hostname or ""],
                        )
                    )
                    self.store.append_event(RuntimeEvent(category="proxy", detail=f"GET {current_url} -> {response.status_code}"))
                    return destination

        raise RuntimeError(f"Too many redirects while downloading {url}")

    async def github_search_repositories(self, query: str, limit: int) -> list[dict[str, Any]]:
        url = f"https://api.github.com/search/repositories?q={quote_plus(query)}&per_page={limit}"
        payload = await self.fetch_json(url)
        items = payload.get("items", [])
        return [
            {
                "full_name": item["full_name"],
                "description": item.get("description"),
                "url": item["html_url"],
                "stars": item.get("stargazers_count", 0),
            }
            for item in items
        ]

    async def web_search(self, query: str) -> dict[str, Any]:
        url = f"https://api.duckduckgo.com/?q={quote_plus(query)}&format=json&no_html=1&skip_disambig=1"
        payload = await self.fetch_json(url)
        related = payload.get("RelatedTopics", [])
        simplified: list[dict[str, Any]] = []
        for entry in related[:5]:
            if isinstance(entry, dict) and entry.get("Text"):
                simplified.append({"text": entry.get("Text"), "url": entry.get("FirstURL")})
        return {
            "abstract": payload.get("AbstractText", ""),
            "heading": payload.get("Heading", query),
            "related": simplified,
        }

    def _default_client_factory(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.settings.proxy_timeout_seconds, follow_redirects=False)

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        request_headers = {"User-Agent": "Mordecai/0.1"}
        if headers:
            request_headers.update(headers)

        request_id = uuid4().hex[:12]
        started = perf_counter()

        async with self._client_factory() as client:
            current_url = url
            redirect_count = 0
            for _ in range(6):
                await self.gate_request(current_url, method, json, request_id=request_id)
                # Stream the body with a hard size cap so a hostile or
                # broken upstream cannot exhaust phone memory. The cap
                # applies to fetch_text/fetch_json/request_json paths;
                # download_file enforces its own max_bytes while writing.
                async with client.stream(
                    method,
                    current_url,
                    headers=request_headers,
                    json=json,
                    follow_redirects=False,
                ) as streamed:
                    if streamed.status_code in {301, 302, 303, 307, 308}:
                        location = streamed.headers.get("location")
                        if not location:
                            await streamed.aread()
                            streamed.raise_for_status()
                        current_url = urljoin(str(streamed.request.url), location)
                        redirect_count += 1
                        continue
                    body = bytearray()
                    async for chunk in streamed.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > self.settings.max_response_bytes:
                            raise RuntimeError(
                                f"Response from {current_url} exceeds "
                                f"max_response_bytes ({self.settings.max_response_bytes})"
                            )
                    # Re-materialize a Response so callers keep the
                    # familiar .text/.json()/.content surface.
                    response = httpx.Response(
                        status_code=streamed.status_code,
                        headers=streamed.headers,
                        content=bytes(body),
                        request=streamed.request,
                    )
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError:
                    # Record the failed upstream call as a proxy event (like
                    # the deny/rate-limit paths) before propagating, so
                    # observability does not depend on upstream success.
                    self.store.append_event(RuntimeEvent(category="proxy", detail=f"{method.upper()} {current_url} -> {response.status_code}"))
                    raise
                duration_ms = (perf_counter() - started) * 1000
                content_length = len(response.content or b"")
                self.store.append_proxy_record(
                    ProxyRequestRecord(
                        request_id=request_id,
                        method=method.upper(),
                        url=current_url,
                        allowed=True,
                        reason="allowed",
                        status_code=response.status_code,
                        latency_ms=duration_ms,
                        response_bytes=content_length,
                        redirect_count=redirect_count,
                        tags=[urlparse(current_url).hostname or ""],
                    )
                )
                self.store.append_event(RuntimeEvent(category="proxy", detail=f"{method.upper()} {current_url} -> {response.status_code}"))
                return response

        raise RuntimeError(f"Too many redirects while requesting {url}")

    async def _gate_request(self, url: str, method: str, *, request_id: str | None = None) -> None:
        await self.gate_request(url, method, request_id=request_id)

    async def gate_request(self, url: str, method: str, payload: object | None = None, *, request_id: str | None = None) -> None:
        decision = self.policy.validate_outbound_request(method, url, payload)
        if not decision.allowed:
            self.store.append_proxy_record(
                ProxyRequestRecord(
                    request_id=request_id,
                    method=method.upper(),
                    url=url,
                    allowed=False,
                    reason=decision.reason,
                    tags=[urlparse(url).hostname or ""],
                )
            )
            self.store.append_event(RuntimeEvent(category="proxy", detail=f"{method.upper()} {url} -> {decision.reason}"))
            raise PermissionError(decision.reason)
        async with self._lock:
            now = datetime.now(UTC)
            cutoff = now - timedelta(minutes=1)
            while self._request_times and self._request_times[0] < cutoff:
                self._request_times.popleft()
            if len(self._request_times) >= self.settings.max_requests_per_minute:
                self.store.append_proxy_record(
                    ProxyRequestRecord(
                        request_id=request_id,
                        method=method.upper(),
                        url=url,
                        allowed=False,
                        reason="Outbound request rate limit exceeded",
                        tags=[urlparse(url).hostname or ""],
                    )
                )
                self.store.append_event(RuntimeEvent(category="proxy", detail=f"{method.upper()} {url} -> rate-limit"))
                raise RuntimeError("Outbound request rate limit exceeded")
            self._request_times.append(now)
        self.store.append_proxy_record(
            ProxyRequestRecord(
                request_id=request_id,
                method=method.upper(),
                url=url,
                allowed=True,
                reason=decision.reason,
                tags=[urlparse(url).hostname or ""],
            )
        )