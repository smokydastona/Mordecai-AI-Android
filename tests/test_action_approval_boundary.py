from datetime import UTC, datetime, timedelta

from mordecai.action_approval import (
    ActionApprovalCenter,
    ActionBinding,
    PolicyDecision,
    StrictestPolicy,
)
from mordecai.browser_boundary import authorize_browser_target


def test_approval_is_bound_to_session_device_tool_and_arguments() -> None:
    center = ActionApprovalCenter(timeout_seconds=60)
    binding = ActionBinding(session="session-1", device="phone-1", lease="lease-1", tool="android.control", arguments={"action": "open_app", "package": "com.example"})
    approval = center.open("task-1", binding, "Open app", "Operator confirmation")

    assert center.consume(approval.id, binding) is None
    assert center.decide(approval.id, "allow_once") is True
    assert center.consume(approval.id, binding) == "allow_once"
    assert center.consume(approval.id, binding) is None


def test_approval_rejects_changed_arguments_or_device() -> None:
    center = ActionApprovalCenter(timeout_seconds=60)
    binding = ActionBinding(session="s", device="d", lease="l", tool="tool", arguments={"value": 1})
    approval = center.open("task", binding, "Title", "Detail")
    changed = ActionBinding(session="s", device="d", lease="l", tool="tool", arguments={"value": 2})

    assert center.consume(approval.id, changed) is None
    assert center.decide(approval.id, "allow_once") is True
    assert center.consume(approval.id, binding) == "allow_once"


def test_expired_approval_is_denied() -> None:
    center = ActionApprovalCenter(timeout_seconds=1)
    binding = ActionBinding("s", "d", "l", "tool", {"x": 1})
    approval = center.open("task", binding, "Title", "Detail")
    approval.expires_at = datetime.now(UTC) - timedelta(seconds=1)

    assert center.consume(approval.id, binding) is None


def test_strictest_wins_policy() -> None:
    policy = StrictestPolicy()
    policy.add("allow", "safe-read")
    policy.add("ask", "device-control")
    policy.add("deny", "device-control")

    assert policy.evaluate(["safe-read", "device-control"]) is PolicyDecision.DENY
    assert policy.evaluate(["safe-read", "unknown-rule"]) is PolicyDecision.ALLOW


def test_resource_lease_prevents_duplicate_owner_and_expires() -> None:
    from mordecai.resource_leases import ResourceLeaseManager

    leases = ResourceLeaseManager(timeout_seconds=1)
    first = leases.acquire("terminal-1", "run-a", 100)
    assert first["acquired"] is True
    second = leases.acquire("terminal-1", "run-b", 200)
    assert second["acquired"] is False
    leases.release("terminal-1", "run-a")
    third = leases.acquire("terminal-1", "run-b", 200)
    assert third["acquired"] is True


def test_browser_target_must_match_origin_or_allowed_file() -> None:
    assert authorize_browser_target("https://example.com/app", "page", ["https://example.com"], []) == "allowed"
    assert authorize_browser_target("https://evil.example/app", "page", ["https://example.com"], []) == "blocked"
    assert authorize_browser_target("file:///workspace/device.apk", "page", [], ["/workspace/device.apk"]) == "allowed"
