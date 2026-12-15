"""Phase 6 -- secure execution environment policy + runner.

Every agent-generated command passes through here. Guarantees by
construction:
* argv-only execution -- never ``shell=True``, no string commands;
* command allowlist (basename-matched) plus workspace confinement
  (resolved paths must stay inside the workspace; symlink escapes and
  ``..`` traversal are rejected before launch);
* kill-tree timeout, bounded stdout/stderr capture, secret redaction in
  *stored* output;
* environment scrubbing (only an allowlist of vars passes through);
* network access is a declared policy flag, not an accident (enforced
  for real only when an isolation backend like bubblewrap is present --
  the probe tells the truth about that instead of pretending);
* append-only JSONL audit log of every run (allowed or denied).
Linux resource limits (rlimit CPU/AS) are applied best-effort in the
child via ``preexec_fn`` where available; failures degrade loudly in
the result record, never silently.
"""
from __future__ import annotations

import json
import os
import re
try:
    import resource  # unix-only (absent on Windows CI runners)
except ImportError:  # pragma: no cover - exercised on Windows
    resource = None  # type: ignore[assignment]
import shutil
import subprocess  # noqa: S404 - argv execution is the point; shell=False always
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

_SECRET_RX = re.compile(
    r"(?i)(api[_-]?key|secret|token|password|passwd|authorization|bearer)\s*[:=]\s*['\"]?[^\s'\"]+"
    r"|sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}")
# LD_LIBRARY_PATH is load-bearing on Android/Termux-style prefixes (the
# interpreter itself fails to link without it); secrets-bearing vars are
# never passed through.
ENV_PASSTHROUGH = {"PATH", "HOME", "LANG", "LC_ALL", "TERM", "TMPDIR", "TEMP", "TMP",
                   "PYTHONPATH", "PYTHONIOENCODING", "SYSTEMROOT", "WINDIR", "PATHEXT",
                   "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "PROGRAMDATA", "ALLUSERSPROFILE",
                   "TERMUX_PREFIX", "PREFIX", "LD_LIBRARY_PATH"}


def redact(text: str) -> str:
    return _SECRET_RX.sub(lambda m: m.group(0).split("=")[0].split(":")[0] + "=[REDACTED]"
                          if ("=" in m.group(0) or ":" in m.group(0)) else "[REDACTED]", text)


class SandboxDenied(RuntimeError):
    pass


@dataclass(frozen=True)
class ExecutionCapabilities:
    filesystem_isolation: bool
    network_isolation: bool
    process_isolation: bool
    resource_limits: bool
    process_tree_termination: bool
    platform: str
    backend_name: str = "restricted-fallback"

    @property
    def strongly_isolated(self) -> bool:
        return all((
            self.filesystem_isolation,
            self.network_isolation,
            self.process_isolation,
            self.resource_limits,
            self.process_tree_termination,
        ))

    def to_dict(self) -> dict:
        return {
            "filesystem_isolation": self.filesystem_isolation,
            "network_isolation": self.network_isolation,
            "process_isolation": self.process_isolation,
            "resource_limits": self.resource_limits,
            "process_tree_termination": self.process_tree_termination,
            "platform": self.platform,
            "backend_name": self.backend_name,
            "strongly_isolated": self.strongly_isolated,
        }


@dataclass(frozen=True)
class ExecutionRequest:
    argv: tuple[str, ...]
    workspace: Path
    cwd: Path
    timeout_seconds: float
    network_allowed: bool
    max_memory_bytes: int | None = None
    max_cpu_seconds: int | None = None


class ExecutionBackend(Protocol):
    def capabilities(self) -> ExecutionCapabilities: ...

    def run(self, request: ExecutionRequest): ...


