from pathlib import Path

from mordecai.config import Settings
from mordecai.credentials import FernetCredentialStore, redact_secret_text


ROOT = Path(__file__).resolve().parents[1]


def test_settings_repr_redacts_credentials():
    settings = Settings(
        openai_api_key="sk-very-secret",
        engineering_api_token="[redacted]",
        home_assistant_access_token="ha-secret",
        philips_hue_application_key="hue-secret",
    )
    rendered = repr(settings)
    assert "sk-very-secret" not in rendered
    assert "engineering-secret" not in rendered
    assert "ha-secret" not in rendered
    assert "hue-secret" not in rendered


def test_android_provider_credentials_are_not_shell_interpolated():
    source = (ROOT / "android-shell/src/main/java/ai/mordecai/shell/TermuxCommandClient.kt").read_text(encoding="utf-8")
    assert 'entries["MORDECAI_OPENAI_API_KEY"] = "$normalizedApiKey"' not in source
    assert "MORDECAI_OPENAI_API_KEY_B64" in source
    assert "android.util.Base64" in source
    assert "MORDECAI_OPENAI_API_KEY" in source


def test_android_credentials_use_keystore_ciphertext_store():
    source = (ROOT / "android-shell/src/main/java/ai/mordecai/shell/security/SecureCredentialStore.kt").read_text(encoding="utf-8")
    assert 'KeyStore.getInstance(ANDROID_KEYSTORE)' in source
    assert 'AES/GCM/NoPadding' in source
    assert "putSecret" in source


def test_android_settings_delete_plaintext_preference_keys():
    source = (ROOT / "android-shell/src/main/java/ai/mordecai/shell/SettingsActivity.kt").read_text(encoding="utf-8")
    assert '.remove(PREF_CLOUD_API_KEY)' in source
    assert '.remove(PREF_LOCAL_API_KEY)' in source
    assert "SecureCredentialStore" in source


def test_start_script_accepts_ephemeral_encoded_api_key():
    source = (ROOT / "scripts/start.sh").read_text(encoding="utf-8")
    assert "MORDECAI_OPENAI_API_KEY_B64" in source
    assert "MORDECAI_OPENAI_API_KEY" in source


def test_fernet_store_supports_unicode_quotes_newlines_and_shell_metacharacters(tmp_path):
    store = FernetCredentialStore(tmp_path)
    secret = 'unicodé "quoted"\n$(touch /tmp/not-run); `whoami` # $HOME'
    store.set_secret("openai-compatible", secret)

    reopened = FernetCredentialStore(tmp_path)
    assert reopened.get_secret("openai-compatible") == secret
    reopened.rotate_secret("openai-compatible", "rotated-secret")
    assert reopened.get_secret("openai-compatible") == "rotated-secret"
    reopened.delete_secret("openai-compatible")
    assert reopened.get_secret("openai-compatible") is None


def test_credential_store_files_are_ciphertext_not_plaintext(tmp_path):
    store = FernetCredentialStore(tmp_path)
    store.set_secret("engineering-api-token", "never-write-this-as-plaintext")

    for path in tmp_path.glob("*"):
        content = path.read_bytes()
        assert b"never-write-this-as-plaintext" not in content


def test_secret_redaction_handles_all_configured_secret_fields():
    rendered = redact_secret_text(
        "Authorization: [redacted] token=other",
        ["secret", "other"],
    )
    assert "[REDACTED]" in rendered
    assert "secret" not in rendered
    assert "other" not in rendered
