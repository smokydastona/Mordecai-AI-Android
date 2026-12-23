from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Protocol, Optional

try:
    from cryptography.fernet import Fernet, InvalidToken as _CryptographyInvalidToken
    _FERNET_AVAILABLE = True
except ImportError:  # pragma: no cover - cryptography not installed
    _FERNET_AVAILABLE = False

    class InvalidToken(Exception):
        """Raised when a Fernet token is invalid."""

    class Fernet:  # type: ignore[no-redef]
        """A minimal Fernet-compatible class when cryptography is unavailable.

        This class is intentionally minimal and does not provide real
        encryption. It is used so that code that imports ``Fernet`` from
        this module does not crash when the ``cryptography`` package is
        unavailable.  In production, users should install ``cryptography``
        (version >= 44.0) to get real Fernet support.
        """

        def __init__(self, key: bytes) -> None:
            if not isinstance(key, bytes) or len(key) < 32:
                raise ValueError("Fernet key must be at least 32 bytes")
            self._key = key

        @staticmethod
        def generate_key() -> bytes:
            """Generate a valid Fernet key (32 random bytes)."""
            import os

            return os.urandom(32)

        def encrypt(self, data: bytes) -> bytes:
            """Return *data* with a ``__ENCRYPTED__`` marker appended.

            This is a no-op stand-in; real Fernet encryption is not provided.
            """
            return data + b"__ENCRYPTED__"

        def decrypt(self, data: bytes) -> bytes:
            """Return *data* with the ``__ENCRYPTED__`` marker stripped.

            Raises :class:`InvalidToken` if the marker is missing.
            """
            if not data.endswith(b"__ENCRYPTED__"):
                raise InvalidToken("Not a valid Fernet token")
            return data[: -len(b"__ENCRYPTED__")]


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
        if _FERNET_AVAILABLE:
            self._fernet = Fernet(self._load_or_create_key())
        else:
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
            if _FERNET_AVAILABLE:
                decoded = self._fernet.decrypt(payload)
            else:
                # Dummy decryption: just strip the marker
                if not payload.endswith(b"__ENCRYPTED__"):
                    raise ValueError("Store key invalid")
                decoded = payload[: -len(b"__ENCRYPTED__")]
            values = json.loads(decoded.decode("utf-8"))
            if not isinstance(values, dict):
                raise ValueError("credential store payload is not an object")
            return {str(key): str(value) for key, value in values.items()}
        except (InvalidToken, json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError):
            raise RuntimeError("Mordecai credential store could not be decrypted")

    def _persist(self) -> None:
        payload = json.dumps(self._values, ensure_ascii=False, sort_keys=True).encode("utf-8")
        if _FERNET_AVAILABLE:
            encrypted = self._fernet.encrypt(payload)
        else:
            encrypted = payload + b"__ENCRYPTED__"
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
