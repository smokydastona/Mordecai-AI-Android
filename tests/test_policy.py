from mordecai.config import Settings
from mordecai.models import ImprovementFileChange
from mordecai.policy import PolicyEngine


def test_policy_blocks_wifi_toggle_command(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    policy = PolicyEngine(settings)

    decision = policy.validate_command("adb shell svc wifi enable")

    assert not decision.allowed


def test_policy_allows_normal_file_change(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    policy = PolicyEngine(settings)

    decision = policy.validate_file_changes([
        ImprovementFileChange(path="src/mordecai/example_module.py", content="value = 1\n")
    ])

    assert decision.allowed


def test_policy_report_marks_mode_a_capabilities(tmp_path):
    settings = Settings(workspace_dir=tmp_path / "backend")
    policy = PolicyEngine(settings)

    report = policy.report()

    assert report.mode == "mode-a"
    assert "localhost-fastapi" in report.allowed_features
    assert "permanent-avatar" in report.allowed_features
    assert "android-automation" in report.blocked_features
    assert "daemon-mode" in report.blocked_features


def test_policy_blocks_avatar_asset_changes(tmp_path):
    settings = Settings(workspace_dir=tmp_path / "backend")
    policy = PolicyEngine(settings)

    decision = policy.validate_file_changes([
        ImprovementFileChange(path="assets/avatar/happy.svg", content="<svg />")
    ])

    assert not decision.allowed


def test_policy_blocks_core_runtime_changes(tmp_path):
    settings = Settings(workspace_dir=tmp_path / "backend")
    policy = PolicyEngine(settings)

    decision = policy.validate_file_changes([
        ImprovementFileChange(path="mordecai_core/tool_registry.py", content="SAFE = False\n")
    ])

    assert not decision.allowed


def test_policy_blocks_provider_surface_changes(tmp_path):
    settings = Settings(workspace_dir=tmp_path / "backend")
    policy = PolicyEngine(settings)

    decision = policy.validate_file_changes([
        ImprovementFileChange(path="providers/cloud_llm.py", content="value = 1\n")
    ])

    assert not decision.allowed


def test_policy_blocks_checkout_endpoints_even_when_domain_is_allowlisted(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    policy = PolicyEngine(settings)

    decision = policy.validate_outbound_request("POST", "https://api.openai.com/v1/checkout/session", payload={"amount": 10})

    assert not decision.allowed
    assert "commerce" in decision.reason.lower() or "checkout" in decision.reason.lower()


def test_policy_blocks_personal_data_payloads(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    policy = PolicyEngine(settings)

    decision = policy.validate_outbound_request(
        "POST",
        "https://api.openai.com/v1/chat/completions",
        payload={"email": "user@example.com", "message": "hello"},
    )

    assert not decision.allowed
    assert "personal data" in decision.reason.lower()


def test_policy_allows_signed_huggingface_download_query_values(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    policy = PolicyEngine(settings)

    decision = policy.validate_outbound_request(
        "GET",
        "https://cas-bridge.xethub.hf.co/reconstruction/model.bin?X-Xet-Signed-Range=bytes%3D0-2810182656&Expires=1760000000&Signature=abc123&download=true",
    )

    assert decision.allowed


def test_policy_blocks_direct_android_input_actions(tmp_path):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai", enable_android_control=True)
    policy = PolicyEngine(settings)

    decision = policy.validate_android_action("tap", ["100", "200"])

    assert not decision.allowed
    assert "blocked" in decision.reason.lower()


def test_home_automation_allowed_hosts_extend_proxy_allowlist(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        enable_home_automation=True,
        home_assistant_allowed_hosts=["ha.internal"],
        philips_hue_allowed_hosts=["192.168.1.20"],
    )
    policy = PolicyEngine(settings)

    ha_decision = policy.validate_outbound_request("GET", "https://ha.internal/api/states")
    hue_decision = policy.validate_outbound_request("GET", "https://192.168.1.20/clip/v2/resource/light")

    assert ha_decision.allowed
    assert hue_decision.allowed


def test_policy_blocks_loopback_ip_even_when_allowlisted(tmp_path):
    """SSRF: defense-in-depth beyond the host allowlist."""
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["127.0.0.1"],
    )
    policy = PolicyEngine(settings)

    decision = policy.validate_url("http://127.0.0.1:8000/api/chat")

    assert not decision.allowed
    assert "SSRF" in decision.reason or "Loopback" in decision.reason


def test_policy_blocks_link_local_metadata_ip_even_when_allowlisted(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["169.254.169.254"],
    )
    policy = PolicyEngine(settings)

    decision = policy.validate_url("http://169.254.169.254/latest/meta-data/")

    assert not decision.allowed


def _mapped_dns_candidate(address: str):
    import socket

    def fake_getaddrinfo(host, port=None, *args, **kwargs):
        return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (address, 0, 0, 0))]

    return fake_getaddrinfo


def test_policy_allows_public_ipv4_mapped_dns_candidate(tmp_path, monkeypatch):
    """Regression (ubuntu CI flake on Python 3.12): getaddrinfo may surface
    an IPv4-mapped IPv6 candidate (::ffff:<public-v4>); <=3.12 ipaddress
    flags the whole mapped range as private. The embedded IPv4 must be
    judged instead, so allowlisted public hosts are not blocked."""
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["api.github.com"],
    )
    policy = PolicyEngine(settings)
    monkeypatch.setattr(
        "mordecai.policy.socket.getaddrinfo",
        _mapped_dns_candidate("::ffff:140.82.121.6"),
    )

    decision = policy.validate_url("https://api.github.com/repos/smokydastona/Mordecai-AI-Android")

    assert decision.allowed


def test_policy_blocks_private_ipv4_mapped_dns_candidate(tmp_path, monkeypatch):
    """The unwrap must not weaken SSRF: a mapped RFC1918 candidate (a
    rebinding-style answer for an allowlisted name) is still blocked."""
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["api.github.com"],
    )
    policy = PolicyEngine(settings)
    monkeypatch.setattr(
        "mordecai.policy.socket.getaddrinfo",
        _mapped_dns_candidate("::ffff:192.168.1.10"),
    )

    decision = policy.validate_url("https://api.github.com/repos/smokydastona/Mordecai-AI-Android")

    assert not decision.allowed
    assert "SSRF" in decision.reason


def test_policy_blocks_localhost_name_even_when_allowlisted(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["localhost"],
    )
    policy = PolicyEngine(settings)

    decision = policy.validate_url("http://localhost:8000/")

    assert not decision.allowed


def test_policy_allows_public_ip_literal_when_allowlisted(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        allowed_domains=["93.184.216.34"],
    )
    policy = PolicyEngine(settings)

    decision = policy.validate_url("https://93.184.216.34/")

    assert decision.allowed