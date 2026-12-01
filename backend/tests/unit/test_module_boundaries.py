"""Modular monolith rule: a module may import another module only through its `public` API."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
MODULES = APP / "modules"


def _violations() -> list[str]:
    found: list[str] = []
    for path in MODULES.rglob("*.py"):
        own = path.relative_to(MODULES).parts[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                parts = name.split(".")
                if parts[:2] != ["app", "modules"] or len(parts) < 3 or parts[2] == own:
                    continue
                if len(parts) >= 4 and parts[3] != "public":
                    found.append(f"{path.relative_to(APP)} imports {name}")
    return found


def _core_violations() -> list[str]:
    found = []
    for folder in ("core", "shared"):
        for path in (APP / folder).rglob("*.py"):
            if "app.modules" in path.read_text(encoding="utf-8"):
                found.append(str(path.relative_to(APP)))
    return found


def test_modules_use_only_public_api_of_other_modules() -> None:
    assert _violations() == []


def test_core_and_shared_do_not_depend_on_modules() -> None:
    assert _core_violations() == []
