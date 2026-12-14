from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse


def authorize_browser_target(
    url: str,
    target_type: str,
    allowed_origins: list[str],
    allowed_file_paths: list[str],
) -> str:
    """Return allowed/blocked for a browser/CDP target before opening a session."""
    if target_type != "page":
        return "blocked"
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"}:
        if not parsed.hostname:
            return "blocked"
        origin = f"{parsed.scheme}://{parsed.hostname.lower()}"
        if parsed.port:
            origin = f"{origin}:{parsed.port}"
        if allowed_origins:
            normalized = {value.rstrip("/").lower() for value in allowed_origins}
            return "allowed" if origin.lower() in normalized else "blocked"
        return "blocked"
    if parsed.scheme == "file":
        target = Path(parsed.path).resolve()
        for allowed in allowed_file_paths:
            candidate = Path(allowed).resolve()
            if target == candidate:
                return "allowed"
        return "blocked"
    return "blocked"
