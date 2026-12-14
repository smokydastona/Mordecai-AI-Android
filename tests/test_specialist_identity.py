import pytest

from mordecai.engineering.specialist_agents import build_specialist_identity


def test_specialist_identity_is_role_and_provider_specific():
    developer = build_specialist_identity("developer", "ollama", "qwen", ("read_file", "write_file", "run_command"))
    verifier = build_specialist_identity("verifier", "ollama", "qwen", ("read_file", "run_command"))

    assert developer.identity_id.startswith("specialist:developer:")
    assert verifier.identity_id.startswith("specialist:verifier:")
    assert developer.identity_id != verifier.identity_id


def test_verifier_cannot_receive_write_permission():
    with pytest.raises(ValueError, match="cannot receive write tools"):
        build_specialist_identity("verifier", "ollama", "qwen", ("read_file", "write_file"))


def test_engineering_service_accepts_distinct_specialist_profiles(tmp_path):
    from mordecai.engineering.agent_service import build_engineering_service
    from mordecai.engineering.routing import ProviderProfile
    from mordecai.engineering.sandbox import ExecutionPolicy

    policy = ExecutionPolicy(workspace=tmp_path)
    developer_profile = ProviderProfile(name="developer-local", kind="rule-based", local=True,
                                        offline_capable=True, model="developer-model")
    verifier_profile = ProviderProfile(name="verifier-local", kind="rule-based", local=True,
                                       offline_capable=True, model="verifier-model")
    service = build_engineering_service(
        tmp_path,
        tmp_path / "state",
        policy,
        specialist_profiles={"developer": developer_profile, "verifier": verifier_profile},
    )

    assert service.specialist_profiles["developer"].model == "developer-model"
    assert service.specialist_profiles["verifier"].model == "verifier-model"


def test_specialist_identity_preserves_distinct_model_context():
    developer = build_specialist_identity("developer", "ollama", "qwen2.5-coder")
    verifier = build_specialist_identity("verifier", "openai-compatible", "review-model")

    assert developer.model == "qwen2.5-coder"
    assert verifier.model == "review-model"
    assert developer.identity_id != verifier.identity_id


def test_unknown_specialist_role_is_rejected():
    with pytest.raises(ValueError, match="unknown specialist role"):
        build_specialist_identity("reviewer", "ollama", "qwen")