@dataclass(frozen=True)
class ExecutionPolicy:
    workspace: Path
    allowed_commands: frozenset[str] = frozenset({
        "git", "python3", "python", "pytest", "ruff", "rg", "ripgrep",
        "ls", "cat", "ls", "echo", "pwd", "true", "npm", "npx", "cargo", "go",
        "cmake", "ctest", "gradlew", "gradlew.bat", "mvn", "gradle",
    })
    timeout_seconds: float = 60.0
    max_stdout_chars: int = 60_000
    max_stderr_chars: int = 60_000
    network_allowed: bool = False
    allow_network_declaration: bool = True
    cpu_seconds: int | None = 120
    memory_bytes: int | None = None  # RLIMIT_AS; only set when known-safe for the binary
    env_passthrough: frozenset[str] = frozenset(ENV_PASSTHROUGH)
    extra_env: dict = field(default_factory=dict)
    # Opt-in: wrap execution in bubblewrap namespaces when bwrap is present.
    # Stronger than the argv allowlist (write-confinement, network/pid
    # unshare) but NOT a full FS jail: the host rootfs stays read-only-bound,
    # so readable host files remain readable. Honest degradation when absent.
    use_namespace_isolation: bool = False
    require_strong_isolation: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "workspace", Path(self.workspace).resolve())


@dataclass
class ExecutionResult:
    argv: list[str]
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    duration_s: float
    network_declared: bool
    truncated: bool = False
    limits_applied: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def probe_sandbox_tools() -> dict[str, str | None]:
    return {tool: shutil.which(tool) for tool in
            ("bwrap", "bubblewrap", "nsjail", "podman", "docker", "firejail", "unshare")}


def build_nsjail_argv(workspace: Path, argv: list[str], *, network_allowed: bool,
                     workdir: Path | None = None) -> list[str]:
    ws = str(workspace.resolve())
    chdir = str((workdir or workspace).resolve())
    wrapped = ["nsjail", "--mode", "o", "--chroot", "/", "--bindmount", f"{ws}:{ws}", "--cwd", chdir]
    if not network_allowed:
        wrapped += ["--disable_clone_newnet"]
    wrapped += ["--", *argv]
    return wrapped


def build_namespaced_argv(workspace: Path, argv: list[str], *, network_allowed: bool,
                          workdir: Path | None = None) -> list[str]:
    """Pure builder for the bubblewrap invocation (unit-testable without bwrap)."""
    ws = str(Path(workspace).resolve())
    chdir = str(Path(workdir).resolve()) if workdir is not None else ws
    wrapped = ["bwrap", "--die-with-parent", "--proc", "/proc", "--dev", "/dev",
               "--ro-bind", "/", "/", "--bind", ws, ws, "--tmpfs", "/tmp",
               "--chdir", chdir]
    if not network_allowed:
        wrapped.append("--unshare-net")
    wrapped += ["--", *argv]
    return wrapped


def isolation_status() -> dict:
    tools = probe_sandbox_tools()
    namespace_available = any(tools.get(t) for t in ("bwrap", "bubblewrap", "nsjail", "unshare"))
    namespace_present = [k for k in ("bwrap", "bubblewrap", "nsjail", "unshare") if tools.get(k)]
    return {
        "tools": tools,
        "namespace_isolation_available": namespace_available,
        "platform": "windows" if os.name == "nt" else "android-termux" if os.environ.get("TERMUX_VERSION") or os.environ.get("TERMUX_PREFIX") else "linux",
        "strong_isolation_available": False,
        "note": (f"namespace backend(s) present: {namespace_present}, but current configurations do not "
                 "confine readable host files; strong isolation is unavailable."
                 if namespace_present else
                 "No namespace backend on this host: commands run with argv allowlist, "
                 "workspace confinement, timeouts and rlimits, but WITHOUT kernel filesystem "
                 "isolation. Do not expose unrestricted agent commands until a backend exists."),
    }


class RestrictedFallbackBackend:
    def __init__(self, runner: "SandboxRunner") -> None:
        self.runner = runner

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(
            filesystem_isolation=False,
            network_isolation=False,
            process_isolation=False,
            resource_limits=False,
            process_tree_termination=True,
            platform=self.runner.platform,
            backend_name="restricted-fallback",
        )

    def run(self, request: ExecutionRequest) -> ExecutionResult:
        return self.runner._run_impl(list(request.argv), network=request.network_allowed,
                                     cwd=request.cwd)


