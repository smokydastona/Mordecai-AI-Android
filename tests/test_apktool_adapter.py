from pathlib import Path

import pytest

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


def test_search_preserves_universal_newline_matching(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "Test.smali").write_bytes(b"one\r\ntwo\rthree")
    result = ApktoolService(tmp_path).search(project, "one\ntwo\nthree")
    assert result["pagination"]["count"] == 1


def test_search_blocks_resolved_files_outside_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    link = project / "linked.smali"
    link.write_text("outside-only-marker", encoding="utf-8")
    outside = tmp_path / "outside.smali"
    outside.write_text("outside-only-marker", encoding="utf-8")
    original_resolve = Path.resolve

    def resolve(path: Path, *args: object, **kwargs: object) -> Path:
        if path == link:
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    result = ApktoolService(tmp_path).search(project, "outside-only-marker")
    assert result["status"] == "blocked"
    assert result["items"] == []


def test_inspection_blocks_resolved_metadata_outside_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    metadata = project / "apktool.yml"
    metadata.write_text("outside-only-marker", encoding="utf-8")
    outside = tmp_path / "outside.yml"
    outside.write_text("outside-only-marker", encoding="utf-8")
    original_resolve = Path.resolve

    def resolve(path: Path, *args: object, **kwargs: object) -> Path:
        if path == metadata:
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    result = ApktoolService(tmp_path).inspect(project)
    assert result["apktool_metadata_status"] == "blocked"
    assert result["apktool_metadata"] == ""
    assert "workspace:apktool.yml" not in result["evidence"]


def test_search_reports_unreadable_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    file = project / "Test.smali"
    file.write_text("test", encoding="utf-8")
    original_open = Path.open

    def open_file(path: Path, *args: object, **kwargs: object):
        if path == file:
            raise PermissionError("test denial")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)
    result = ApktoolService(tmp_path).search(project, "test")
    assert result["status"] == "failed"
    assert "test denial" in result["detail"]
    assert result["items"] == []


def test_inspection_bounds_metadata_and_reports_read_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    metadata = project / "apktool.yml"
    metadata.write_text("a" * 25_000, encoding="utf-8")
    service = ApktoolService(tmp_path)
    result = service.inspect(project)
    assert result["apktool_metadata_status"] == "measured"
    assert len(result["apktool_metadata"]) == 20_000
    original_open = Path.open

    def open_file(path: Path, *args: object, **kwargs: object):
        if path == metadata:
            raise PermissionError("test denial")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)
    result = service.inspect(project)
    assert result["apktool_metadata_status"] == "failed"
    assert "test denial" in result["apktool_metadata_detail"]
    assert result["apktool_metadata"] == ""


def test_read_only_apk_inspection_reports_structure(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    smali = project / "smali" / "com" / "example"
    native = project / "lib" / "arm64-v8a"
    smali.mkdir(parents=True)
    native.mkdir(parents=True)
    (project / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
        '<uses-permission android:name="android.permission.INTERNET"/><application /></manifest>',
        encoding="utf-8",
    )
    (project / "apktool.yml").write_text("versionInfo:\n  apkFileName: example.apk\n", encoding="utf-8")
    (smali / "Example.smali").write_text(".class public Lcom/example/Example;", encoding="utf-8")
    (native / "libexample.so").write_bytes(b"ELF")

    service = ApktoolService(tmp_path)
    report = service.inspect(project)

    assert report["status"] == "measured"
    assert report["manifest_present"] is True
    assert report["counts"]["smali_files"] == 1
    assert report["counts"]["native_files"] == 1
    assert any(finding["category"] == "manifest" for finding in report["findings"])


def test_inspection_summarizes_declared_manifest_values_without_inference(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.example">'
        '<uses-permission android:name="android.permission.INTERNET"/>'
        '<uses-permission-sdk-23 android:name="android.permission.CAMERA"/>'
        '<application android:debuggable="false">'
        '<activity android:name=".Main"><intent-filter>'
        '<action android:name="android.intent.action.MAIN"/>'
        '<category android:name="android.intent.category.LAUNCHER"/>'
        '</intent-filter></activity>'
        '<activity-alias android:name=".Alias"><intent-filter>'
        '<action android:name="android.intent.action.MAIN"/>'
        '</intent-filter><intent-filter><category android:name="android.intent.category.LAUNCHER"/>'
        '</intent-filter></activity-alias>'
        '<provider android:name=".Data" android:exported="true"/>'
        '</application></manifest>', encoding="utf-8"
    )
    summary = ApktoolService(tmp_path).inspect(project)["manifest_summary"]

    assert summary["status"] == "measured"
    assert summary["package"] == "org.example"
    assert summary["permissions"] == ["android.permission.INTERNET", "android.permission.CAMERA"]
    assert summary["application"]["debuggable"] == "false"
    assert summary["application"]["allowBackup"] is None
    assert summary["components"][0] == {
        "type": "activity", "name": ".Main", "exported": None,
        "enabled": None, "launcher_filter": True,
    }
    assert summary["components"][1]["launcher_filter"] is False
    assert summary["components"][2]["exported"] == "true"


@pytest.mark.parametrize(
    ("content", "status"),
    [
        ("<manifest>", "failed"),
        ('<!DOCTYPE manifest [<!ENTITY x "x">]><manifest>&x;</manifest>', "blocked"),
        ("x" * (256 * 1024 + 1), "blocked"),
    ],
    ids=["malformed", "doctype", "oversized"],
)
def test_inspection_reports_unsafe_or_invalid_manifest(tmp_path: Path, content: str, status: str) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "AndroidManifest.xml").write_text(content, encoding="utf-8")
    summary = ApktoolService(tmp_path).inspect(project)["manifest_summary"]
    assert summary["status"] == status
    assert summary["detail"]


