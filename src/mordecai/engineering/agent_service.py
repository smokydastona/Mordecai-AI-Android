"""Compatibility shim. Canonical module: mordecai.engineering.coding.agent_service.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.coding import agent_service as _canonical

_sys.modules[__name__] = _canonical