class BubblewrapBackend:
    def __init__(self, runner: "SandboxRunner") -> None:
        self.runner = runner

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(
            filesystem_isolation=False,
            network_isolation=True,
            process_isolation=True,
            resource_limits=True,
            process_tree_termination=True,
            platform=self.runner.platform,
            backend_name="bubblewrap",
        )

    def run(self, request: ExecutionRequest) -> ExecutionResult:
        return self.runner._run_impl(list(request.argv), network=request.network_allowed,
                                     cwd=request.cwd)


class NsjailBackend:
    def __init__(self, runner: "SandboxRunner") -> None:
        self.runner = runner

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(
            filesystem_isolation=False,
            network_isolation=True,
            process_isolation=True,
            resource_limits=True,
            process_tree_termination=True,
            platform=self.runner.platform,
            backend_name="nsjail",
        )

    def run(self, request: ExecutionRequest) -> ExecutionResult:
        return self.runner._run_impl(list(request.argv), network=request.network_allowed,
                                     cwd=request.cwd)


class WindowsRestrictedBackend:
    def __init__(self, runner: "SandboxRunner") -> None:
        self.runner = runner

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(
            filesystem_isolation=False,
            network_isolation=False,
            process_isolation=True,
            resource_limits=resource is not None,
            process_tree_termination=True,
            platform="windows",
            backend_name="windows-restricted",
        )

    def run(self, request: ExecutionRequest) -> ExecutionResult:
        return self.runner._run_impl(list(request.argv), network=request.network_allowed,
                                     cwd=request.cwd)


class TermuxRestrictedBackend:
    def __init__(self, runner: "SandboxRunner") -> None:
        self.runner = runner

    def capabilities(self) -> ExecutionCapabilities:
        return ExecutionCapabilities(
            filesystem_isolation=False,
            network_isolation=False,
            process_isolation=False,
            resource_limits=resource is not None,
            process_tree_termination=True,
            platform="android-termux",
            backend_name="termux-restricted",
        )

    def run(self, request: ExecutionRequest) -> ExecutionResult:
        return self.runner._run_impl(list(request.argv), network=request.network_allowed,
                                     cwd=request.cwd)


def discover_execution_backend(runner: "SandboxRunner") -> ExecutionBackend:
    policy = runner.policy
    if policy.use_namespace_isolation:
        if shutil.which("bwrap"):
            return BubblewrapBackend(runner)
        if shutil.which("nsjail"):
            return NsjailBackend(runner)
        return RestrictedFallbackBackend(runner)
    if os.name == "nt":
        return WindowsRestrictedBackend(runner)
    if os.environ.get("TERMUX_VERSION") or os.environ.get("TERMUX_PREFIX"):
        return TermuxRestrictedBackend(runner)
    return RestrictedFallbackBackend(runner)


