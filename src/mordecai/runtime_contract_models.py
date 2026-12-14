from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RuntimeMode(str, Enum):
    STANDARD = "standard"
    FULL = "full"


class RuntimeStatus(str, Enum):
    NOT_INSTALLED = "not_installed"
    INSTALLING = "installing"
    STARTING = "starting"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"


class RuntimeHealth(BaseModel):
    mode: RuntimeMode
    status: RuntimeStatus
    version: str | None = None
    architecture: str
    provider_available: bool = False
    local_inference_available: bool = False
    active_tasks: int = 0
    storage_available_bytes: int = Field(default=0, ge=0)
    issues: list[str] = Field(default_factory=list)


class RuntimeInstallRequest(BaseModel):
    version: str = "stable"
    architecture: str = Field(min_length=1)
    install_models: bool = False
    approved: bool = False


class RuntimeInstallResponse(BaseModel):
    install_id: str
    status: Literal["blocked", "installing", "verifying", "failed"]
    detail: str


class TerminalSessionRequest(BaseModel):
    cwd: str
    shell: str = "/bin/sh"
    columns: int = Field(default=100, ge=20, le=500)
    rows: int = Field(default=30, ge=5, le=300)
    execution_profile: str
    timeout_seconds: int = Field(default=3600, ge=1, le=86400)


class TerminalSessionResponse(BaseModel):
    session_id: str
    status: str
    cwd: str
    shell: str
    execution_profile: str
    created_at: str


class TerminalInputRequest(BaseModel):
    input_b64: str


class TerminalResizeRequest(BaseModel):
    columns: int = Field(ge=20, le=500)
    rows: int = Field(ge=5, le=300)
