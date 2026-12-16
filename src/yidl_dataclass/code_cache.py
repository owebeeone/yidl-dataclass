"""Optional generated code reuse. Live declarations never enter the cache."""

import hashlib
from importlib.machinery import EXTENSION_SUFFIXES
from importlib.util import find_spec
import json
import os
from pathlib import Path

_ENABLED = os.getenv("YIDL_DATACLASS_CACHE", "on").strip().lower() in {
    "1",
    "yes",
    "true",
    "on",
}
_DIRECTORY = os.getenv("YIDL_DATACLASS_CACHE_DIR")


def _inventory(packages):
    files = {}
    for name in packages:
        spec = find_spec(name)
        roots = tuple(spec.submodule_search_locations or ()) if spec else ()
        if len(roots) != 1:
            raise ValueError("ambiguous generator package")
        root = Path(roots[0])
        if not (root / "__init__.py").is_file():
            raise ValueError("generator source unavailable")
        for path in root.rglob("*"):
            if path.suffix in {".py", ".yidl"} or path.name.endswith(
                tuple(EXTENSION_SUFFIXES)
            ):
                files[f"{name}/{path.relative_to(root).as_posix()}"] = path
        if name == "astichi":
            for parent in root.parents:
                native = parent / "native_engine"
                if (native / "Cargo.toml").is_file():
                    for path in native.glob("_astichi_native_engine*"):
                        if path.name.endswith(tuple(EXTENSION_SUFFIXES)):
                            files[f"astichi/native/{path.name}"] = path
                    break
    native = find_spec("_astichi_native_engine")
    if native:
        if not native.origin:
            raise ValueError("unknown native engine")
        files["astichi/installed-native"] = Path(native.origin)
    return files


def _value(value):
    if type(value) in (str, int, bool, type(None)):
        return value
    if type(value) is tuple:
        return tuple(map(_value, value))
    raise TypeError("unsupported generation fact")


def model_inputs(container):
    return [
        (
            group.name,
            container.write_order(row),
            type(row).__name__,
            [(key, _value(getattr(row, key))) for key in row.__slots__],
        )
        for group in container.system.collections
        for row in container.records(group)
    ]


class GenerationCache:
    """One instance per generator package, shared across its declarations."""

    def __init__(self, package):
        self.package = package
        self.cache = None
        if not _ENABLED:
            return
        try:
            import yidl_cache as api
        except ImportError:
            return
        try:
            root = (
                Path(_DIRECTORY)
                if _DIRECTORY is not None
                else Path.home() / ".yidl" / "cache"
            )
            if not root.is_absolute():
                return
            self.policy = api.CacheLocationPolicy(override_root=root)
            packages = dict.fromkeys(("yidl_dataclass", "yidl", "astichi", package))
            self.dependencies = api.DependencyInventory.capture(_inventory(packages))
            self.api = api
            self.cache = api.GeneratedCodeCache(enabled=True)
        except (api.CacheError, OSError, RuntimeError, ValueError, ImportError):
            return

    def get(self, kind, filename, inputs, produce):
        if self.cache is None:
            return produce()
        from astichi.lower_engine import select_effective_lower_engine

        api = self.api
        namespace = f"{self.package}.{kind}"
        engine = select_effective_lower_engine().selected_engine
        try:
            data = json.dumps((engine, inputs()), ensure_ascii=True).encode("ascii")
            request = api.CacheRequest(
                namespace=namespace,
                generator_revision="v1",
                input_digest=hashlib.sha256(data).hexdigest(),
                compilation=api.CompilationContext(filename=filename),
                dependencies=self.dependencies,
            )
            locations = self.policy.locations_for(namespace, api.SourceOrigin(None, ""))
        except (api.CacheError, TypeError, ValueError, OSError):
            return produce()
        # Keep generator exceptions outside configuration fallback.
        return self.cache.get(request, produce, locations=locations).code
