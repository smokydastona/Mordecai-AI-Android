"""Compatibility shim. Canonical module: mordecai.engineering.apk.android_tools.

The real module object replaces this one in sys.modules, so imports and
monkeypatching through the legacy flat path keep working.
"""

import sys as _sys

from mordecai.engineering.apk import android_tools as _canonical

_sys.modules[__name__] = _canonical
