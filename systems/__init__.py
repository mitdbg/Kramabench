"""
System module initialization.
This module provides system-level functionality and configurations.
"""
import importlib

from .baseline_example import ExampleBaselineSystem
from .dummy_system import DummySystem

# The baseline packages are imported on demand rather than eagerly. Both reach
# module-scope imports of the [baselines] extra -- systems/dsguru/generator_utils.py
# imports anthropic, together, PyPDF2 and ollama -- so star-importing them here meant
# `from systems import DummySystem` required the whole baselines stack, and DummySystem
# calls no model at all. benchmark/benchmark.py resolves a system with
# getattr(__import__("systems"), name), which this keeps working.
_LAZY_PACKAGES = ("dsguru", "smolagents")

# Note what this costs: `from systems import *` no longer pulls in the baseline names,
# because a star-import does not consult __getattr__. Nothing in the repository does
# that -- benchmark/benchmark.py uses getattr(__import__("systems"), name) and the
# tests import DummySystem by name -- but it is a behaviour change for anyone who does.
__all__ = ["ExampleBaselineSystem", "DummySystem"]


def __getattr__(name: str):
    unimportable = []
    for package in _LAZY_PACKAGES:
        try:
            module = importlib.import_module(f".{package}", __name__)
        except ImportError as exc:
            # Record it rather than skipping silently: a baseline whose dependencies
            # are missing must not be reported as a system that does not exist.
            unimportable.append(f"systems.{package} ({exc})")
            continue
        if hasattr(module, name):
            return getattr(module, name)
    if unimportable:
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}, and these baseline "
            f"packages could not be imported, so it may be defined in one of them: "
            f"{'; '.join(unimportable)}. The baseline systems need: pip install \".[baselines]\""
        )
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    names = sorted(set(globals()) | {"ExampleBaselineSystem", "DummySystem"})
    for package in _LAZY_PACKAGES:
        try:
            module = importlib.import_module(f".{package}", __name__)
        except ImportError:
            continue
        names.extend(n for n in dir(module) if not n.startswith("_"))
    return sorted(set(names))
