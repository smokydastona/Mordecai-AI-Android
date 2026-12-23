# Root Cause Analysis

Source revision: `71e0a01677dbb0004d574c67fa0a328c651ca6ca`

## AUD-CONFIG-001

1. Immediate cause: pydantic v1 left `system_prompt_path` unset and ignored environment-backed settings.
2. Underlying cause: v1 and v2 configuration implementations drifted.
3. Architectural cause: duplicated version-specific behavior had no shared executable contract.
4. Process cause: tests did not exercise default paths and environment parsing under v1.
5. Correction: use `BaseSettings`, add coding flags, resolve prompt/avatar defaults, and add regression coverage.
6. Prevention: run the same compatibility contract under both supported pydantic generations.
7. Detection: `tests/test_config.py` and architecture composition tests.
8. Contract owner: `src/mordecai/config.py` and version-specific adapters.

## External blockers

The Python and Android failures also expose environment reproducibility gaps, not verified product defects. They must be detected by dependency and SDK preflight rather than converted into false passes.
