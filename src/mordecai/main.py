import asyncio
import base64
import hashlib
import hmac
import json
import secrets
import shutil
from collections import defaultdict
from time import perf_counter
from dataclasses import asdict
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from mordecai.config import ensure_state_dirs, get_settings
from mordecai.bootstrap import build_runtime
from mordecai.dashboard import render_dashboard
from mordecai.local_models import LocalModelService
from mordecai.models import AgentPlanRequest, AndroidActionRequest, AndroidPerceptionIngestRequest, ApiErrorResponse, AvatarProfileSelectionRequest, ChatRequest, FetchRequest, GithubSearchRequest, GitBackupRequest, GoalRequest, ImprovementRequest, LocalModelActionRequest, LocalModelInstallRequest, LocalModelRoutingRequest, MemorySearchRequest, MemoryWriteRequest, RequestLatencyRecord, RoutineRequest, RuntimeFailure, ToolExecutionApiRequest, ToolExecutionApiResponse, VoiceSessionEventRequest, VoiceSessionStartRequest, VoiceSynthesizeRequest, VoiceTranscribeRequest, WebSearchRequest
from mordecai.perception import PerceptionService
from mordecai.planner import PlannerService
from mordecai.runtime_contracts import provider_registry_snapshot, tool_manifest_snapshot
from mordecai.runtime_contract_models import RuntimeHealth, RuntimeInstallRequest, RuntimeInstallResponse, TerminalInputRequest, TerminalResizeRequest, TerminalSessionRequest, TerminalSessionResponse
from mordecai.runtime_lifecycle import RuntimeLifecycle, TerminalService
from mordecai.package_catalog import (
    architecture as package_architecture,
    package_catalog,
    package_install_result,
    package_status,
)
from mordecai.device_contract_models import DeviceIdentity, DevicePairApprove, DevicePairChallenge, DevicePairRequest, DevicePairResponse, DevicePairResult
from mordecai.engineering.worker_auth import WorkerAuthStore, WorkerAuthError, WorkerIdentity
from mordecai.engineering.permissions import TaskPermissions
from mordecai.store import StateStoreError
from mordecai.unlock_intel.vulnerability import AdvisoryRecord
from mordecai.voice import VoiceService
from mordecai.voice_sessions import VoiceSessionService
from mordecai_core.provider_contracts import ProviderError
from mordecai_core.tool_registry import RuntimeContext


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    from mordecai.credentials import FernetCredentialStore
    credential_store = FernetCredentialStore(settings.data_dir)
    app.state.credential_store = credential_store
    from mordecai_core.runtime import get_runtime_components

    components = get_runtime_components()
    runtime = components.runtime
    proxy = components.proxy
    git_service = components.git_service
    improvement_manager = components.improvement_manager
    android = components.android_controller
    policy = components.policy
    local_models = LocalModelService(settings, proxy=proxy, store=components.store)
    voice_service = VoiceService(settings)
    perception_service = PerceptionService(components.store)
    planner_service = PlannerService(components, perception_service)
    voice_sessions = VoiceSessionService(components.store, planner_service, voice_service, runtime.voice().wake_words)
    runtime_lifecycle = RuntimeLifecycle(settings.state_dir, settings.workspace_dir)
    terminal_service = TerminalService(settings.workspace_dir)
    from mordecai.action_approval import ActionApprovalCenter, ActionBinding
    from mordecai.resource_leases import ResourceLeaseManager
    from mordecai.apktool_service import ApktoolService
    from mordecai.identity import IdentityStore
    from mordecai.git_policy import GitPolicy

    action_approvals = ActionApprovalCenter(timeout_seconds=60, state_dir=settings.state_dir)
    resource_leases = ResourceLeaseManager(timeout_seconds=600)
    apktool_service = ApktoolService(settings.workspace_dir)
    identity_store = IdentityStore(settings.state_dir)
    git_policy = GitPolicy(settings.workspace_dir)
    worker_auth_store = WorkerAuthStore(settings.state_dir)
    pairing_secret = settings.device_pairing_secret or base64.urlsafe_b64encode(worker_auth_store.secret).decode("ascii").rstrip("=")
    pending_device_approvals: set[str] = set()
    device_task_owners: dict[str, str] = {}
    device_terminal_owners: dict[str, str] = {}
    app.state.worker_auth_store = worker_auth_store
    app.state.pending_device_approvals = pending_device_approvals
    app.state.device_task_owners = device_task_owners
    app.state.device_terminal_owners = device_terminal_owners
    app.state.local_models = local_models
    app.state.runtime_lifecycle = runtime_lifecycle
    app.state.terminal_service = terminal_service
    app.state.action_approvals = action_approvals
    app.state.resource_leases = resource_leases
    app.state.apktool_service = apktool_service
    app.state.identity_store = identity_store
    app.state.git_policy = git_policy
    app.state.voice_service = voice_service
    app.state.perception_service = perception_service
    app.state.planner_service = planner_service
    app.state.voice_sessions = voice_sessions

    @app.middleware("http")
    async def enforce_engineering_bearer(request: Request, call_next):
        configured_token = settings.engineering_api_token
        is_engineering_mutation = (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and (request.url.path.startswith("/api/engineering/") or request.url.path == "/api/chat")
        )
        if configured_token and is_engineering_mutation:
            authorization = request.headers.get("Authorization", "")
            supplied = authorization[7:] if authorization.startswith("Bearer ") else ""
            if not hmac.compare_digest(supplied, configured_token):
                raise HTTPException(status_code=401, detail="Engineering API bearer token required")
        return await call_next(request)

    @app.middleware("http")
    async def record_request_latency(request: Request, call_next):
        supplied_request_id = request.headers.get("X-Mordecai-Request-ID", "").strip()
        request_id = (
            supplied_request_id
            if len(supplied_request_id) >= 12
            and len(supplied_request_id) <= 128
            and supplied_request_id.replace("-", "").replace("_", "").isalnum()
            else uuid4().hex[:12]
        )
        started = perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            duration_ms = (perf_counter() - started) * 1000
            # File I/O must not block the event loop on every request.
            await asyncio.to_thread(
                components.store.append_request_latency,
                RequestLatencyRecord(
                    request_id=request_id,
                    method=request.method,
                    path=request.url.path,
                    status_code=status_code,
                    duration_ms=duration_ms,
                    metadata={"query_params": len(request.query_params)},
                ),
            )
            raise
        duration_ms = (perf_counter() - started) * 1000
        await asyncio.to_thread(
            components.store.append_request_latency,
            RequestLatencyRecord(
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status_code=status_code,
                duration_ms=duration_ms,
                metadata={"query_params": len(request.query_params)},
            ),
        )
        response.headers["X-Mordecai-Request-ID"] = request_id
        return response

    def raise_api_error(status_code: int, code: str, message: str, details: dict[str, object] | None = None) -> None:
        raise HTTPException(
            status_code=status_code,
            detail=ApiErrorResponse(error=RuntimeFailure(code=code, message=message, details=details or {})).model_dump(mode="json"),
        )

    def raise_mapped_exception(exc: Exception) -> None:
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        if isinstance(exc, StateStoreError):
            raise_api_error(500, "StateStoreFailure", str(exc))
        if isinstance(exc, ProviderError):
            raise_api_error(503, "ProviderUnavailable", str(exc))
        if isinstance(exc, PermissionError):
            raise_api_error(403, "PermissionDenied", str(exc))
        if isinstance(exc, FileNotFoundError):
            raise_api_error(404, "NotFound", str(exc))
        if isinstance(exc, KeyError):
            raise_api_error(404, "NotFound", str(exc).strip("'"))
        if isinstance(exc, ValueError):
            raise_api_error(400, "ValidationFailure", str(exc))
        if isinstance(exc, RuntimeError):
            lowered = str(exc).lower()
            if "rate limit" in lowered:
                raise_api_error(429, "RateLimited", str(exc))
            raise_api_error(400, "ExecutionFailed", str(exc))
        raise_api_error(500, "ExecutionFailed", str(exc))

    def status_code_for_failure(code: str) -> int:
        if code in {"PermissionDenied"}:
            return 403
        if code in {"ValidationFailure", "AutomationMismatch", "ContextOverflow"}:
            return 400
        if code in {"ToolTimeout"}:
            return 408
        if code in {"RateLimited"}:
            return 429
        if code in {"ProviderUnavailable"}:
            return 503
        if code in {"ExecutionCancelled"}:
            return 409
        return 500

    @app.get("/", response_class=HTMLResponse)
    async def dashboard() -> str:
        return render_dashboard()

    @app.get("/dashboard", response_class=HTMLResponse)
    async def dashboard_alias() -> str:
        return render_dashboard()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "name": settings.app_name, "environment": settings.environment}

    def require_runtime_mutation(request: Request) -> None:
        configured_token = settings.engineering_api_token
        if not configured_token:
            client_host = request.client.host if request.client else ""
            if client_host not in {"127.0.0.1", "::1", "localhost"}:
                raise HTTPException(status_code=401, detail="Runtime mutation requires MORDECAI_ENGINEERING_API_TOKEN")
            return
        authorization = request.headers.get("Authorization", "")
        supplied = authorization[7:] if authorization.startswith("Bearer ") else ""
        if not hmac.compare_digest(supplied, configured_token):
            raise HTTPException(status_code=401, detail="Runtime mutation bearer token required")

    @app.get("/api/v1/packages/catalog")
    async def package_catalog_v1() -> dict:
        packages = package_catalog()
        return {
            "schema": "mordecai-package-catalog/v1",
            "architecture": package_architecture(),
            "packages": packages,
        }

    @app.get("/api/v1/packages/{name}")
    async def package_status_v1(name: str) -> dict:
        return package_status(name)

    @app.post("/api/v1/packages/{name}/install")
    async def package_install_v1(request: Request, name: str, payload: dict[str, object] | None = None) -> dict:
        require_runtime_mutation(request)
        approved = (payload or {}).get("approved", False)
        if not isinstance(approved, bool):
            raise HTTPException(status_code=422, detail="approved must be a boolean")
        return package_install_result(name, approved)

    @app.get("/api/v1/runtime/health")
    async def runtime_health_v1() -> RuntimeHealth:
        state = runtime_lifecycle.load()
        storage = shutil.disk_usage(settings.data_dir).free if settings.data_dir.exists() else 0
        return RuntimeHealth(
            mode=state.mode,
            status=state.status,
            version=state.version,
            architecture=state.architecture,
            provider_available=runtime.provider_router.preferred_provider_name() != "rule-based",
            local_inference_available=False,
            active_tasks=0,
            storage_available_bytes=max(0, storage),
            issues=[state.detail] if state.detail else [],
        )

    def worker_authorized(request: Request, scope: str):
        authorization = request.headers.get("Authorization", "")
        nonce = request.headers.get("X-Worker-Nonce", "")
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Worker bearer token required")
        try:
            return worker_auth_store.verify_token(authorization[7:].strip(), scope, nonce)
        except WorkerAuthError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    def device_id() -> str:
        identity_path = settings.state_dir / "device-id.txt"
        if identity_path.is_file():
            return identity_path.read_text(encoding="utf-8").strip()
        value = hashlib.sha256(worker_auth_store.secret).hexdigest()[:32]
        identity_path.parent.mkdir(parents=True, exist_ok=True)
        identity_path.write_text(value, encoding="utf-8")
        return value

    @app.get("/api/v1/device/identity", response_model=DeviceIdentity)
    async def device_identity_v1() -> DeviceIdentity:
        return DeviceIdentity(device_id=device_id(), name=settings.app_name, platform="android")

    @app.get("/api/v1/device/health")
    async def device_health_v1(request: Request) -> dict:
        worker_authorized(request, "tasks.read")
        return {"status": "healthy", "device_id": device_id(), "runtime": "Mordecai", "tls_required": True}

    @app.get("/api/v1/device/capabilities")
    async def device_capabilities_v1() -> dict:
        return {"device_id": device_id(), "capabilities": ["tasks", "terminal", "repository", "health"], "approval_required": True}

    @app.post("/api/v1/device/pair/request", response_model=DevicePairChallenge)
    async def device_pair_request_v1(request: Request, payload: DevicePairRequest) -> DevicePairChallenge:
        external = request.url.scheme != "http" or (request.client.host if request.client else "") not in {"127.0.0.1", "::1", "localhost"}
        if external:
            raise HTTPException(status_code=426, detail="Remote pairing requires an explicit TLS reverse proxy")
        try:
            challenge = worker_auth_store.create_pairing_challenge(payload.client_id)
        except WorkerAuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return DevicePairChallenge(client_id=payload.client_id, challenge=challenge)

    @app.post("/api/v1/device/pair/approve", response_model=DevicePairResult)
    async def device_pair_approve_v1(request: Request, payload: DevicePairApprove) -> DevicePairResult:
        require_runtime_mutation(request)
        pending_device_approvals.add(payload.client_id)
        return DevicePairResult(status="approved", host_id=payload.client_id)

    @app.post("/api/v1/device/pair/response", response_model=DevicePairResult)
    async def device_pair_response_v1(payload: DevicePairResponse) -> DevicePairResult:
        try:
            worker_auth_store.verify_pairing_challenge(payload.client_id, payload.challenge, payload.response, pairing_secret)
        except WorkerAuthError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if payload.client_id not in pending_device_approvals:
            raise HTTPException(status_code=403, detail="Host approval required")
        pending_device_approvals.remove(payload.client_id)
        grant = worker_auth_store.pair(
            WorkerIdentity(payload.client_id, "", "android", ("tasks", "terminal")),
            ("tasks.write", "tasks.read", "tasks.control", "terminal.read", "terminal.write"),
        )
        token = worker_auth_store.issue_token(grant)
        return DevicePairResult(status="approved", host_id=payload.client_id, token=token)

    @app.post("/api/v1/device/pair/revoke")
    async def device_pair_revoke_v1(request: Request, payload: dict[str, str]) -> dict:
        require_runtime_mutation(request)
        client_id = (payload.get("client_id") or "").strip()
        if not client_id:
            raise HTTPException(status_code=400, detail="client_id is required")
        worker_auth_store.revoke(client_id)
        pending_device_approvals.discard(client_id)
        for task_id, owner_id in list(device_task_owners.items()):
            if owner_id == client_id:
                device_task_owners.pop(task_id, None)
        return {"status": "revoked", "client_id": client_id}

    @app.get("/api/v1/device/tasks/{task_id}")
    async def device_task_status_v1(request: Request, task_id: str) -> dict:
        identity = worker_authorized(request, "tasks.read")
        if device_task_owners.get(task_id) != identity.worker_id:
            raise HTTPException(status_code=403, detail="task ownership denied")
        try:
            return runtime.engineering.get_task(task_id).summary()
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/device/tasks/{task_id}/cancel")
    async def device_task_cancel_v1(request: Request, task_id: str) -> dict:
        identity = worker_authorized(request, "tasks.control")
        if device_task_owners.get(task_id) != identity.worker_id:
            raise HTTPException(status_code=403, detail="task ownership denied")
        return runtime.engineering.cancel_task(task_id)

    @app.post("/api/v1/device/tasks")
    async def device_task_create_v1(request: Request, payload: dict[str, object]) -> dict:
        identity = worker_authorized(request, "tasks.write")
        goal = str(payload.get("goal") or "").strip()
        if not goal:
            raise HTTPException(status_code=400, detail="goal is required")
        permissions = TaskPermissions(
            allow_file_reads=True,
            allow_file_writes=bool(payload.get("allow_file_writes", False)),
            allow_commands=bool(payload.get("allow_commands", False)),
            allow_network=bool(payload.get("allow_network", False)),
            allow_git_write=bool(payload.get("allow_git_write", False)),
            allow_package_install=bool(payload.get("allow_package_install", False)),
            allow_deployment=bool(payload.get("allow_deployment", False)),
            allow_paid_models=bool(payload.get("allow_paid_models", False)),
        )
        task_id = runtime.engineering.create_task(goal, permissions=permissions)
        device_task_owners[task_id] = identity.worker_id
        result = await runtime.engineering.run_task(task_id)
        return {"status": "submitted", "task_id": task_id, "result": result}

    @app.get("/api/v1/device/tasks/{task_id}/events")
    async def device_task_events_v1(request: Request, task_id: str) -> dict:
        identity = worker_authorized(request, "tasks.read")
        if device_task_owners.get(task_id) != identity.worker_id:
            raise HTTPException(status_code=403, detail="task ownership denied")
        return {"task_id": task_id, "events": runtime.engineering.get_task_events(task_id)}

    @app.get("/api/v1/runtime/manifest")
    async def runtime_manifest_v1() -> dict:
        return runtime_lifecycle.manifest()

    @app.post("/api/v1/runtime/install", response_model=RuntimeInstallResponse)
    async def runtime_install_v1(request: Request, payload: RuntimeInstallRequest) -> RuntimeInstallResponse:
        require_runtime_mutation(request)
        result = runtime_lifecycle.install(payload.version, payload.architecture, payload.install_models, payload.approved)
        return RuntimeInstallResponse.model_validate(result)

    @app.get("/api/v1/runtime/install/{install_id}", response_model=RuntimeInstallResponse)
    async def runtime_install_status_v1(request: Request, install_id: str) -> RuntimeInstallResponse:
        require_runtime_mutation(request)
        state = runtime_lifecycle.load()
        status = "installing" if state.status == "installing" else "failed" if state.status == "failed" else "blocked"
        return RuntimeInstallResponse(install_id=install_id, status=status, detail=state.detail)

    @app.post("/api/v1/runtime/install/{install_id}/cancel", response_model=RuntimeInstallResponse)
    async def runtime_install_cancel_v1(request: Request, install_id: str) -> RuntimeInstallResponse:
        require_runtime_mutation(request)
        state = runtime_lifecycle.rollback()
        return RuntimeInstallResponse(install_id=install_id, status="blocked", detail=state.detail)

    @app.post("/api/v1/runtime/start")
    async def runtime_start_v1(request: Request) -> dict:
        require_runtime_mutation(request)
        state = runtime_lifecycle.start()
        return state.model_dump(mode="json")

    @app.post("/api/v1/runtime/stop")
    async def runtime_stop_v1(request: Request) -> dict:
        require_runtime_mutation(request)
        return runtime_lifecycle.stop().model_dump(mode="json")

    @app.post("/api/v1/runtime/restart")
    async def runtime_restart_v1(request: Request) -> dict:
        require_runtime_mutation(request)
        return runtime_lifecycle.restart().model_dump(mode="json")

    @app.post("/api/v1/runtime/rollback")
    async def runtime_rollback_v1(request: Request) -> dict:
        require_runtime_mutation(request)
        return runtime_lifecycle.rollback().model_dump(mode="json")

    @app.post("/api/v1/terminal/sessions", response_model=TerminalSessionResponse)
    async def terminal_create_v1(request: Request, payload: TerminalSessionRequest) -> TerminalSessionResponse:
        require_runtime_mutation(request)
        try:
            session = terminal_service.create(payload.cwd, payload.shell, payload.columns, payload.rows, payload.execution_profile, payload.timeout_seconds)
        except (ValueError, PermissionError, RuntimeError) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return TerminalSessionResponse(session_id=session.session_id, status=session.status, cwd=str(session.cwd), shell=session.shell, execution_profile=session.execution_profile, created_at=session.created_at)

    @app.get("/api/v1/terminal/sessions/{session_id}/output")
    async def terminal_output_v1(request: Request, session_id: str) -> dict:
        require_runtime_mutation(request)
        try:
            payload, output = terminal_service.read(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        import base64 as b64
        payload["stdout_b64"] = b64.b64encode(output).decode("ascii")
        return payload

    @app.post("/api/v1/terminal/sessions/{session_id}/input")
    async def terminal_input_v1(request: Request, session_id: str, payload: TerminalInputRequest) -> dict:
        require_runtime_mutation(request)
        try:
            terminal_service.write(session_id, payload.input_b64)
        except (KeyError, ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"session_id": session_id, "status": "accepted"}

    @app.post("/api/v1/terminal/sessions/{session_id}/resize")
    async def terminal_resize_v1(request: Request, session_id: str, payload: TerminalResizeRequest) -> dict:
        require_runtime_mutation(request)
        try:
            terminal_service.resize(session_id, payload.columns, payload.rows)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"session_id": session_id, "columns": payload.columns, "rows": payload.rows}

    @app.post("/api/v1/terminal/sessions/{session_id}/terminate")
    async def terminal_terminate_v1(request: Request, session_id: str) -> dict:
        require_runtime_mutation(request)
        terminal_service.terminate(session_id)
        return {"session_id": session_id, "status": "exited"}

    def verify_terminal_owner(request: Request, session_id: str, scope: str) -> str:
        identity = worker_authorized(request, scope)
        if device_terminal_owners.get(session_id) != identity.worker_id:
            raise HTTPException(status_code=403, detail="terminal session ownership denied")
        return identity.worker_id

    @app.post("/api/v1/device/terminal/sessions", response_model=TerminalSessionResponse)
    async def device_terminal_create_v1(request: Request, payload: TerminalSessionRequest) -> TerminalSessionResponse:
        identity = worker_authorized(request, "terminal.write")
        try:
            session = terminal_service.create(payload.cwd, payload.shell, payload.columns, payload.rows, payload.execution_profile, payload.timeout_seconds)
        except (ValueError, PermissionError, RuntimeError) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        device_terminal_owners[session.session_id] = identity.worker_id
        return TerminalSessionResponse(session_id=session.session_id, status=session.status, cwd=str(session.cwd), shell=session.shell, execution_profile=session.execution_profile, created_at=session.created_at)

    @app.get("/api/v1/device/terminal/sessions/{session_id}/output")
    async def device_terminal_output_v1(request: Request, session_id: str) -> dict:
        verify_terminal_owner(request, session_id, "terminal.read")
        try:
            payload, output = terminal_service.read(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        payload["stdout_b64"] = base64.b64encode(output).decode("ascii")
        return payload

    @app.post("/api/v1/device/terminal/sessions/{session_id}/input")
    async def device_terminal_input_v1(request: Request, session_id: str, payload: TerminalInputRequest) -> dict:
        verify_terminal_owner(request, session_id, "terminal.write")
        try:
            terminal_service.write(session_id, payload.input_b64)
        except (KeyError, ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"session_id": session_id, "status": "accepted"}

    @app.post("/api/v1/device/terminal/sessions/{session_id}/resize")
    async def device_terminal_resize_v1(request: Request, session_id: str, payload: TerminalResizeRequest) -> dict:
        verify_terminal_owner(request, session_id, "terminal.write")
        try:
            terminal_service.resize(session_id, payload.columns, payload.rows)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"session_id": session_id, "columns": payload.columns, "rows": payload.rows}

    @app.post("/api/v1/device/terminal/sessions/{session_id}/terminate")
    async def device_terminal_terminate_v1(request: Request, session_id: str) -> dict:
        verify_terminal_owner(request, session_id, "terminal.write")
        terminal_service.terminate(session_id)
        device_terminal_owners.pop(session_id, None)
        return {"session_id": session_id, "status": "exited"}

    @app.get("/api/status")
    async def status() -> dict[str, object]:
        return runtime.status().model_dump(mode="json")

    @app.get("/api/policy")
    async def policy_report() -> dict[str, object]:
        return policy.report().model_dump(mode="json")

    @app.get("/api/memory")
    async def memory() -> list[dict[str, object]]:
        return [entry.model_dump(mode="json") for entry in runtime.memory()]

    @app.get("/api/memory/records")
    async def memory_records() -> list[dict[str, object]]:
        return [record.model_dump(mode="json") for record in runtime.memory_records()]

    @app.post("/api/memory/records")
    async def create_memory_record(request: MemoryWriteRequest) -> dict[str, object]:
        return runtime.remember(request).model_dump(mode="json")

    @app.post("/api/memory/search")
    async def search_memory(request: MemorySearchRequest) -> list[dict[str, object]]:
        return [
            result.model_dump(mode="json")
            for result in runtime.search_memory(
                request.query,
                limit=request.limit,
                categories=request.categories,
                pinned_only=request.pinned_only,
            )
        ]

    @app.get("/api/goals")
    async def goals() -> list[dict[str, object]]:
        return [goal.model_dump(mode="json") for goal in runtime.goals()]

    @app.post("/api/goals")
    async def create_goal(request: GoalRequest) -> dict[str, object]:
        return runtime.create_goal(request).model_dump(mode="json")

    @app.get("/api/routines")
    async def routines() -> list[dict[str, object]]:
        return [routine.model_dump(mode="json") for routine in runtime.routines()]

    @app.post("/api/routines")
    async def create_routine(request: RoutineRequest) -> dict[str, object]:
        return runtime.create_routine(request).model_dump(mode="json")

    @app.get("/api/events")
    async def events() -> list[dict[str, object]]:
        return runtime.events()

    @app.get("/api/android/perception/latest")
    async def android_perception_latest() -> dict[str, object]:
        snapshot = app.state.perception_service.latest_snapshot()
        return snapshot.model_dump(mode="json") if snapshot else {}

    @app.get("/api/android/perception/history")
    async def android_perception_history() -> list[dict[str, object]]:
        return [snapshot.model_dump(mode="json") for snapshot in app.state.perception_service.history()]

    @app.post("/api/android/perception")
    async def android_perception_ingest(request: AndroidPerceptionIngestRequest) -> dict[str, object]:
        try:
            snapshot = app.state.perception_service.ingest(request)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return snapshot.model_dump(mode="json")

    @app.post("/api/agent/plan")
    async def agent_plan(request: AgentPlanRequest) -> dict[str, object]:
        plan = app.state.planner_service.run(request) if request.auto_execute else app.state.planner_service.build_plan(request)
        if not plan.final_response:
            plan.final_response = app.state.planner_service._compose_response(plan)
            app.state.planner_service._persist_plan(plan)
        return plan.model_dump(mode="json")

    @app.get("/api/agent/plans")
    async def agent_plan_history() -> list[dict[str, object]]:
        return [record.model_dump(mode="json") for record in app.state.planner_service.history()]

    @app.get("/api/agent/plans/{plan_id}")
    async def agent_plan_record(plan_id: str) -> dict[str, object]:
        try:
            return app.state.planner_service.get_plan(plan_id).model_dump(mode="json")
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/runtime/trace")
    async def runtime_trace() -> dict[str, object]:
        return components.trace_snapshot()

    @app.get("/api/runtime/capabilities")
    async def runtime_capabilities() -> dict[str, object]:
        return components.discover_capabilities()

    @app.get("/api/runtime/models/discover")
    async def runtime_models_discover() -> dict[str, object]:
        from mordecai.engineering.routing import (
            discover_provider_models,
            ollama_profile,
            openai_compatible_profile,
            rule_based_profile,
        )

        catalogs = [discover_provider_models(ollama_profile(base_url=settings.ollama_base_url, model=settings.ollama_model or ""))]
        if settings.openai_base_url:
            catalogs.append(discover_provider_models(openai_compatible_profile(
                base_url=settings.openai_base_url,
                model=settings.openai_model or "",
                local=False,
                paid=True,
            )))
        catalogs.insert(0, discover_provider_models(rule_based_profile()))
        return {"contract": "measured-model-catalog", "providers": catalogs}

    @app.get("/api/runtime/credentials/status")
    async def runtime_credentials_status() -> dict[str, object]:
        secret_fields = (
            "openai_api_key",
            "engineering_api_token",
            "device_pairing_secret",
            "home_assistant_access_token",
            "philips_hue_application_key",
        )
        configured = {field: getattr(settings, field) is not None and bool(str(getattr(settings, field))) for field in secret_fields}
        encrypted_store = {
            field: credential_store.contains(field)
            for field in (*secret_fields, "provider_keys", "provider_custom_headers")
        }
        return {
            "contract": "credential-status",
            "backend_secret_fields_configured": configured,
            "encrypted_store": encrypted_store,
            "plaintext_values_exposed": False,
            "android_keystore_supported": True,
            "android_keystore_physical_test": "BLOCKED",
        }

    @app.get("/api/runtime/provider-health")
    async def runtime_provider_health(refresh: bool = Query(default=False)) -> list[dict[str, object]]:
        return [record.model_dump(mode="json") for record in runtime.provider_router.health_snapshot(refresh=refresh)]

    @app.get("/api/runtime/latency")
    async def runtime_latency(
        path: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> dict[str, object]:
        # Single read: bucket and summarize in memory instead of
        # re-reading the latency file per path (previously O(N) reads).
        all_records = components.store.read_request_latencies()
        selected = all_records
        if path is not None:
            selected = [record for record in all_records if record.path == path]
        path_buckets: dict[str, list[float]] = defaultdict(list)
        for record in all_records:
            path_buckets[record.path].append(record.duration_ms)
        path_summaries = []
        for record_path, durations in sorted(path_buckets.items()):
            summary = components.store.summarize_request_latencies(record_path, records=all_records)
            path_summaries.append({"path": record_path, **summary.model_dump(mode="json")})
        return {
            "summary": components.store.summarize_request_latencies(path, records=selected).model_dump(mode="json"),
            "paths": path_summaries,
            "records": [record.model_dump(mode="json") for record in selected[-limit:]],
        }

    @app.get("/api/runtime/timelines")
    async def runtime_timelines(
        session_id: str | None = Query(default=None),
        plan_id: str | None = Query(default=None),
        status: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> list[dict[str, object]]:
        return [
            record.model_dump(mode="json")
            for record in components.store.filter_timelines(session_id=session_id, plan_id=plan_id, status=status, limit=limit)
        ]

    @app.get("/api/policy/audits")
    async def policy_audits(
        allowed: bool | None = Query(default=None),
        surface: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> list[dict[str, object]]:
        audits = components.store.read_policy_audits()
        if allowed is not None:
            audits = [audit for audit in audits if audit.allowed is allowed]
        if surface:
            audits = [audit for audit in audits if audit.surface == surface]
        return [audit.model_dump(mode="json") for audit in audits[-limit:]]

    @app.get("/api/runtime/provider-registry")
    async def runtime_provider_registry() -> dict[str, object]:
        return provider_registry_snapshot(components)

    @app.get("/api/runtime/provider-parity")
    async def runtime_provider_parity() -> dict[str, object]:
        return runtime.provider_router.provider_parity_snapshot()

    @app.post("/api/runtime/provider-registry/register")
    async def runtime_provider_register(provider: dict[str, object]) -> dict[str, object]:
        """Register or update a provider in the Provider Intelligence registry."""
        try:
            from mordecai_core.provider_registry import ProviderRecord, ProviderCategory, ApiProtocol, VerificationStatus, HealthStatus

            components.provider_registry.register_provider(
                ProviderRecord(
                    provider_id=str(provider.get("provider_id", "")),
                    name=str(provider.get("name", "")),
                    category=str(provider.get("category", ProviderCategory.PAID)),
                    api_base_url=provider.get("api_base_url"),
                    api_protocol=str(provider.get("api_protocol", ApiProtocol.CUSTOM)),
                    auth_requirements=list(provider.get("auth_requirements", [])),
                    models={},
                    streaming_support=bool(provider.get("streaming_support", False)),
                    tool_calling_support=bool(provider.get("tool_calling_support", False)),
                    vision_support=bool(provider.get("vision_support", False)),
                    free_tier_classification=str(provider.get("free_tier_classification", ProviderCategory.PAID)),
                    enabled=bool(provider.get("enabled", True)),
                    auto_routable=bool(provider.get("auto_routable", False)),
                    verification_status=str(provider.get("verification_status", VerificationStatus.UNVERIFIED)),
                    health_status=str(provider.get("health_status", HealthStatus.UNKNOWN)),
                )
            )
            return {"status": "registered", "provider_id": provider.get("provider_id")}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/runtime/provider-registry/verify/{provider_id}")
    async def runtime_provider_verify(provider_id: str, model_id: str | None = None) -> dict[str, object]:
        """Manually trigger verification for a provider (and optional model)."""
        registry = components.provider_registry
        record = registry.get_provider(provider_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"provider {provider_id} not found")

        model_id = model_id or (next(iter(record.models)) if record.models else None)
        if model_id is None:
            raise HTTPException(status_code=400, detail="no model to verify")

        from mordecai_core.provider_verification import VerificationEngine

        engine = VerificationEngine(registry)
        result = __import__("asyncio").run(engine.verify_provider(provider_id, model_id))
        return result.to_dict()

    @app.get("/api/runtime/provider-registry/summary")
    async def runtime_provider_registry_summary() -> dict[str, object]:
        """Summary of the Provider Intelligence registry."""
        return components.provider_registry.summary()

    @app.get("/api/runtime/provider-quota/{provider_id}/{model_id}")
    async def runtime_provider_quota(provider_id: str, model_id: str) -> dict[str, object]:
        """Quota snapshot for a provider/model."""
        # Build a snapshot from registry data + tracking.
        record = components.provider_registry.get_provider(provider_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"provider {provider_id} not found")
        model = record.models.get(model_id)
        if model is None:
            raise HTTPException(status_code=404, detail=f"model {model_id} not found")

        from mordecai_core.quota_manager import QuotaManager

        qm = QuotaManager()
        if record.quota:
            qm.set_limits(
                provider_id, model_id,
                daily_limit=record.quota.daily_limit,
                monthly_limit=record.quota.monthly_limit,
                remaining_quota=record.quota.remaining,
                remaining_is_estimate=record.quota.remaining_is_estimate,
                reset_time=record.quota.reset_time,
            )
        snap = qm.snapshot(provider_id, model_id)
        return snap.to_dict()

    @app.get("/api/skills")
    async def skills_catalog() -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.skills import SkillRegistry

        workspace = _Path(settings.workspace_dir).resolve()
        registry = SkillRegistry(
            bundled=workspace / "mordecai-plugin" / "skills",
            user=_Path(settings.state_dir) / "skills",
            project=workspace / ".mordecai" / "skills",
        )
        return {"contract": "skill-catalog", "skills": registry.snapshot()}

    @app.get("/api/skills/{name}")
    async def skill_detail(name: str) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.skills import SkillRegistry

        workspace = _Path(settings.workspace_dir).resolve()
        registry = SkillRegistry(
            bundled=workspace / "mordecai-plugin" / "skills",
            user=_Path(settings.state_dir) / "skills",
            project=workspace / ".mordecai" / "skills",
        )
        skill = registry.get(name)
        if skill is None:
            raise HTTPException(status_code=404, detail="skill unavailable or disabled")
        return {"name": skill.name, "description": skill.description, "source": skill.source, "body": skill.body}

    @app.get("/api/plugins/runtime")
    async def plugins_runtime() -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.plugin_runtime import PluginRuntime, WorkspaceTrust

        workspace = _Path(settings.workspace_dir).resolve()
        runtime = PluginRuntime([workspace, workspace / "mordecai-plugin"], WorkspaceTrust(_Path(settings.state_dir) / "plugin-trust.json"))
        return {"contract": "plugin-runtime", "plugins": runtime.discover()}

    @app.post("/api/plugins/install/archive")
    async def plugin_install_archive(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.plugin_runtime import PluginRuntime, WorkspaceTrust

        if request.get("authorized") is not True:
            raise HTTPException(status_code=403, detail="explicit plugin archive approval is required")
        archive = str(request.get("archive_path") or "").strip()
        if not archive:
            raise HTTPException(status_code=400, detail="archive_path is required")
        archive_path = _Path(archive).expanduser().resolve()
        workspace = _Path(settings.workspace_dir).resolve()
        if not archive_path.is_file():
            raise HTTPException(status_code=404, detail="plugin archive not found")
        trust = WorkspaceTrust(_Path(settings.state_dir) / "plugin-trust.json")
        runtime = PluginRuntime([workspace], trust)
        result = runtime.install_archive(archive_path, approved=True)
        if result["status"] == "blocked":
            raise HTTPException(status_code=400, detail=str(result["detail"]))
        return result

    @app.post("/api/plugins/{name}/approve")
    async def plugin_approve(name: str, request: dict[str, object]) -> dict[str, object]:
        if request.get("authorized") is not True:
            raise HTTPException(status_code=403, detail="explicit plugin approval is required")
        from pathlib import Path as _Path
        from mordecai.plugin_runtime import PluginRuntime, WorkspaceTrust

        workspace = _Path(settings.workspace_dir).resolve()
        if archive_path != workspace and workspace not in archive_path.parents:
            raise HTTPException(status_code=400, detail="plugin archive escapes workspace")
        trust = WorkspaceTrust(_Path(settings.state_dir) / "plugin-trust.json")
        runtime = PluginRuntime([workspace, workspace / "mordecai-plugin"], trust)
        manifest = runtime.activate(name)
        if manifest is not None:
            return {"approved": True, "name": manifest.name, "active": True}
        candidates = runtime.discover()
        for item in candidates:
            if item["name"] == name:
                if trust.approve(_Path(str(item["root"]))):
                    return {"approved": True, "name": name, "active": True}
        raise HTTPException(status_code=404, detail="plugin not found")

    @app.get("/api/runtime/tool-manifest")
    async def runtime_tool_manifest() -> dict[str, object]:
        return tool_manifest_snapshot(components)

    @app.get("/api/plugins/diagnostics")
    async def plugin_diagnostics() -> dict[str, object]:
        from pathlib import Path as _Path

        plugin_path = _Path(settings.workspace_dir).resolve() / "mordecai-plugin" / "plugin.json"
        if not plugin_path.is_file():
            return {
                "contract": "plugin-diagnostics",
                "healthy": False,
                "bundle": "mordecai-plugin",
                "errors": ["plugin manifest not found"],
                "mcp": {},
            }
        try:
            manifest = json.loads(plugin_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            return {
                "contract": "plugin-diagnostics",
                "healthy": False,
                "bundle": "mordecai-plugin",
                "errors": [str(exc)],
                "mcp": {},
            }
        mcp = manifest.get("mcp") if isinstance(manifest.get("mcp"), dict) else {}
        missing = [instruction for instruction in manifest.get("instructions", []) if not (_Path(settings.workspace_dir).resolve() / "mordecai-plugin" / instruction).exists()]
        missing += [skill for skill in manifest.get("skills", []) if not (_Path(settings.workspace_dir).resolve() / "mordecai-plugin" / skill).exists()]
        return {
            "contract": "plugin-diagnostics",
            "healthy": not missing,
            "bundle": manifest.get("name", "unknown"),
            "version": manifest.get("version", "unknown"),
            "description": manifest.get("description", ""),
            "mcp": mcp,
            "errors": [f"missing plugin path: {path}" for path in missing],
        }

    @app.get("/api/proxy/logs")
    async def proxy_logs(
        query: str | None = Query(default=None),
        allowed: bool | None = Query(default=None),
        method: str | None = Query(default=None),
        domain: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> list[dict[str, object]]:
        return [
            entry.model_dump(mode="json")
            for entry in components.store.filter_proxy_records(
                query=query,
                allowed=allowed,
                method=method,
                domain=domain,
                limit=limit,
            )
        ]

    @app.get("/api/voice")
    async def voice() -> dict[str, object]:
        return runtime.voice().__dict__

    @app.get("/api/voice/sessions")
    async def voice_session_list() -> list[dict[str, object]]:
        return [record.model_dump(mode="json") for record in app.state.voice_sessions.list_sessions()]

    @app.post("/api/voice/sessions")
    async def voice_session_start(request: VoiceSessionStartRequest) -> dict[str, object]:
        return app.state.voice_sessions.start_session(request).model_dump(mode="json")

    @app.get("/api/voice/sessions/{session_id}")
    async def voice_session_get(session_id: str) -> dict[str, object]:
        try:
            return app.state.voice_sessions.get_session(session_id).model_dump(mode="json")
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/voice/sessions/{session_id}/events")
    async def voice_session_event(session_id: str, request: VoiceSessionEventRequest) -> dict[str, object]:
        try:
            return app.state.voice_sessions.ingest_event(session_id, request).model_dump(mode="json")
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/voice/engines")
    async def voice_engines() -> dict[str, object]:
        return app.state.voice_service.engines()

    @app.get("/api/voice/catalog")
    async def voice_catalog(
        query: str | None = Query(default=None),
        category: str | None = Query(default=None),
        runtime_fit: str | None = Query(default=None),
        integration_tier: str | None = Query(default=None),
        supported_only: bool = Query(default=False),
        approval_required: bool | None = Query(default=None),
        limit: int | None = Query(default=None, ge=1, le=500),
    ) -> dict[str, object]:
        return app.state.voice_service.catalog(
            query=query,
            category=category,
            runtime_fit=runtime_fit,
            integration_tier=integration_tier,
            supported_only=supported_only,
            approval_required=approval_required,
            limit=limit,
        )

    @app.post("/api/voice/synthesize")
    async def voice_synthesize(request: VoiceSynthesizeRequest) -> dict[str, object]:
        try:
            return app.state.voice_service.synthesize(request.text, output_filename=request.output_filename)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/voice/transcribe")
    async def voice_transcribe(request: VoiceTranscribeRequest) -> dict[str, object]:
        try:
            return app.state.voice_service.transcribe(request.audio_path, model=request.model, provider=request.provider)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/avatar")
    async def avatar() -> dict[str, object]:
        return runtime.avatar().model_dump(mode="json")

    @app.get("/api/avatar/profiles")
    async def avatar_profiles() -> dict[str, object]:
        return {
            "active_profile": runtime.avatar_profile_id,
            "profiles": runtime.avatar_profiles(),
        }

    @app.post("/api/avatar/profile")
    async def select_avatar_profile(request: AvatarProfileSelectionRequest) -> dict[str, object]:
        try:
            return runtime.set_avatar_profile(request.profile_id).model_dump(mode="json")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/local-models")
    async def local_models_catalog() -> dict[str, object]:
        return app.state.local_models.catalog_snapshot().model_dump(mode="json")

    @app.post("/api/local-models/install")
    async def local_models_install(request: LocalModelInstallRequest) -> dict[str, object]:
        try:
            result = await app.state.local_models.install(request)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return result.model_dump(mode="json")

    @app.post("/api/local-models/activate")
    async def local_models_activate(request: LocalModelActionRequest) -> dict[str, object]:
        return app.state.local_models.activate_profile(request.profile_name).model_dump(mode="json")

    @app.post("/api/local-models/remove")
    async def local_models_remove(request: LocalModelActionRequest) -> dict[str, object]:
        return app.state.local_models.remove_profile(request.profile_name).model_dump(mode="json")

    @app.post("/api/local-models/routing")
    async def local_models_routing(request: LocalModelRoutingRequest) -> dict[str, object]:
        return app.state.local_models.set_routing_preference(request.preference, request.selected_profile).model_dump(mode="json")

    @app.post("/api/chat")
    async def chat(request: ChatRequest) -> dict[str, object]:
        try:
            response = await runtime.chat(
                request.message,
                mode=request.mode,
                session_id=request.session_id,
                request_id=request.request_id,
                allow_writes=request.allow_writes,
                allow_commands=request.allow_commands,
                allow_paid=request.allow_paid,
                profile_id=request.profile_id,
            )
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return response.model_dump(mode="json")

    @app.post("/api/github/search")
    async def github_search(request: GithubSearchRequest) -> list[dict[str, object]]:
        try:
            return await proxy.github_search_repositories(request.query, request.limit)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/web/search")
    async def web_search(request: WebSearchRequest) -> dict[str, object]:
        try:
            return await proxy.web_search(request.query)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/fetch")
    async def fetch(request: FetchRequest) -> dict[str, object]:
        try:
            text = await proxy.fetch_text(str(request.url))
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return {"url": str(request.url), "content": text[:5000]}

    @app.post("/api/tools/execute", response_model=ToolExecutionApiResponse)
    async def tools_execute(request: ToolExecutionApiRequest) -> dict[str, object]:
        try:
            result = components.execute_tool(
                request.tool,
                arguments=request.arguments,
                context=RuntimeContext(
                    session_id=request.session_id,
                    granted_permissions=frozenset(request.granted_permissions),
                    provider_state=request.provider_state,
                    memory_refs=tuple(request.memory_refs),
                    active_overlays=tuple(request.active_overlays),
                    device_state=request.device_state,
                    execution_metadata=request.execution_metadata,
                    safe_mode=request.safe_mode,
                ),
                timeout_seconds=request.timeout_seconds,
                max_retries=request.max_retries,
            )
        except KeyError as exc:
            raise_api_error(404, "NotFound", f"Tool '{request.tool}' is not available in the current mode")
        if result.status != "completed":
            code = result.error.code if result.error else "ExecutionFailed"
            raise_api_error(
                status_code_for_failure(code),
                code,
                result.error.message if result.error else "Tool execution failed.",
                details={
                    **(result.error.details if result.error else {}),
                    "execution_id": result.execution_id,
                    "tool": result.tool_name,
                    "attempts": result.attempts,
                    "duration_ms": result.duration_ms,
                },
            )
        return ToolExecutionApiResponse(
            execution_id=result.execution_id,
            tool_name=result.tool_name,
            status=result.status,
            output=result.output,
            attempts=result.attempts,
            duration_ms=result.duration_ms,
        ).model_dump(mode="json")

    @app.get("/api/git/status")
    async def git_status() -> dict[str, object]:
        return git_service.status()

    @app.post("/api/git/backup")
    async def git_backup(request: GitBackupRequest) -> dict[str, object]:
        if request.push and not settings.allow_git_push:
            raise_api_error(403, "PermissionDenied", "Push is disabled by configuration")
        try:
            return git_service.backup(request.message, push=request.push)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/git/policy-commit")
    async def git_policy_commit(request: Request, payload: dict[str, object]) -> dict[str, object]:
        require_runtime_mutation(request)
        files = payload.get("files")
        if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
            raise_api_error(400, "ValidationFailure", "files must be an explicit string list")
        from mordecai.git_policy import GitWriteContext
        context = GitWriteContext(
            actor_id=str(payload.get("actor_id") or "local"),
            task_id=str(payload.get("task_id") or ""),
            session_id=str(payload.get("session_id") or ""),
            expected_head=str(payload.get("expected_head") or ""),
        )
        try:
            return app.state.git_policy.staged_commit(
                context,
                [str(item) for item in files],
                str(payload.get("message") or ""),
                allow_push=payload.get("push") is True and settings.allow_git_push,
            )
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/improvement/propose")
    async def improvement_propose(request: ImprovementRequest) -> dict[str, object]:
        try:
            candidate = improvement_manager.create_candidate(request)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return candidate.model_dump(mode="json")

    @app.get("/api/improvement/candidates")
    async def improvement_candidates() -> list[dict[str, object]]:
        return [candidate.model_dump(mode="json") for candidate in improvement_manager.list_candidates()]

    @app.get("/api/improvement/candidates/{candidate_id}/test-output")
    async def improvement_candidate_test_output(candidate_id: str) -> dict[str, object]:
        try:
            return improvement_manager.get_candidate_test_output(candidate_id)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/improvement/backups")
    async def improvement_backups() -> list[dict[str, object]]:
        return [backup.model_dump(mode="json") for backup in improvement_manager.list_backups()]

    @app.post("/api/improvement/apply/{candidate_id}")
    async def improvement_apply(candidate_id: str) -> dict[str, object]:
        try:
            candidate = improvement_manager.apply_candidate(candidate_id)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return candidate.model_dump(mode="json")

    @app.post("/api/improvement/rollback/{candidate_id}")
    async def improvement_rollback(candidate_id: str) -> dict[str, object]:
        try:
            candidate = improvement_manager.rollback_candidate(candidate_id)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)
        return candidate.model_dump(mode="json")

    @app.post("/api/android/action")
    async def android_action(request: AndroidActionRequest) -> dict[str, object]:
        try:
            return android.perform(request.action, request.arguments)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/android/mode-b/state")
    async def mode_b_state() -> dict[str, object]:
        """Query recovery-layer Mode B initialization state."""
        try:
            return android.get_mode_b_state()
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.post("/api/android/mode-b/action")
    async def mode_b_action(request: AndroidActionRequest) -> dict[str, object]:
        """Execute Mode B rooted shell actions."""
        try:
            # Ensure action is a Mode B action
            if not request.action.startswith("mode_b_"):
                raise ValueError(f"Use /api/android/action for non-Mode-B actions; use 'mode_b_' prefix for Mode B actions")
            return android.perform(request.action, request.arguments)
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    @app.get("/api/android/diagnostics")
    async def android_diagnostics(
        category: str | None = Query(default=None),
        limit: int = Query(default=25, ge=1, le=200),
    ) -> list[dict[str, object]]:
        return [record.model_dump(mode="json") for record in android.list_diagnostics(category=category, limit=limit)]

    @app.post("/api/android/diagnostics/{category}")
    async def android_collect_diagnostic(
        category: str,
        filter_text: str | None = Query(default=None),
        package: str | None = Query(default=None),
        limit: int = Query(default=200, ge=1, le=400),
    ) -> dict[str, object]:
        try:
            return android.collect_diagnostic(category, filter_text=filter_text, package=package, limit=limit).model_dump(mode="json")
        except Exception as exc:  # pragma: no cover - surfaced for API clients
            raise_mapped_exception(exc)

    # -- Advanced engineering subsystem (Phase 1-10; stdlib-only, read-only APIs) --
    @app.get("/api/engineering/catalogue")
    async def engineering_catalogue(
        q: str | None = Query(default=None),
        disposition: str | None = Query(default=None),
        category: str | None = Query(default=None),
        license_status: str | None = Query(default=None),
        android_compatibility: str | None = Query(default=None),
        offline_only: bool = Query(default=False),
        limit: int = Query(default=250, ge=1, le=500),
    ) -> dict[str, object]:
        from mordecai.engineering.catalogue import load_catalogue

        cat = load_catalogue()
        items = cat.search(
            q or "",
            disposition=disposition,
            category=category,
            license_status=license_status,
            android_compatibility=android_compatibility,
            offline_only=offline_only,
            limit=limit,
        )
        return {"count": len(items), "resources": [r.to_dict() for r in items[:limit]]}

    @app.get("/api/engineering/catalogue/validate")
    async def engineering_catalogue_validate() -> dict[str, object]:
        from mordecai.engineering.catalogue import load_and_validate

        cat, errors = load_and_validate()
        return {"resources": len(cat), "valid": not errors, "errors": errors}

    @app.get("/api/engineering/repo/summary")
    async def engineering_repo_summary() -> dict[str, object]:
        from pathlib import Path as _Path

        from mordecai.engineering.repo_intel import build_index

        root = _Path(settings.workspace_dir).resolve()
        cache = _Path(settings.state_dir) / "repo-index.json"
        idx, stats = build_index(root, cache_path=cache)
        return {"stats": stats, "summary": idx.summary()}

    @app.get("/api/engineering/repo/context")
    async def engineering_repo_context(
        task: str = Query(min_length=3),
        budget: int = Query(default=12000, ge=500, le=60000),
        seed: list[str] = Query(default_factory=list),
    ) -> dict[str, object]:
        from pathlib import Path as _Path

        from mordecai.engineering.repo_intel import build_index

        root = _Path(settings.workspace_dir).resolve()
        cache = _Path(settings.state_dir) / "repo-index.json"
        idx, _stats = build_index(root, cache_path=cache)
        packed = idx.select_context(root, task, budget_chars=budget, seed_files=seed or None)
        ranked = idx.ranked_files(seed or None, limit=20)
        for item in packed:
            item.pop("text", None)  # summaries only; full text via CLI --full-text
        return {"task": task, "context": packed, "ranked_files": ranked}

    @app.get("/api/engineering/repo/blast-radius")
    async def engineering_repo_blast_radius(
        file: str = Query(..., min_length=1, max_length=4096),
        max_depth: int = Query(default=3, ge=1, le=20),
        visit_limit: int = Query(default=100, ge=1, le=1000),
    ) -> dict[str, object]:
        idx = runtime.engineering.repo_index
        return idx.blast_radius(file, max_depth=max_depth, visit_limit=visit_limit)

    @app.get("/api/engineering/repo/impact")
    async def engineering_repo_impact(file: str = Query(min_length=1)) -> dict[str, object]:
        from pathlib import Path as _Path

        from mordecai.engineering.repo_intel import build_index

        root = _Path(settings.workspace_dir).resolve()
        target = (_Path(file) if _Path(file).is_absolute() else root / file).resolve()
        if root not in target.parents and target != root:
            raise HTTPException(status_code=400, detail="file escapes workspace")
        rel = target.relative_to(root).as_posix()
        cache = _Path(settings.state_dir) / "repo-index.json"
        idx, _stats = build_index(root, cache_path=cache)
        return {"file": rel, "impact": idx.change_impact([rel]), "tests": idx.tests_for(rel)}

    def parse_advisories(request: dict[str, object]) -> list[AdvisoryRecord]:
        raw_records = request.get("advisories", [])
        if not isinstance(raw_records, list):
            raise HTTPException(status_code=400, detail="advisories must be a list")
        records = []
        for index, raw in enumerate(raw_records):
            try:
                records.append(AdvisoryRecord.model_validate(raw))
            except ValidationError as exc:
                raise HTTPException(status_code=400, detail=f"invalid advisory at index {index}: {exc}") from exc
        return records

    @app.get("/api/android/vulnerability/cve/{cve_id}")
    async def android_vulnerability_cve(cve_id: str, opt_in: bool = False) -> dict[str, object]:
        from mordecai.unlock_intel.vulnerability import PublicAdvisoryLookup

        try:
            return await PublicAdvisoryLookup(proxy).lookup_cve(cve_id, opt_in=opt_in)
        except (PermissionError, RuntimeError, ValueError) as exc:
            raise_mapped_exception(exc)

    @app.post("/api/android/vulnerability/assess")
    async def android_vulnerability_assess(request: dict[str, object]) -> dict[str, object]:
        from mordecai.unlock_intel.models import DeviceProfile
        from mordecai.unlock_intel.vulnerability import VulnerabilityIntelligenceEngine

        try:
            profile = DeviceProfile.model_validate(request.get("device_profile") or {})
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"invalid device profile: {exc}")
        records = parse_advisories(request)
        return VulnerabilityIntelligenceEngine().assess(profile, records).model_dump(mode="json")

    @app.post("/api/approvals/open")
    async def approval_open(request: dict[str, object]) -> dict[str, object]:
        binding_raw = request.get("binding")
        if not isinstance(binding_raw, dict):
            raise HTTPException(status_code=400, detail="binding is required")
        arguments = binding_raw.get("arguments")
        if not isinstance(arguments, dict):
            arguments = {}
        binding = ActionBinding(
            session=str(binding_raw.get("session") or ""),
            device=str(binding_raw.get("device") or ""),
            lease=str(binding_raw.get("lease") or ""),
            tool=str(binding_raw.get("tool") or ""),
            arguments=arguments,
        )
        if not all((binding.session, binding.device, binding.lease, binding.tool)):
            raise HTTPException(status_code=400, detail="session, device, lease and tool are required")
        approval = action_approvals.open(
            str(request.get("task_id") or ""),
            binding,
            str(request.get("title") or "Approval required"),
            str(request.get("detail") or ""),
        )
        return action_approvals.snapshot(approval.id) or {}

    @app.post("/api/approvals/{approval_id}/decide")
    async def approval_decide(approval_id: str, request: dict[str, object]) -> dict[str, object]:
        if action_approvals.decide(approval_id, str(request.get("decision") or "")):
            return action_approvals.snapshot(approval_id) or {"approved": True}
        raise HTTPException(status_code=400, detail="approval not open or decision invalid")

    @app.post("/api/approvals/{approval_id}/consume")
    async def approval_consume(approval_id: str, request: dict[str, object]) -> dict[str, object]:
        binding_raw = request.get("binding")
        if not isinstance(binding_raw, dict):
            raise HTTPException(status_code=400, detail="binding is required")
        arguments = binding_raw.get("arguments")
        if not isinstance(arguments, dict):
            arguments = {}
        binding = ActionBinding(
            session=str(binding_raw.get("session") or ""),
            device=str(binding_raw.get("device") or ""),
            lease=str(binding_raw.get("lease") or ""),
            tool=str(binding_raw.get("tool") or ""),
            arguments=arguments,
        )
        decision = action_approvals.consume(approval_id, binding)
        if decision is None:
            raise HTTPException(status_code=403, detail="approval expired, mismatched or already consumed")
        return {"decision": decision, "consumed": True}

    @app.post("/api/retrieval/search")
    async def retrieval_search(request: dict[str, object]) -> dict[str, object]:
        from mordecai.retrieval import RetrievalDocument, retrieve

        raw_documents = request.get("documents")
        if not isinstance(raw_documents, list):
            raise_api_error(400, "ValidationFailure", "documents must be a list")
        documents: list[RetrievalDocument] = []
        for item in raw_documents:
            if not isinstance(item, dict):
                raise_api_error(400, "ValidationFailure", "each document must be an object")
            applicability = item.get("applicability")
            documents.append(RetrievalDocument(
                document_id=str(item.get("document_id") or ""),
                text=str(item.get("text") or ""),
                scope=tuple(str(value) for value in (item.get("scope") or []) if isinstance(value, str)),
                category=str(item.get("category") or ""),
                applicability=applicability if isinstance(applicability, dict) else {},
                revision=str(item.get("revision") or ""),
                digest=str(item.get("digest") or ""),
                source=str(item.get("source") or ""),
                revoked=item.get("revoked") is True,
                superseded=item.get("superseded") is True,
                verified_operational_source=item.get("verified_operational_source") is True,
            ))
        applicability = request.get("applicability")
        result = retrieve(
            str(request.get("query") or ""),
            documents,
            scope=tuple(str(value) for value in (request.get("scope") or []) if isinstance(value, str)),
            category=str(request.get("category") or "") or None,
            applicability=applicability if isinstance(applicability, dict) else {},
            limit=min(max(int(request.get("limit") or 5), 1), 50),
        )
        return {
            "hits": [hit.__dict__ for hit in result.hits],
            "abstained": result.abstained,
            "reason": result.reason,
            "corpus_generation": result.corpus_generation,
        }

    @app.post("/api/email/normalize")
    async def email_normalize(request: dict[str, object]) -> dict[str, object]:
        from mordecai.email_normalization import normalize_email

        encoded = str(request.get("base64") or "")
        if not encoded:
            raise_api_error(400, "ValidationFailure", "base64 email octets are required")
        try:
            raw = base64.b64decode(encoded, validate=True)
            normalized = normalize_email(raw)
            payload = normalized.__dict__.copy()
            payload["warnings"] = list(normalized.warnings)
            return payload
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/identity/api-keys")
    async def identity_create_api_key(http_request: Request, request: dict[str, object]) -> dict[str, object]:
        require_runtime_mutation(http_request)
        principal_id = str(request.get("principal_id") or "")
        scopes = request.get("scopes")
        if not principal_id or not isinstance(scopes, list) or not all(isinstance(scope, str) for scope in scopes):
            raise_api_error(400, "ValidationFailure", "principal_id and string scopes are required")
        key, secret = app.state.identity_store.create_api_key(
            principal_id,
            tuple(str(scope) for scope in scopes),
            expires_in_seconds=int(request["expires_in_seconds"]) if isinstance(request.get("expires_in_seconds"), int) else None,
        )
        return {
            "key_id": key.key_id,
            "prefix": key.prefix,
            "secret": secret,
            "principal_id": key.principal_id,
            "scopes": list(key.scopes),
            "expires_at": key.expires_at.isoformat() if key.expires_at else None,
            "warning": "Store this secret once. Mordecai stores only its cryptographic hash.",
        }

    @app.post("/api/browser/authorize-target")
    async def browser_authorize_target(request: dict[str, object]) -> dict[str, object]:
        from mordecai.browser_boundary import authorize_browser_target

        allowed_origins = request.get("allowed_origins")
        allowed_files = request.get("allowed_file_paths")
        result = authorize_browser_target(
            str(request.get("url") or ""),
            str(request.get("target_type") or ""),
            [str(value) for value in allowed_origins] if isinstance(allowed_origins, list) else [],
            [str(value) for value in allowed_files] if isinstance(allowed_files, list) else [],
        )
        return {"authorized": result == "allowed", "status": result}

    @app.post("/api/android/apktool/decode")
    async def apktool_decode(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        apk = _Path(str(request.get("apk") or "")).expanduser().resolve()
        output = _Path(str(request.get("output") or "")).expanduser().resolve()
        return apktool_service.decode(apk, output, authorized=request.get("authorized") is True)

    @app.post("/api/android/apktool/build")
    async def apktool_build(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        project = _Path(str(request.get("project") or "")).expanduser().resolve()
        return apktool_service.build(project, authorized=request.get("authorized") is True)

    @app.get("/api/android/apktool/search")
    async def apktool_search(project: str = Query(...), pattern: str = Query(...), offset: int = Query(0, ge=0), count: int = Query(100, ge=0, le=10000)) -> dict[str, object]:
        from pathlib import Path as _Path
        return apktool_service.search(_Path(project).expanduser().resolve(), pattern, offset=offset, count=count)

    @app.post("/api/android/apktool/inspect")
    async def apktool_inspect(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        project = _Path(str(request.get("project") or "")).expanduser().resolve()
        return apktool_service.inspect(project)

    @app.post("/api/android/apktool/method-context")
    async def apktool_method_context(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path

        project, smali_file, signature = request.get("project"), request.get("smali_file"), request.get("signature")
        if not all(isinstance(value, str) and value and "\x00" not in value for value in (project, smali_file, signature)):
            raise HTTPException(status_code=400, detail="project, smali_file and signature are required strings")
        return apktool_service.method_context(_Path(project).expanduser(), smali_file, signature)

    @app.post("/api/android/dipe/report")
    async def android_dipe_report(request: dict[str, object]) -> dict[str, object]:
        from mordecai.unlock_intel.dipe import DeviceIntelligenceEngine
        from mordecai.unlock_intel.models import DeviceProfile

        try:
            profile = DeviceProfile.model_validate(request.get("device_profile") or {})
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"invalid device profile: {exc}")

        advisories = parse_advisories(request)

        apk_analysis = None
        project = str(request.get("apk_project") or "").strip()
        if project:
            from pathlib import Path as _Path
            apk_analysis = apktool_service.inspect(_Path(project).expanduser().resolve())

        return DeviceIntelligenceEngine().build(profile, advisories, apk_analysis).model_dump(mode="json")

    @app.get("/api/android/dipe/report")
    async def android_dipe_live_report() -> dict[str, object]:
        from mordecai.unlock_intel.device_profile import collect_device_profile
        from mordecai.unlock_intel.dipe import DeviceIntelligenceEngine
        profile = collect_device_profile()
        return DeviceIntelligenceEngine().build(profile).model_dump(mode="json")

    @app.get("/api/android/dipe/compatibility/{codename}")
    async def android_dipe_compatibility(codename: str) -> dict[str, object]:
        from mordecai.unlock_intel.capability_profiles import profile_for_codename
        profile = profile_for_codename(codename)
        if profile is None:
            return {"status": "not_cataloged", "codename": codename, "profile": None}
        return {"status": "cataloged_reference", "codename": codename, "profile": profile.model_dump(mode="json")}

    @app.get("/api/resources/leases")
    async def resource_leases_snapshot() -> dict[str, object]:
        return {"leases": resource_leases.snapshot()}

    @app.get("/api/android/root/assessment")
    async def android_root_assessment() -> dict[str, object]:
        """Run a non-destructive complete assessment and return grouped methods."""
        from mordecai.unlock_intel.device_profile import collect_device_profile
        from mordecai.unlock_intel.root_engine import RootDiscoveryEngine

        report = RootDiscoveryEngine().assess(collect_device_profile())
        return report.model_dump(mode="json")

    @app.post("/api/android/root/consent")
    async def android_root_consent(request: dict[str, object]) -> dict[str, object]:
        """Record an individual, expiring root-operation consent only."""
        from datetime import UTC, datetime, timedelta
        from mordecai.unlock_intel.root_engine import RootConsentManager

        operation_id = str(request.get("operation_id") or "").strip()
        option_id = str(request.get("option_id") or "").strip()
        device_fingerprint = str(request.get("device_fingerprint") or "").strip()
        if not operation_id or not option_id or not device_fingerprint:
            raise HTTPException(status_code=400, detail="operation_id, option_id and device_fingerprint are required")

        irreversible = request.get("irreversible") is True
        expires_at = datetime.now(UTC) + timedelta(minutes=10)
        consent = RootConsentManager().request(
            operation_id=operation_id,
            option_id=option_id,
            device_fingerprint=device_fingerprint,
            confirmed=request.get("confirmed") is True,
            irreversible=irreversible,
            second_confirmation=request.get("second_confirmation") is True,
            expires_at=expires_at,
        )
        if consent is None:
            raise HTTPException(status_code=400, detail="explicit consent denied or expired")
        return {"consent": consent, "mutation_performed": False}

    @app.post("/api/android/root/operation")
    async def android_root_operation(request: dict[str, object]) -> dict[str, object]:
        """Fail closed until a verified local mutation backend is enabled."""
        operation_id = str(request.get("operation_id") or "").strip()
        device_fingerprint = str(request.get("device_fingerprint") or "").strip()
        method_id = str(request.get("method_id") or "").strip()
        if not operation_id or not device_fingerprint or not method_id:
            raise HTTPException(status_code=400, detail="operation_id, device_fingerprint and method_id are required")
        authorization = request.get("authorization")
        if not isinstance(authorization, dict):
            authorization = None

        from mordecai.unlock_intel.root_engine import RootOperationCoordinator

        result = RootOperationCoordinator().execute(
            operation_id,
            device_fingerprint,
            method_id,
            authorization,
        )
        return result.model_dump(mode="json")

    @app.post("/api/android/root/recovery/classify")
    async def android_root_recovery(request: dict[str, object]) -> dict[str, object]:
        from mordecai.unlock_intel.root_engine import RootRecoveryEngine

        failure = str(request.get("failure") or "").strip()
        if not failure:
            raise HTTPException(status_code=400, detail="failure is required")
        recovery_available = request.get("recovery_available") is True
        classification = RootRecoveryEngine().classify(failure, recovery_available)
        return {"classification": classification.value, "recovery_available": recovery_available}

    @app.get("/api/android/root/platform-tools")
    async def android_root_platform_tools() -> dict[str, object]:
        from mordecai.unlock_intel.root_operations import RealPlatformToolsAdapter

        adapter = RealPlatformToolsAdapter()
        return {
            "adb_available": bool(adapter.adb_path),
            "adb_path": adapter.adb_path or None,
            "fastboot_available": bool(adapter.fastboot_path),
            "fastboot_path": adapter.fastboot_path or None,
            "connected_fastboot_serials": adapter.fastboot_devices(),
        }

    @app.get("/api/android/root/procedures")
    async def android_root_procedures() -> dict[str, object]:
        from mordecai.unlock_intel.root_operations import default_device_operation_registry

        registry = default_device_operation_registry()
        return {
            "contract": "root-procedure-registry",
            "procedures": [procedure.model_dump(mode="json") for procedure in registry.all()],
            "mutation_adapters_enabled": False,
        }

    @app.post("/api/android/root/artifacts/verify")
    async def android_root_artifact_verify(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.unlock_intel.root_operations import ArtifactVerificationError, FirmwareArtifactVerifier

        artifact = str(request.get("artifact_path") or "").strip()
        expected = str(request.get("sha256") or "").strip().lower()
        if not artifact or len(expected) != 64:
            raise HTTPException(status_code=400, detail="artifact_path and 64-character sha256 are required")
        if not all(char in "0123456789abcdef" for char in expected):
            raise HTTPException(status_code=400, detail="invalid SHA-256")
        staging = (_Path(settings.state_dir) / "root-artifacts").resolve()
        candidate = (_Path(artifact) if _Path(artifact).is_absolute() else staging / artifact).resolve()
        try:
            actual = FirmwareArtifactVerifier(staging).verify_file(candidate, expected, candidate.name)
        except ArtifactVerificationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"verified": True, "sha256": actual, "artifact_name": candidate.name}

    @app.post("/api/android/root/artifacts/acquire")
    async def android_root_artifact_acquire(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.unlock_intel.root_operations import ArtifactVerificationError, FirmwareAcquisitionService

        source_url = str(request.get("source_url") or "").strip()
        artifact_name = str(request.get("artifact_name") or "").strip()
        sha256 = str(request.get("sha256") or "").strip().lower()
        authorized = request.get("authorized") is True
        if not authorized:
            raise HTTPException(status_code=403, detail="Artifact acquisition requires local authorized=true confirmation")
        if not source_url or not artifact_name or len(sha256) != 64:
            raise HTTPException(status_code=400, detail="source_url, artifact_name and 64-character sha256 are required")
        official_hosts = (
            "google.com",
            "android.com",
            "source.android.com",
            "developer.android.com",
            "download.android.com",
            "samsung.com",
            "oneplus.com",
            "xiaomi.com",
            "motorola.com",
        )
        staging = (_Path(settings.state_dir) / "root-artifacts").resolve()
        try:
            result = FirmwareAcquisitionService(staging, official_hosts).acquire(source_url, artifact_name, sha256)
        except ArtifactVerificationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return result

    @app.post("/api/android/root/operation/preflight")
    async def android_root_operation_preflight(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.unlock_intel.root_operations import (
            DeviceOperationPreflight,
            RootOperationContract,
        )

        try:
            contract = RootOperationContract.model_validate(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"invalid operation contract: {exc}")
        actual_fingerprint = str(request.get("actual_device_fingerprint") or "")
        actual_hashes = request.get("actual_artifact_hashes")
        if not isinstance(actual_hashes, list):
            actual_hashes = []
        result = DeviceOperationPreflight().evaluate(
            contract,
            actual_fingerprint,
            None,
            [str(value) for value in actual_hashes],
        )
        return result.model_dump(mode="json")

    @app.get("/api/android/root/options")
    async def android_root_options() -> dict[str, object]:
        """Inventory root-access routes without executing any privilege operation."""
        from mordecai.unlock_intel.device_profile import collect_device_profile
        from mordecai.unlock_intel.research import inventory_root_access_options

        inventory = inventory_root_access_options(collect_device_profile())
        return inventory.model_dump(mode="json")

    @app.post("/api/android/root/confirm")
    async def android_root_confirm(request: dict[str, object]) -> dict[str, object]:
        """Record explicit operator acknowledgment; no mutation is performed."""
        option_id = str(request.get("option_id") or "").strip()
        understood = request.get("understood_risk") is True
        if not option_id:
            raise HTTPException(status_code=400, detail="option_id is required")
        if not understood:
            raise HTTPException(status_code=400, detail="explicit risk confirmation is required")

        from mordecai.unlock_intel.device_profile import collect_device_profile
        from mordecai.unlock_intel.research import inventory_root_access_options

        inventory = inventory_root_access_options(collect_device_profile())
        if not any(option.id == option_id for option in inventory.options):
            raise HTTPException(status_code=404, detail="root option is not available for this device")
        return {
            "confirmed": True,
            "option_id": option_id,
            "mutation_performed": False,
            "mutation_allowed": False,
            "message": "Operator confirmation recorded for research preparation only.",
        }

    @app.get("/api/android/samsung/firmware-reference")
    async def android_samsung_firmware_reference(
        model: str | None = Query(default=None, max_length=32),
        incremental_build: str | None = Query(default=None, max_length=64),
        repository: str | None = Query(default=None, max_length=128),
    ) -> dict[str, object]:
        from mordecai.unlock_intel.samsung_firmware import (
            parse_samsung_fingerprint,
            privileged_surface_reference_for,
        )

        parsed = parse_samsung_fingerprint(model=model, incremental_build=incremental_build)
        if repository:
            surface = privileged_surface_reference_for(repository)
            parsed["privileged_surface_reference"] = surface.model_dump(mode="json") if surface else None
            if surface is None:
                parsed["privileged_surface_status"] = "unknown_or_not_cataloged"
            else:
                parsed["privileged_surface_status"] = "matched_repository"
        return parsed

    @app.get("/api/android/toolchain/environment")
    async def android_toolchain_environment() -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import detect_android_environment

        return asdict(detect_android_environment(_Path(settings.workspace_dir)))

    @app.get("/api/android/toolchain/project")
    async def android_toolchain_project() -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import detect_android_project

        return asdict(detect_android_project(_Path(settings.workspace_dir)))

    @app.post("/api/android/toolchain/gradle")
    async def android_toolchain_gradle(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        import re
        from mordecai.engineering.android_tools import gradle_task

        task = str(request.get("task") or "").strip()
        if not re.fullmatch(r"[:A-Za-z0-9_.-]+", task):
            raise HTTPException(status_code=400, detail="invalid Gradle task")
        timeout = int(request.get("timeout_seconds", 600))
        if timeout < 30 or timeout > 3600:
            raise HTTPException(status_code=400, detail="timeout_seconds must be between 30 and 3600")
        result = gradle_task(_Path(settings.workspace_dir), task, timeout=float(timeout))
        return asdict(result)

    @app.get("/api/android/toolchain/adb/devices")
    async def android_adb_devices() -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import adb_devices

        return asdict(adb_devices(_Path(settings.workspace_dir)))

    @app.post("/api/android/toolchain/adb/install")
    async def android_adb_install(request: dict[str, object]) -> dict[str, object]:
        if request.get("authorized") is not True:
            raise HTTPException(status_code=403, detail="ADB APK install requires authorized=true")
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import adb_install

        result = adb_install(
            _Path(settings.workspace_dir),
            str(request.get("apk_path") or ""),
            str(request.get("serial") or ""),
        )
        return asdict(result)

    @app.post("/api/android/toolchain/adb/launch")
    async def android_adb_launch(request: dict[str, object]) -> dict[str, object]:
        if request.get("authorized") is not True:
            raise HTTPException(status_code=403, detail="ADB launch requires authorized=true")
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import adb_launch

        result = adb_launch(
            _Path(settings.workspace_dir),
            str(request.get("package") or ""),
            str(request.get("serial") or ""),
        )
        return asdict(result)

    @app.post("/api/android/toolchain/adb/logcat")
    async def android_adb_logcat(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import adb_logcat

        lines = int(request.get("lines", 200))
        result = adb_logcat(
            _Path(settings.workspace_dir),
            str(request.get("serial") or ""),
            lines,
            str(request.get("package") or ""),
        )
        return asdict(result)

    @app.post("/api/android/toolchain/apk-inspect")
    async def android_toolchain_apk_inspect(request: dict[str, object]) -> dict[str, object]:
        from pathlib import Path as _Path
        from mordecai.engineering.android_tools import inspect_apk

        apk_path = str(request.get("apk_path") or "").strip()
        if not apk_path:
            raise HTTPException(status_code=400, detail="apk_path is required")
        result = inspect_apk(_Path(settings.workspace_dir), apk_path)
        return asdict(result)

    @app.post("/api/android/apk/build")
    async def android_apk_build(request: dict[str, object]) -> dict[str, object]:
        if request.get("authorized") is not True:
            raise HTTPException(status_code=403, detail="APK build requires authorized=true")
        from pathlib import Path as _Path
        import hashlib
        import re
        from mordecai.engineering.android_tools import gradle_task

        workspace = _Path(settings.workspace_dir).resolve()
        project_dir = str(request.get("project_dir") or "").strip()
        if project_dir:
            project = (_Path(project_dir).resolve() if _Path(project_dir).is_absolute()
                       else (workspace / project_dir).resolve())
            if workspace not in project.parents and project != workspace:
                raise HTTPException(status_code=400, detail="project_dir escapes the workspace")
        else:
            project = workspace
        if not (project / "gradlew").is_file() or not (
                (project / "settings.gradle.kts").is_file() or (project / "settings.gradle").is_file()):
            raise HTTPException(status_code=400, detail="project_dir is not an Android Gradle project")

        task = str(request.get("task") or ":android-shell:assembleDebug").strip()
        if not re.fullmatch(r"^(:[A-Za-z0-9_.-]+)*(assemble|bundle)(Debug|Release)$", task):
            raise HTTPException(status_code=400, detail="task must be an assemble/bundle Debug/Release Gradle task")
        timeout = int(request.get("timeout_seconds", 600))
        if timeout < 30 or timeout > 3600:
            raise HTTPException(status_code=400, detail="timeout_seconds must be between 30 and 3600")

        result = gradle_task(project, task, timeout=float(timeout))
        payload = asdict(result)
        if result.exit_code == 0 and not result.timed_out:
            apk_files = sorted(project.rglob("*.apk"), key=lambda p: p.stat().st_mtime, reverse=True)
            if apk_files:
                apk = apk_files[0]
                payload["apk_path"] = str(apk.relative_to(project) if project in apk.parents else apk)
                payload["apk_sha256"] = hashlib.sha256(apk.read_bytes()).hexdigest()
        return payload

    @app.get("/api/engineering/sandbox/status")
    async def engineering_sandbox_status() -> dict[str, object]:
        from mordecai.engineering.sandbox import isolation_status

        return isolation_status()

    @app.get("/api/engineering/routing/providers")
    async def engineering_routing_providers() -> dict[str, object]:
        from urllib.parse import urlparse as _urlparse

        from mordecai.engineering.routing import (
            ModelRouter, RoutingRequirements, ollama_profile, openai_compatible_profile,
            rule_based_profile,
        )

        profiles = [rule_based_profile(), ollama_profile(model="")]
        base = settings.openai_base_url or ""
        host = (_urlparse(base).hostname or "").lower()
        is_local = host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local")
        if base:
            profiles.append(openai_compatible_profile(
                base_url=base, model=settings.openai_model or "",
                local=is_local, paid=not is_local,
                streaming=True, tool_calling=True))
        router = ModelRouter(profiles)
        try:
            chosen = router.choose(RoutingRequirements(prefer_local=True)).provider
        except LookupError:
            chosen = None
        return {"profiles": [p.to_dict() for p in profiles],
                "default_route_prefer_local": chosen,
                "fallback_order": router.fallback_order(RoutingRequirements(prefer_local=True)),
                "rule": "paid providers are excluded unless allow_paid=True is set explicitly"}

    @app.get("/api/engineering/stop")
    async def engineering_stop_status() -> dict[str, object]:
        return runtime.engineering.engineering_stop_status()

    @app.post("/api/engineering/stop")
    async def engineering_stop(request: dict[str, object]) -> dict[str, object]:
        reason = str(request.get("reason") or "operator stop")
        return runtime.engineering.engineering_stop(reason)

    @app.post("/api/engineering/resume")
    async def engineering_resume() -> dict[str, object]:
        return runtime.engineering.engineering_resume()

    @app.get("/api/engineering/checkpoints/corruptions")
    async def engineering_checkpoint_corruptions() -> dict[str, object]:
        try:
            registry = runtime.engineering.workflow
            records = registry.corruption_records() if hasattr(registry, "corruption_records") else []
            return {"corruptions": records}
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.get("/api/engineering/tasks")
    async def engineering_task_list(status: str | None = Query(default=None)) -> dict[str, object]:
        return {"tasks": runtime.engineering.list_tasks(status=status)}

    @app.post("/api/engineering/tasks")
    async def engineering_task_create(request: dict[str, object]) -> dict[str, object]:
        goal = str(request.get("goal") or "").strip()
        if not goal:
            raise HTTPException(status_code=400, detail="goal is required")
        repair_mode = bool(request.get("repair_mode", False))
        idempotency_key = str(request.get("idempotency_key") or "") or None
        title = str(request.get("title") or "").strip() or None
        branch_name = str(request.get("branch_name") or "").strip() or None
        max_duration_seconds = int(request.get("max_duration_seconds", 300))
        keep_alive = bool(request.get("keep_alive", False))
        agent_session_id = str(request.get("agent_session_id") or "").strip() or None
        from mordecai.engineering.permissions import TaskPermissions
        requested_permissions = TaskPermissions(
            allow_file_writes=bool(request.get("allow_file_writes", False)),
            allow_commands=bool(request.get("allow_commands", False)),
            allow_network=bool(request.get("allow_network", False)),
            allow_git_write=bool(request.get("allow_git_write", False)),
            allow_package_install=bool(request.get("allow_package_install", False)),
            allow_deployment=bool(request.get("allow_deployment", False)),
            allow_paid_models=bool(request.get("allow_paid_models", False)),
        )
        task_id = runtime.engineering.create_task(goal, repair_mode=repair_mode,
            idempotency_key=idempotency_key, title=title, branch_name=branch_name,
            max_duration_seconds=max_duration_seconds, keep_alive=keep_alive,
            agent_session_id=agent_session_id,
            permissions=requested_permissions)
        return {"task_id": task_id, "task": runtime.engineering.get_task(task_id).summary()}

    @app.post("/api/engineering/tasks/{task_id}/fork")
    async def engineering_task_fork(task_id: str, request: dict[str, object]) -> dict[str, object]:
        try:
            goal = str(request.get("goal") or "").strip() or None
            fork_id = runtime.engineering.fork_task(task_id, goal=goal)
            return {"task_id": fork_id, "task": runtime.engineering.get_task(fork_id).summary()}
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/run")
    async def engineering_task_run(task_id: str, request: dict[str, object] | None = None) -> dict[str, object]:
        try:
            allow_paid = bool((request or {}).get("allow_paid", False))
            return await runtime.engineering.run_task(task_id, allow_paid=allow_paid)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.get("/api/engineering/tasks/{task_id}")
    async def engineering_task_status(task_id: str) -> dict[str, object]:
        try:
            task = runtime.engineering.get_task(task_id)
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return task.summary()

    @app.get("/api/engineering/tasks/{task_id}/events")
    async def engineering_task_events(task_id: str) -> dict[str, object]:
        try:
            events = runtime.engineering.get_task_events(task_id)
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return {"task_id": task_id, "events": events}

    @app.post("/api/engineering/tasks/{task_id}/pause")
    async def engineering_task_pause(task_id: str) -> dict[str, object]:
        try:
            return runtime.engineering.pause_task(task_id)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/resume")
    async def engineering_task_resume(task_id: str) -> dict[str, object]:
        try:
            return await runtime.engineering.resume_task(task_id)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.get("/api/engineering/tasks/{task_id}/modifications")
    async def engineering_task_modifications(task_id: str) -> dict[str, object]:
        try:
            return {"task_id": task_id, "modifications": runtime.engineering.get_task_modifications(task_id)}
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/rollback-file")
    async def engineering_task_rollback_file(task_id: str, request: dict[str, object]) -> dict[str, object]:
        file = str(request.get("file") or request.get("path") or "").strip()
        if not file:
            raise HTTPException(status_code=400, detail="file is required")
        try:
            return runtime.engineering.rollback_file(task_id, file)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/rollback")
    async def engineering_task_rollback(task_id: str) -> dict[str, object]:
        try:
            return runtime.engineering.rollback_task(task_id)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/cancel")
    async def engineering_task_cancel(task_id: str) -> dict[str, object]:
        try:
            return runtime.engineering.cancel_task(task_id)
        except Exception as exc:
            raise_mapped_exception(exc)

    @app.post("/api/engineering/tasks/{task_id}/verify")
    async def engineering_task_verify(task_id: str) -> dict[str, object]:
        try:
            passed = runtime.engineering.verify_task(task_id)
        except Exception as exc:
            raise_mapped_exception(exc)
        return {"task_id": task_id, "passed": passed}

    return app


app = create_app()


def run() -> None:
    settings = get_settings()
    ensure_state_dirs(settings)
    uvicorn.run(app, host=settings.service_host, port=settings.service_port)


if __name__ == "__main__":
    run()