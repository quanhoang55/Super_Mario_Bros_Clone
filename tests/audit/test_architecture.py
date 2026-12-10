"""AST architectural compliance tests enforcing Clean Architecture boundaries."""

from __future__ import annotations

import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "source"
CORE_ROOT = SOURCE_ROOT / "core"
RULES_ROOT = CORE_ROOT / "rules"


def _iter_py_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.py"))


def test_core_has_zero_pygame_imports() -> None:
    offenders: list[str] = []
    for path in _iter_py_files(CORE_ROOT):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "pygame" or alias.name.startswith("pygame."):
                        offenders.append(f"{path}:{node.lineno}")
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and (node.module == "pygame" or node.module.startswith("pygame."))
            ):
                offenders.append(f"{path}:{node.lineno}")
    assert offenders == [], f"Forbidden pygame imports in source/core: {offenders}"


def test_core_has_unidirectional_dependencies() -> None:
    offenders: list[str] = []
    for path in _iter_py_files(CORE_ROOT):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(("source.infra", "source.app")):
                        offenders.append(f"{path}:{node.lineno}:{alias.name}")
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith(("source.infra", "source.app"))
            ):
                offenders.append(f"{path}:{node.lineno}:{node.module}")
    assert offenders == [], f"source/core must not import infra or app: {offenders}"


def test_rules_has_zero_isinstance_or_type_branching() -> None:
    offenders: list[str] = []
    for path in _iter_py_files(RULES_ROOT):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("isinstance", "type")
            ):
                offenders.append(f"{path.name}:{node.lineno}:{node.func.id}")
    assert offenders == [], f"Forbidden isinstance/type calls in source/core/rules: {offenders}"


def test_source_has_no_empty_except_pass_blocks() -> None:
    offenders: list[str] = []
    for path in _iter_py_files(SOURCE_ROOT):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ExceptHandler)
                and len(node.body) == 1
                and isinstance(node.body[0], ast.Pass)
            ):
                offenders.append(f"{path}:{node.lineno}")
    assert offenders == [], f"Empty except: pass blocks found: {offenders}"
