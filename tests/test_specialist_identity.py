import pytest

from mordecai.engineering.specialist_agents import build_specialist_identity


def test_specialist_identity_is_role_and_provider_specific():
    developer = build_specialist_identity("developer", "ollama", "qwen", ("read_file", "write_file", "run_command"))
    verifier = build_specialist_identity("verifier", "ollama", "qwen", ("read_file", "run_command"))

    assert developer.identity_id.startswith("specialist:developer:")
    assert verifier.identity_id.startswith("specialist:verifier:")
    assert developer.identity_id != verifier.identity_id


def test_verifier_cannot_receive_write_permission():
    with pytest.raises(ValueError, match="cannot receive write_file"):
        build_specialist_identity("verifier", "ollama", "qwen", ("read_file", "write_file"))


def test_unknown_specialist_role_is_rejected():
    with pytest.raises(ValueError, match="unknown specialist role"):
        build_specialist_identity("reviewer", "ollama", "qwen")
