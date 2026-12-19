"""Compatibility shim. Canonical module: mordecai.engineering.orchestration.voices.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.orchestration import voices as _canonical

_sys.modules[__name__] = _canonical
