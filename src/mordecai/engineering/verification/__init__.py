"""Verification package.

Delegates attribute access to the canonical implementation in
``mordecai.engineering.verification.verification`` so legacy imports of
``mordecai.engineering.verification`` keep working unchanged.
"""

from mordecai.engineering.verification import verification as _canonical


def __getattr__(name: str):
    return getattr(_canonical, name)


def __dir__():
    return sorted(set(globals()) | set(dir(_canonical)))
