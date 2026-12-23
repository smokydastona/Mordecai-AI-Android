from mordecai.config import Settings
from mordecai.watchdog import Watchdog


def test_settings_derive_phase1_layout_from_backend_workspace(tmp_path):
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()

    settings = Settings(workspace_dir=backend_dir)

    assert settings.install_root == tmp_path.resolve()
    assert settings.data_dir == (tmp_path / "data").resolve()
    assert settings.state_dir == (tmp_path / "data" / "state").resolve()
    assert settings.log_dir == (tmp_path / "data" / "logs").resolve()
    assert settings.cache_dir == (tmp_path / "data" / "cache").resolve()
    assert settings.models_dir == (tmp_path / "data" / "models").resolve()


def test_settings_preserve_custom_state_dir_when_provided(tmp_path):
    custom_state = tmp_path / "custom-state"

    settings = Settings(workspace_dir=tmp_path, state_dir=custom_state)

    assert settings.state_dir == custom_state.resolve()
    assert settings.data_dir == custom_state.resolve()


def test_pydantic_v1_settings_resolve_runtime_asset_defaults(tmp_path):
    settings = Settings(workspace_dir=tmp_path)

    assert settings.system_prompt_path == (tmp_path / "prompts" / "system_prompt.txt").resolve()
    assert settings.avatar_assets_dir is not None
    assert settings.avatar_assets_dir.exists()


def test_local_model_execution_limits_are_configurable():
    settings = Settings(local_model_timeout_seconds=600, local_model_max_output_tokens=1024)

    assert settings.local_model_timeout_seconds == 600
    assert settings.local_model_max_output_tokens == 1024


def test_watchdog_falls_back_without_psutil(monkeypatch, tmp_path):
    from mordecai import watchdog as watchdog_module

    monkeypatch.setattr(watchdog_module, "psutil", None)
    settings = Settings(workspace_dir=tmp_path)

    watchdog = Watchdog(settings)
    snapshot = watchdog.snapshot()

    assert snapshot.cpu_percent >= 0.0
    assert snapshot.memory_mb >= 0.0
    assert snapshot.reason in {"within limits", "resource threshold exceeded"}