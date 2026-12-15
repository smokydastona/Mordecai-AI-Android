from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from typing import Iterable


MAX_RAW_BYTES = 256 * 1024
MAX_PARTS = 512
MAX_DEPTH = 32
MAX_TEXT_CODEPOINTS = 16 * 1024
MAX_AI_CODEPOINTS = 8 * 1024


@dataclass(frozen=True)
class NormalizedEmail:
    digest: str
    message_id: str | None
    thread_id: str
    text: str
    clean: str
    for_ai: str
    warnings: tuple[str, ...]
    clean_fallback: bool
    for_ai_truncated: bool
    from_email: str | None
    subject: str
    date_utc: str | None


def _valid_message_id(value: str) -> str | None:
    value = value.strip()
    if len(value) > 512:
        return None
    if not re.fullmatch(r"<[^<>\s]+>", value):
        return None
    return value


def _remove_quotes(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    kept: list[str] = []
    quote_started = False
    signature_started = False
    for line in lines:
        if re.match(r"^\s*(?:>|On\s.+wrote:|-{2,}\s*[^-])", line, re.I):
            quote_started = True
            continue
        if re.match(r"^--\s*$", line):
            signature_started = True
            continue
        if quote_started and line.strip():
            quote_started = False
        if not signature_started:
            kept.append(line)
    return "\n".join(kept).strip()


def _extract_text(message, warnings: list[str]) -> str:
    parts: list[str] = []

    def walk(part, depth: int) -> None:
        if len(parts) > MAX_PARTS:
            warnings.append("mime_part_limit")
            return
        if depth > MAX_DEPTH:
            warnings.append("mime_depth_limit")
            return
        if part.is_multipart():
            for child in part.iter_parts():
                walk(child, depth + 1)
            return
        if part.get_content_type() not in {"text/plain", "text/html"}:
            return
        try:
            payload = part.get_content()
        except (LookupError, UnicodeDecodeError):
            payload = part.get_payload(decode=True)
            if isinstance(payload, bytes):
                payload = payload.decode(part.get_content_charset() or "utf-8", "replace")
        if isinstance(payload, str):
            if part.get_content_type() == "text/html":
                payload = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", payload, flags=re.I | re.S)
                payload = re.sub(r"<[^>]+>", " ", payload)
                payload = re.sub(r"&(?:lt|gt|amp|quot|apos);", " ", payload)
            parts.append(payload)

    walk(message, 0)
    text = "\n".join(parts)
    if len(text) > MAX_TEXT_CODEPOINTS:
        warnings.append("text_truncated")
        text = text[:MAX_TEXT_CODEPOINTS]
    return text


def normalize_email(raw: bytes) -> NormalizedEmail:
    if not isinstance(raw, bytes):
        raise TypeError("email input must be bytes")
    if len(raw) > MAX_RAW_BYTES:
        raise ValueError("email exceeds 256 KiB raw limit")

    digest = hashlib.sha256(raw).hexdigest()
    warnings: list[str] = []
    message = BytesParser(policy=policy.default).parsebytes(raw)
    text = _extract_text(message, warnings)
    clean = _remove_quotes(text)
    clean_fallback = not bool(clean)
    if clean_fallback:
        clean = text

    ai_text = clean
    for_ai_truncated = len(ai_text) > MAX_AI_CODEPOINTS
    if for_ai_truncated:
        ai_text = ai_text[:MAX_AI_CODEPOINTS]
        warnings.append("for_ai_truncated")

    message_id = _valid_message_id(str(message.get("Message-ID") or ""))
    references = str(message.get("References") or "").split()
    references = [item for item in references if _valid_message_id(item)]
    in_reply_to = _valid_message_id(str(message.get("In-Reply-To") or ""))
    if references:
        thread_id = references[0]
        thread_source = "references"
    elif in_reply_to:
        thread_id = in_reply_to
        thread_source = "in_reply_to"
    elif message_id:
        thread_id = message_id
        thread_source = "message_id"
    else:
        thread_id = "<" + hashlib.sha256(digest.encode("ascii")).hexdigest() + "@mordecai.invalid>"
        thread_source = "digest"
    if thread_source == "digest":
        warnings.append("synthetic_thread_id")

    from_header = str(message.get("From") or "")
    match = re.search(r"([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", from_header)
    from_email = match.group(1).lower() if match else None

    date_utc = None
    try:
        parsed = parsedate_to_datetime(str(message.get("Date") or ""))
        if parsed is not None:
            date_utc = parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, OverflowError):
        warnings.append("invalid_date")

    return NormalizedEmail(
        digest=digest,
        message_id=message_id,
        thread_id=thread_id,
        text=text,
        clean=clean,
        for_ai=ai_text,
        warnings=tuple(sorted(set(warnings))),
        clean_fallback=clean_fallback,
        for_ai_truncated=for_ai_truncated,
        from_email=from_email,
        subject=str(message.get("Subject") or "")[:512],
        date_utc=date_utc,
    )
