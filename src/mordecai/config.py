"""Mordecai settings, compatible with pydantic v1 and v2.

CI and modern hosts install pydantic v2 (with pydantic-settings); the
on-device Android/Termux environment currently ships pydantic 1.10.
Each implementation lives in its own module and this dispatcher
re-exports the shared public API: Settings, get_settings,
ensure_state_dirs.
"""

from pydantic.version import VERSION as _PYDANTIC_VERSION

if _PYDANTIC_VERSION.startswith("1."):
    from mordecai._config_pydantic_v1 import (  # noqa: F401
        Settings,
        ensure_state_dirs,
        get_settings,
    )
else:
    from mordecai._config_pydantic_v2 import (  # noqa: F401
        Settings,
        ensure_state_dirs,
        get_settings,
    )

__all__ = ["Settings", "get_settings", "ensure_state_dirs"]
