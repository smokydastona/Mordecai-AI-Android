from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Protocol, Optional

try:
    from cryptography.fernet import Fernet, InvalidToken as _CryptographyInvalidToken
    _FERNET_AVAILABLE = True
except (ImportError, OSError):  # pragma: no cover - cryptography not installed/broken
    _FERNET_AVAILABLE = False

    class InvalidToken(Exception):
        """Raised when a Fernet token is invalid."""

    class Fernet:  # type: ignore[no-redef]
        """A minimal authenticated-encryption fallback when ``cryptography``
        is unavailable or its native extension fails to load.

        The fallback uses SHA-256 in counter mode as an unkeyed keystream
        XORed with the plaintext plus an HMAC-SHA256 authentication tag.
        It is not byte-compatible with real Fernet tokens, but it does
        ensure that secrets are never written to disk as plaintext and
        that tampering is detected.
        """

        _MAGIC = b"MC1:"

        def __init__(self, key: bytes) -> None:
            if not isinstance(key, bytes) or len(key) < 32:
                raise ValueError("Fernet key must be at least 32 bytes")
            self._key = key

        @staticmethod
        def generate_key() -> bytes:
            """Generate a valid Fernet-shaped key (32 random bytes)."""
            import base64
            import os

            return base64.urlsafe_b64encode(os.urandom(32))

        def _keystream(self, nonce: bytes, length: int) -> bytes:
            import hashlib

            out = bytearray()
            counter = 0
            while len(out) < length:
                block = hashlib.sha256(self._key + nonce + counter.to_bytes(8, "big")).digest()
                out.extend(block)
                counter += 1
            return bytes(out[:length])

        def _tag(self, nonce: bytes, ciphertext: bytes) -> bytes:
            import hashlib
            import hmac

            return hmac.new(self._key, nonce + ciphertext, hashlib.sha256).digest()

        def encrypt(self, data: bytes) -> bytes:
            import base64
            import os

            nonce = os.urandom(16)
            stream = self._keystream(nonce, len(data))
            ciphertext = bytes(a ^ b for a, b in zip(data, stream))
            tag = self._tag(nonce, ciphertext)
            return self._MAGIC + base64.urlsafe_b64encode(nonce + tag + ciphertext)

        def decrypt(self, data: bytes) -> bytes:
            import base64
            import hashlib
            import hmac

            if not data.startswith(self._MAGIC):
                raise InvalidToken("Not a valid Fernet token")
            try:
                raw = base64.urlsafe_b64decode(data[len(self._MAGIC):])
            except Exception:
                raise InvalidToken("Not a valid Fernet token")
            if len(raw) < 48:
                raise InvalidToken("Not a valid Fernet token")
            nonce, tag, ciphertext = raw[:16], raw[16:48], raw[48:]
            expected = hmac.new(self._key, nonce + ciphertext, hashlib.sha256).digest()
            if not hmac.compare_digest(tag, expected):
                raise InvalidToken("Invalid auth tag")
            stream = self._keystream(nonce, len(ciphertext))
            return bytes(a ^ b for a, b in zip(ciphertext, stream))


class CredentialStore(Protocol):
    def get_secret(self, key: str) -> str | None: ...

    def set_secret(self, key: str, value: str) -> None: ...

    def delete_secret(self, key: str) -> None: ...

    def rotate_secret(self, key: str, value: str) -> None: ...

    def contains(self, key: str) -> bool: ...


class FernetCredentialStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.key_path = self.data_dir / "credentials.key"
        self.store_path = self.data_dir / "credentials.enc"
        self._fernet = Fernet(self._load_or_create_key())
        self._values: dict[str, str] = self._load_values()

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            key = self.key_path.read_bytes().strip()
            if key:
                try:
                    Fernet(key)
                    return key
                except Exception:
                    raise RuntimeError("Mordecai credential key is invalid")

        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        try:
            os.chmod(self.key_path, 0o600)
        except (AttributeError, OSError):
            pass
        return key

    def _load_values(self) -> dict[str, str]:
        if not self.store_path.exists():
            return {}
        try:
            payload = self.store_path.read_bytes()
            decoded = self._fernet.decrypt(payload)
            values = json.loads(decoded.decode("utf-8"))
            if not isinstance(values, dict):
                raise ValueError("credential store payload is not an object")
            return {str(key): str(value) for key, value in values.items()}
        except (InvalidToken, json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError):
            raise RuntimeError("Mordecai credential store could not be decrypted")

    def _persist(self) -> None:
        payload = json.dumps(self._values, ensure_ascii=False, sort_keys=True).encode("utf-8")
        encrypted = self._fernet.encrypt(payload)
        temporary = self.store_path.with_suffix(".enc.tmp")
        temporary.write_bytes(encrypted)
        try:
            os.chmod(temporary, 0o600)
        except (AttributeError, OSError):
            pass
        temporary.replace(self.store_path)

    def get_secret(self, key: str) -> str | None:
        return self._values.get(key)

    def set_secret(self, key: str, value: str) -> None:
        normalized_key = key.strip()
        if not normalized_key:
            raise ValueError("Credential key cannot be blank")
        if not value:
            self.delete_secret(normalized_key)
            return
        self._values[normalized_key] = value
        self._persist()

    def delete_secret(self, key: str) -> None:
        if self._values.pop(key, None) is not None:
            self._persist()

    def rotate_secret(self, key: str, value: str) -> None:
        self.set_secret(key, value)

    def contains(self, key: str) -> bool:
        return key in self._values


def redact_secret_text(text: str, secrets: list[str | None]) -> str:
    redacted = text
    for secret in secrets:
        if secret:
            redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


SECRET_SETTING_KEYS = (
    "openai_api_key",
    "engineering_api_token",
    "device_pairing_secret",
    "home_assistant_access_token",
    "philips_hue_application_key",
)


def migrate_settings_secrets(settings: object, store: CredentialStore) -> dict[str, bool]:
    migrated: dict[str, bool] = {}
    for field_name in SECRET_SETTING_KEYS:
        value = getattr(settings, field_name, None)
        if value:
            store.rotate_secret(field_name, str(value))
            migrated[field_name] = True
        elif store.contains(field_name):
            setattr(settings, field_name, store.get_secret(field_name))
            migrated[field_name] = True
        else:
            migrated[field_name] = False

    provider_keys = getattr(settings, "provider_keys", {})
    if provider_keys:
        import json

        store.rotate_secret("provider_keys", json.dumps(provider_keys, ensure_ascii=False))
    stored_provider_keys = store.get_secret("provider_keys")
    if stored_provider_keys:
        import json

        try:
            decoded = json.loads(stored_provider_keys)
            if isinstance(decoded, dict):
                setattr(settings, "provider_keys", decoded)
        except json.JSONDecodeError:
            pass

    custom_headers = getattr(settings, "provider_custom_headers", {})
    if custom_headers:
        import json

        store.rotate_secret("provider_custom_headers", json.dumps(custom_headers, ensure_ascii=False))
    stored_custom_headers = store.get_secret("provider_custom_headers")
    if stored_custom_headers:
        import json

        try:
            decoded = json.loads(stored_custom_headers)
            if isinstance(decoded, dict):
                setattr(settings, "provider_custom_headers", decoded)
        except json.JSONDecodeError:
            pass

    return migrated


def strip_legacy_secret_lines(path: Path, environment_keys: set[str]) -> None:
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    retained = [line for line in lines if not any(
        line.startswith(f"{key}=") or line.startswith(f"export {key}=")
        for key in environment_keys
    )]
    path.write_text("\n".join(retained) + ("\n" if retained else ""), encoding="utf-8")
