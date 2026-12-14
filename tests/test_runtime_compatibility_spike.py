from scripts.runtime_compatibility_spike import dependency_names, run


def test_runtime_spike_declares_declared_dependencies():
    deps = dependency_names()
    assert any("fastapi" in dep for dep in deps)
    assert any("uvicorn" in dep for dep in deps)
    assert any("pydantic" in dep for dep in deps)
    assert any("httpx" in dep for dep in deps)


def test_runtime_spike_does_not_claim_selection():
    report = run()
    assert report["schema"] == "mordecai-runtime-spike/v1"
    assert report["decision"] == "NOT_SELECTED"
    assert report["options"]["embeddedCpython"]["status"] == "BLOCKED"
    assert report["options"]["applicationManagedLinuxUserland"]["status"] == "BLOCKED"
