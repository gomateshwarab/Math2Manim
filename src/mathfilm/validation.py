"""Static checks on a generated scene before Manim runs it.

These checks catch common faults. They are NOT a security sandbox.
"""

from __future__ import annotations

import ast

BLOCKED_IMPORTS = {"os", "subprocess", "socket", "shutil", "requests", "urllib", "sys"}
BLOCKED_CALLS = {"eval", "exec", "open", "__import__", "compile"}


def scene_classes(tree: ast.Module) -> list[str]:
    found = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                if isinstance(base, ast.Name) and base.id.endswith("Scene"):
                    found.append(node.name)
                    break
    return found


def validate_scene(source: str) -> tuple[list[str], str | None]:
    """Return (failures, scene_class_name)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"syntax error: {exc}"], None

    failures: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in BLOCKED_IMPORTS:
                    failures.append(f"blocked import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in BLOCKED_IMPORTS:
                failures.append(f"blocked import {node.module}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in BLOCKED_CALLS:
                failures.append(f"blocked call {node.func.id}()")

    if "self.camera.animate" in source.replace(" ", ""):
        failures.append("do not animate self.camera; use move_camera()")

    classes = scene_classes(tree)
    if len(classes) != 1:
        failures.append(f"expected exactly one Scene class, found {len(classes)}")
    return failures, classes[0] if len(classes) == 1 else None
