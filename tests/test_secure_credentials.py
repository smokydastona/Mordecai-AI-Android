from pathlib import Path

from mordecai.config import Settings


ROOT = Path(__file__).resolve().parents[1]


def test_settings_repr_redacts_credentials():
    settings = Settings(
        openai_api_key="sk-very-secret",
        engineering_api_token="engineering-secret",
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
