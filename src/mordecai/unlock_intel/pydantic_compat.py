"""Pydantic version-agnostic JSON serialization.

Mordecai targets pydantic v2 (``model_dump(mode="json")``), but the runtime
may ship pydantic v1 (``.dict()``). This helper serializes a model to a
JSON-safe dict under either version and converts datetimes to ISO strings so
the result can be passed to ``json.dumps`` without raising.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any


def to_json_dict(model: Any) -> dict[str, Any]:
    """Serialize a pydantic model to a JSON-safe dict (pydantic v1 or v2)."""
    if hasattr(model, "model_dump"):
        data = model.model_dump(mode="json")
    elif hasattr(model, "dict"):
        data = model.dict()
    else:
        data = dict(model)
    return _jsonize(data)


def _jsonize(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _jsonize(val) for key, val in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_jsonize(val) for val in value]
    return value
