"""Compatibility shim. Canonical module: mordecai.engineering.workers.remote_client.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.workers import remote_client as _canonical

_sys.modules[__name__] = _canonical