def test_inspection_limits_manifest_component_results(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
        + ''.join(f'<uses-permission android:name="permission.{i}"/>' for i in range(201))
        + '<application>'
        + ''.join(f'<service android:name=".Service{i}"/>' for i in range(201))
        + '</application></manifest>', encoding="utf-8"
    )
    summary = ApktoolService(tmp_path).inspect(project)["manifest_summary"]
    assert summary["component_count"] == 201
    assert len(summary["components"]) == 200
    assert summary["components_truncated"] is True
    assert summary["permission_count"] == 201
    assert len(summary["permissions"]) == 200
    assert summary["permissions_truncated"] is True


def test_inspection_rejects_resolved_manifest_outside_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    manifest = project / "AndroidManifest.xml"
    manifest.write_text("<manifest/>", encoding="utf-8")
    outside = tmp_path / "outside.xml"
    outside.write_text("<manifest><uses-permission/></manifest>", encoding="utf-8")
    original_resolve = Path.resolve

    def resolve(path: Path, *args: object, **kwargs: object) -> Path:
        if path == manifest:
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    report = ApktoolService(tmp_path).inspect(project)
    assert report["manifest_summary"]["status"] == "blocked"
    assert not any(finding["category"] == "manifest" for finding in report["findings"])


def test_inspection_reports_missing_manifest(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    summary = ApktoolService(tmp_path).inspect(project)["manifest_summary"]
    assert summary["status"] == "not_found"


def test_smali_method_context_selects_exact_overload_and_preserves_line_evidence(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    smali = project / "smali" / "Example.smali"
    smali.parent.mkdir(parents=True)
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    smali.write_text(
        '.class public LExample;\n'
        '.method public example()V\n    return-void\n.end method\n'
        '.method\tpublic example(I)V # selected overload\n'
        '    const-string v0, "observed"\n'
        '    invoke-static {v0}, LExample;->send(Ljava/lang/String;)V\n'
        '    return-void\n.end method\n',
        encoding="utf-8",
    )
    report = ApktoolService(tmp_path).method_context(project, "smali/Example.smali", "example(I)V")

    assert report["status"] == "measured"
    assert report["start_line"] == 5
    assert report["end_line"] == 9
    assert "observed" in report["source"]
    assert "example()V" not in report["source"]
    assert report["references"][0]["line"] == 7
    assert smali.read_text(encoding="utf-8").startswith(".class")


def test_smali_method_context_rejects_escape_missing_and_incomplete_methods(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    (project / "Test.smali").write_text(".method public broken()V\nreturn-void\n", encoding="utf-8")
    outside = tmp_path / "outside.smali"
    outside.write_text(".method public x()V\n.end method\n", encoding="utf-8")
    service = ApktoolService(tmp_path)

    assert service.method_context(project, "../outside.smali", "x()V")["status"] == "blocked"
    assert service.method_context(project, "bad\x00.smali", "x()V")["status"] == "blocked"
    assert service.method_context(project, "Test.smali", "missing()V")["status"] == "not_found"
    assert service.method_context(project, "Test.smali", "broken()V")["status"] == "failed"


def test_smali_method_context_blocks_symlink_escape(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    outside = tmp_path / "outside.smali"
    outside.write_text(".method public x()V\n.end method\n", encoding="utf-8")
    try:
        (project / "linked.smali").symlink_to(outside)
    except OSError:
        pytest.skip("File symlinks unavailable on this host")
    assert ApktoolService(tmp_path).method_context(project, "linked.smali", "x()V")["status"] == "blocked"


def test_smali_method_context_rejects_oversized_input(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    (project / "large.smali").write_text("x" * (256 * 1024 + 1), encoding="utf-8")
    report = ApktoolService(tmp_path).method_context(project, "large.smali", "x()V")
    assert report["status"] == "blocked"


def test_smali_method_context_rejects_duplicate_signatures(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    (project / "Test.smali").write_text(
        ".method public x()V\n.end method\n.method public x()V\n.end method\n", encoding="utf-8"
    )
    assert ApktoolService(tmp_path).method_context(project, "Test.smali", "x()V")["status"] == "failed"


def test_smali_method_context_bounds_method_and_references(tmp_path: Path) -> None:
    project = tmp_path / "decoded"
    project.mkdir()
    (project / "apktool.yml").write_text("versionInfo: {}\n", encoding="utf-8")
    file = project / "Test.smali"
    file.write_text(
        ".method public x()V\n" + "invoke-static {}, LExample;->x()V\n" * 101 + ".end method\n",
        encoding="utf-8",
    )
    service = ApktoolService(tmp_path)
    report = service.method_context(project, "Test.smali", "x()V")
    assert len(report["references"]) == 100
    assert report["references_truncated"] is True
    file.write_text(".method public x()V\n" + " " * (64 * 1024) + "\n.end method\n", encoding="utf-8")
    assert service.method_context(project, "Test.smali", "x()V")["status"] == "blocked"
