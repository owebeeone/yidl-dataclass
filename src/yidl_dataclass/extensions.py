"""Experimental seam for downstream YIDL concepts sharing the Dataclass planner."""

from .dataclass import _compose
from .dataclass_definition import DataclassOptions, StorageField
from .provider_plan import plan_initialization
from .stdlib_adapter import annotations_for, ensure_supported_runtime

__all__ = [
    "compose_dataclass",
    "StorageField",
    "plan_initialization",
    "annotations_for",
]


def compose_dataclass(extension_factory, /, **options):
    """Return a fresh extension per declaration, sharing normal option checks."""
    ensure_supported_runtime()
    return _compose(None, DataclassOptions(**options), extension_factory)
