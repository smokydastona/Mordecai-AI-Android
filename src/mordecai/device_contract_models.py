from __future__ import annotations

from pydantic import BaseModel, Field


class DeviceIdentity(BaseModel):
    device_id: str
    name: str
    platform: str = "android"


class DevicePairRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)


class DevicePairChallenge(BaseModel):
    status: str = "challenge"
    client_id: str
    challenge: str


class DevicePairResponse(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)
    challenge: str = Field(min_length=1)
    response: str = Field(min_length=1)


class DevicePairApprove(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)


class DevicePairResult(BaseModel):
    status: str
    host_id: str
    token: str | None = None
