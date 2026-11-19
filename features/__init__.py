"""Features layer (M2): pre-registered condition registry + condition library.

Registry: features/registry.yaml (version-locked; sha256 enforced via
features/registry.lock.json and tests/test_registry.py).
Conditions: features/conditions.py (bool day series, warm-up clipped, causal).
Import submodules directly (features.registry / features.conditions / features.indicators);
kept lazy here so `python -m features.registry` runs without re-import warnings.
"""
