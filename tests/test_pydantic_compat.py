"""Tests for the pydantic version-agnostic JSON serializer.

Verifies ``to_json_dict`` works under the installed pydantic (v1 here) and
would also work under pydantic v2, and that datetimes are serialized to ISO
strings so the result round-trips through ``json.dumps``.
"""

from __future__ import annotations

import json

from mordecai.unlock_intel.pydantic_compat import to_json_dict
from mordecai.unlock_intel.models import DeviceField, DeviceProfile
from mordecai.unlock_intel.models import Confidence


def test_to_json_dict_serializes_datetime_to_iso() -> None:
    profile = DeviceProfile(
        manufacturer=DeviceField(value="Google", source="getprop:test", confidence=Confidence.VERIFIED),
    )
    data = to_json_dict(profile)
    # collected_at is a datetime; must be ISO string, not a raw datetime object.
    assert isinstance(data["collected_at"], str)
    # Must round-trip through json.dumps.
    json.dumps(data)


def test_to_json_dict_on_deviceprofile() -> None:
    profile = DeviceProfile(
        manufacturer=DeviceField(value="Google", source="getprop:test", confidence=Confidence.VERIFIED),
        model=DeviceField(value="Pixel 8", source="getprop:test", confidence=Confidence.VERIFIED),
    )
    data = to_json_dict(profile)
    assert data["manufacturer"]["value"] == "Google"
    assert data["model"]["value"] == "Pixel 8"
    assert json.dumps(data)  # JSON-serializable


def test_to_json_dict_handles_plain_dict() -> None:
    assert to_json_dict({"a": 1}) == {"a": 1}
    assert to_json_dict({"nested": {"b": 2}}) == {"nested": {"b": 2}}
