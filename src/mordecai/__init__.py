"""Mordecai package.

Pydantic v1/v2 compatibility layer.

The Mordecai codebase targets the pydantic v2 API (``BaseModel.model_dump``,
``BaseModel.model_validate``, ``model_dump_json``, ...). On interpreters that
ship pydantic v1 (Android/Termux with pydantic 1.x), this module backports the
v2 API onto :class:`pydantic.BaseModel` so the rest of the codebase needs no
version-specific branching. The shim is a no-op on pydantic v2.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"

try:  # pydantic is a hard dependency of the mordecai package
    from datetime import datetime
    import json
    from uuid import UUID

    from pydantic import BaseModel

    _HAS_PYDANTIC_V2 = hasattr(BaseModel, "model_dump")

    if not _HAS_PYDANTIC_V2:
        # ------------------------------------------------------------------
        # pydantic v1 backport: expose the v2 API on v1 BaseModel instances.
        # ------------------------------------------------------------------
        def _model_dump(self, **kwargs):  # type: ignore[no-redef]
            mode = kwargs.pop("mode", None)
            data = self.dict(**kwargs)
            if mode == "json":
                return _to_json_compatible(data)
            return data

        def _model_dump_json(self, **kwargs):  # type: ignore[no-redef]
            kwargs.pop("mode", None)
            return json.dumps(self.dict(**kwargs))

        def _model_validate(cls, obj):  # type: ignore[no-redef]
            return cls.parse_obj(obj)

        def _model_copy(self, **kwargs):  # type: ignore[no-redef]
            deep = kwargs.pop("deep", False)
            return self.copy(deep=deep)

        def _model_validate_json(cls, json_str):  # type: ignore[no-redef]
            return cls.parse_obj(json.loads(json_str))

        def _to_json_compatible(obj):  # type: ignore[no-redef]
            """Recursively convert pydantic v1 output to JSON-native types.

            v1's ``.dict()`` returns ``datetime``/``UUID`` objects, which are
            not JSON-serializable. The v2 ``mode="json"`` converts them to
            strings; replicate that here.
            """
            if isinstance(obj, dict):
                return {key: _to_json_compatible(value) for key, value in obj.items()}
            if isinstance(obj, list):
                return [_to_json_compatible(item) for item in obj]
            if isinstance(obj, tuple):
                return tuple(_to_json_compatible(item) for item in obj)
            if isinstance(obj, datetime):
                return obj.isoformat()
            if isinstance(obj, UUID):
                return str(obj)
            return obj

        BaseModel.model_dump = _model_dump  # type: ignore[attr-defined]
        BaseModel.model_dump_json = _model_dump_json  # type: ignore[attr-defined]
        BaseModel.model_copy = _model_copy  # type: ignore[attr-defined]
        BaseModel.model_validate = classmethod(_model_validate)  # type: ignore[attr-defined]
        BaseModel.model_validate_json = classmethod(_model_validate_json)  # type: ignore[attr-defined]

except Exception:  # pragma: no cover - pydantic must be installed for the package to work
    pass