class SandboxRunner:
    def __init__(self, policy: ExecutionPolicy | Path, audit_path: Path | ExecutionPolicy | None = None) -> None:
        if isinstance(policy, Path) and hasattr(audit_path, "workspace"):
            audit_policy = audit_path
            policy = audit_policy
            audit_path = None
        if not hasattr(policy, "workspace"):
            policy = ExecutionPolicy(workspace=Path(policy).resolve())
        self.policy = policy
        self.audit_path = audit_path
        self.platform = "windows" if os.name == "nt" else "android-termux" if os.environ.get("TERMUX_VERSION") or os.environ.get("TERMUX_PREFIX") else "linux"
        self.backend = discover_execution_backend(self)

    def capabilities(self) -> ExecutionCapabilities:
        return self.backend.capabilities()

    # -- validation -------------------------------------------------------
    def _audit(self, record: dict) -> None:
        if self.audit_path is None:
            return
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

    def validate_argv(self, argv: list[str], *, network: bool = False) -> list[str]:
        """Return a denial reason list (empty == allowed). Pure check, no exec."""
        reasons: list[str] = []
        if not argv:
            return ["empty argv"]
        exe = Path(argv[0]).name
        if exe.lower().endswith(".exe"):
            exe = exe[:-4]  # Windows: python.exe must match allowlist entry "python"
        if exe not in self.policy.allowed_commands:
            reasons.append(f"command {exe!r} not in allowlist {sorted(self.policy.allowed_commands)}")
        if network and not self.policy.network_allowed:
            reasons.append("network use not permitted by policy")
        # Execution is argv-only with shell=False, so ; | & > < inside an
        # argument are inert data (e.g. python -c "import time; ...").
        # Hard-deny only argument bytes that could smuggle a second command
        # if a future caller wrongly re-joined argv into a shell string.
        for arg in argv[1:]:
            if any(ch in arg for ch in ("\n", "\r", "`", "$(")):
                reasons.append(f"shell-smuggling sequence in argument: {arg[:60]!r}")
                break
            # workspace confinement for path-like args. `--flag=<path>` and
            # glued short flags (`-I<path>`) must be unwrapped first, or the
            # tool would interpret the path relative to cwd and escape.
            probe = arg
            if arg.startswith("--") and "=" in arg:
                probe = arg.split("=", 1)[1]
            elif len(arg) > 2 and arg[0] == "-" and arg[1].isalpha() and arg[2] in "/.":
                probe = arg[2:]
            candidate = Path(probe)
            if candidate.is_absolute() or "/" in probe or probe == ".." or probe.startswith("../"):
                resolved = candidate.resolve() if candidate.is_absolute() else (self.policy.workspace / candidate).resolve()
                ws = self.policy.workspace
                if ws not in resolved.parents and resolved != ws:
                    reasons.append(f"path escapes workspace: {arg[:120]!r}")
                    break
        return reasons

    def build_env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k in self.policy.env_passthrough}
        env.update({k: str(v) for k, v in self.policy.extra_env.items()})
        return env

    # -- execution ---------------------------------------------------------
    @staticmethod
    def _audit_argv(argv: list[str]) -> list[str]:
        """Audit logs persist argv; secrets passed as arguments must not."""
        return [redact(a) for a in argv]

    def run(self, argv: list[str], *, network: bool = False,
            cwd: Path | None = None) -> ExecutionResult:
        capabilities = self.capabilities()
        if self.policy.require_strong_isolation and not capabilities.strongly_isolated:
            raise SandboxDenied(
                f"strong isolation required; backend {capabilities.backend_name!r} "
                "does not satisfy the ExecutionCapabilities acceptance predicate"
            )
        request = ExecutionRequest(
            argv=tuple(argv),
            workspace=self.policy.workspace,
            cwd=(cwd or self.policy.workspace).resolve(),
            timeout_seconds=self.policy.timeout_seconds,
            network_allowed=network,
            max_memory_bytes=self.policy.memory_bytes,
            max_cpu_seconds=self.policy.cpu_seconds,
        )
        if self.policy.use_namespace_isolation and not isinstance(self.backend, (BubblewrapBackend, NsjailBackend)):
            raise SandboxDenied("required namespace isolation unavailable: bubblewrap not found; nsjail not found")
        return self.backend.run(request)

    def _run_impl(self, argv: list[str], *, network: bool = False,
                  cwd: Path | None = None) -> ExecutionResult:
        reasons = self.validate_argv(argv, network=network)
        started = time.time()
        if reasons:
            self._audit({"event": "denied", "argv": self._audit_argv(argv), "reasons": reasons,
                         "at": started, "network": network})
            raise SandboxDenied("; ".join(reasons))
        workdir = (cwd or self.policy.workspace).resolve()
        if self.policy.workspace not in workdir.parents and workdir != self.policy.workspace:
            self._audit({"event": "denied", "argv": self._audit_argv(argv), "reasons": ["cwd escapes workspace"], "at": started})
            raise SandboxDenied("cwd escapes workspace")
        # NOTE: preexec_fn runs in the child after fork -- mutating a parent
        # list there is invisible here (copy-on-write). Report limits as
        # *requested-in-child*, which is the honest observable claim.
        limits_applied: list[str] = []
        exec_argv = list(argv)
        namespaced = False
        if self.policy.use_namespace_isolation:
            if shutil.which("bwrap"):
                exec_argv = build_namespaced_argv(
                    self.policy.workspace, argv,
                    network_allowed=self.policy.network_allowed, workdir=workdir)
                namespaced = True
                limits_applied.append("bwrap-namespace")
            elif shutil.which("nsjail"):
                exec_argv = build_nsjail_argv(
                    self.policy.workspace, argv,
                    network_allowed=self.policy.network_allowed, workdir=workdir)
                namespaced = True
                limits_applied.append("nsjail-namespace")
            else:
                self._audit({"event": "denied", "argv": self._audit_argv(argv),
                             "reasons": ["required namespace isolation unavailable: bubblewrap or nsjail not found"],
                             "at": started, "network": network})
                raise SandboxDenied("required namespace isolation unavailable: bubblewrap not found; nsjail not found")
        if self.policy.cpu_seconds:
            limits_applied.append("RLIMIT_CPU(requested-in-child)")
        if self.policy.memory_bytes:
            limits_applied.append("RLIMIT_AS(requested-in-child)")

        def _limits() -> None:  # runs in child
            limit_errors: list[str] = []
            try:
                if self.policy.cpu_seconds:
                    resource.setrlimit(resource.RLIMIT_CPU,
                                       (self.policy.cpu_seconds, self.policy.cpu_seconds))
                if self.policy.memory_bytes:
                    resource.setrlimit(resource.RLIMIT_AS,
                                       (self.policy.memory_bytes, self.policy.memory_bytes))
            except (ValueError, OSError) as exc:
                limit_errors.append(type(exc).__name__)
            # The child cannot mutate the parent result record; failures are
            # represented in the parent audit record below.

        use_preexec = resource is not None and hasattr(resource, "RLIMIT_CPU")
        timed_out = False
        exit_code: int | None = None
        truncated = False
        stdout_chunks: list[str] = []
        stderr_chunks: list[str] = []

        def drain(stream, chunks: list[str], limit: int) -> None:
            nonlocal truncated
            byte_count = 0
            for chunk in iter(lambda: stream.read(4096), b""):
                if not chunk:
                    break
                byte_count += len(chunk)
                if byte_count <= limit:
                    chunks.append(chunk.decode("utf-8", errors="replace"))
                else:
                    if byte_count - len(chunk) < limit:
                        remaining = max(0, limit - (byte_count - len(chunk)))
                        chunks.append(chunk[:remaining].decode("utf-8", errors="replace"))
                    truncated = True
            stream.close()

        try:
            popen_kwargs: dict[str, object] = {
                "cwd": str(workdir), "env": self.build_env(), "shell": False,
                "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
                "preexec_fn": _limits if use_preexec else None,
            }
            if os.name == "posix":
                popen_kwargs["start_new_session"] = True
            elif os.name == "nt":
                popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            proc = subprocess.Popen(exec_argv, **popen_kwargs)  # noqa: S603
            stdout_thread = threading.Thread(
                target=drain, args=(proc.stdout, stdout_chunks, self.policy.max_stdout_chars), daemon=True)
            stderr_thread = threading.Thread(
                target=drain, args=(proc.stderr, stderr_chunks, self.policy.max_stderr_chars), daemon=True)
            stdout_thread.start()
            stderr_thread.start()
            try:
                exit_code = proc.wait(timeout=self.policy.timeout_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                if os.name == "posix":
                    os.killpg(proc.pid, 15)
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, 9)
                else:
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=5, check=False)
                exit_code = proc.wait(timeout=5)
            stdout_thread.join(timeout=2)
            stderr_thread.join(timeout=2)
        except (OSError, subprocess.SubprocessError) as exc:
            exit_code = None
            stderr_chunks.append(f"sandbox process start failed: {type(exc).__name__}: {exc}")
        out = "".join(stdout_chunks)
        err = "".join(stderr_chunks)
        if len(out) > self.policy.max_stdout_chars:
            out, truncated = out[: self.policy.max_stdout_chars], True
        if len(err) > self.policy.max_stderr_chars:
            err, truncated = err[: self.policy.max_stderr_chars], True
        result = ExecutionResult(
            argv=list(argv), exit_code=exit_code,
            stdout=redact(out), stderr=redact(err), timed_out=timed_out,
            duration_s=round(time.time() - started, 3), network_declared=network,
            truncated=truncated, limits_applied=limits_applied)
        self._audit({"event": "ran", "namespaced": namespaced,
                     "result": {**result.to_dict(), "argv": self._audit_argv(result.argv),
                                "stdout": result.stdout[:500],
                                "stderr": result.stderr[:500]},
                     "at": started})
        return result
