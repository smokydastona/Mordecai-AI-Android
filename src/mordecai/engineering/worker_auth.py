"""Compatibility shim. Canonical module: mordecai.engineering.security.worker_auth.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.security import worker_auth as _canonical

_sys.modules[__name__] = _canonical
