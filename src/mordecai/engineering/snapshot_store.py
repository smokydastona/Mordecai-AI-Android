"""Compatibility shim. Canonical module: mordecai.engineering.persistence.snapshot_store.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.persistence import snapshot_store as _canonical

_sys.modules[__name__] = _canonical
