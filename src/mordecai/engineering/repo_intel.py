"""Compatibility shim. Canonical module: mordecai.engineering.repository.repo_intel.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.repository import repo_intel as _canonical

_sys.modules[__name__] = _canonical
