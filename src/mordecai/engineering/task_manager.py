"""Compatibility shim. Canonical module: mordecai.engineering.persistence.task_manager.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.persistence import task_manager as _canonical

_sys.modules[__name__] = _canonical
