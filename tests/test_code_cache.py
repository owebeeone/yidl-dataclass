"""Run with fresh interpreters so memory hits cannot mask disk failures."""

import os
from pathlib import Path
import subprocess
import sys

WORKER = """
from yidl_dataclass import dataclass, generated_source
from yidl_dataclass.dataclass import _default_cache
import sys
mode = sys.argv[1]
@dataclass(order=mode == "changed")
class Record:
    name: str = mode

assert Record().name == mode
assert "class Record" in generated_source(Record)
assert ("__lt__" in vars(Record)) == (mode == "changed")
cache = _default_cache().cache
if mode == "off":
    assert cache is None
elif mode == "blocked":
    assert cache.statistics.bypasses == 1
elif mode == "warm":
    assert cache.statistics.hits == 1
else:
    assert cache.statistics.misses == 1
"""


def test_default_cache_and_fallback(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    env.pop("YIDL_DATACLASS_CACHE", None)
    root = tmp_path.resolve()
    for mode in ("cold", "warm", "changed", "blocked", "off"):
        directory = root / ("ok" if mode in ("cold", "warm", "changed") else mode)
        if mode == "blocked":
            directory.touch()
        if mode == "off":
            env["YIDL_DATACLASS_CACHE"] = "off"
        env["YIDL_DATACLASS_CACHE_DIR"] = str(directory)
        subprocess.run([sys.executable, "-c", WORKER, mode], env=env, check=True)
    assert not (root / "off").exists()
