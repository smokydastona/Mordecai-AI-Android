from pathlib import Path

from mordecai.apktool_service import ApktoolService


def test_decode_requires_authorization_and_confines_output(tmp_path: Path) -> None:
    apk = tmp_path / "device.apk"
    apk.write_bytes(b"apk")
    service = ApktoolService(tmp_path, executable=str(tmp_path / "missing-apktool"))

    denied = service.decode(apk, tmp_path / "decoded", authorized=False)
    assert denied["status"] == "approval_required"

    escaped = service.decode(apk, tmp_path.parent / "outside", authorized=True)
    assert escaped["status"] == "blocked"


def test_build_is_allowlisted_and_requires_authorization(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("!!brut.apk.ApikToolMetaInfo\n", encoding="utf-8")
    service = ApktoolService(tmp_path, executable=str(tmp_path / "missing-apktool"))

    assert service.build(project, authorized=False)["status"] == "approval_required"
    assert service.build(project, authorized=True)["status"] == "blocked"


def test_paginated_smali_search_is_bounded(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    smali = project / "smali"
    smali.mkdir()
    (smali / "Test.smali").write_text(".method public test\nLandroid/security/IdentityCredential;\n", encoding="utf-8")
    service = ApktoolService(tmp_path, executable=str(tmp_path / "missing-apktool"))

    page = service.search(project, "IdentityCredential", offset=0, count=10)
    assert page["pagination"]["count"] == 1
