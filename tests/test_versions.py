"""Every place that writes the version of aisignoff agrees with pyproject.toml (scripts/set_version.py writes them)."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "set_version.py"


def test_every_place_has_the_version_of_pyproject_toml():
    spec = importlib.util.spec_from_file_location("set_version", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.problems(module.current()) == [], "run: python scripts/set_version.py <version>"
