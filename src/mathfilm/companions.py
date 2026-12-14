"""Companion outputs of a run. A companion does not change the film; it checks it.

The ``lean`` companion writes ``Companion.lean``: a Lean 4 + Mathlib file that proves the
claims of the math director's dossier and checks the numbers that the film shows.

Every Lean file gets a static check (no ``sorry``, ``admit``, ``axiom``, ``native_decide``,
only ``import Mathlib``). When ``MATHFILM_LEAN_PROJECT`` names a Lake project that requires
Mathlib, the file is also checked by the Lean kernel with ``lake env lean``, and the
``#print axioms`` output is read: only ``propext``, ``Classical.choice`` and ``Quot.sound``
are accepted. Failures go back to the Lean author for repair. A companion failure is
recorded in the manifest; it never fails the film.

Like ``stages.py``, the harness loops over :data:`COMPANIONS` and knows no names.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

LEAN_PROJECT_VAR = "MATHFILM_LEAN_PROJECT"
LEAN_TIMEOUT_VAR = "MATHFILM_LEAN_TIMEOUT"
STANDARD_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})

# Status values written to the manifest.
PASSED = "passed"            # static check passed and the Lean kernel accepted the file
CHECKED = "static_only"      # static check passed; no Lean project, so no kernel check
FAILED = "failed"            # static check or kernel check still failing after repairs


@dataclass(frozen=True)
class Companion:
    name: str
    charter: str                         # file in agents/
    notes: str                           # JSON file with the claim map
    artifact: str                        # the companion file itself
    fences: tuple[str, ...]              # code fence tags to extract
    static_check: Callable[[str], list[str]]
    build: Callable[[Path, str], dict] | None = None


# --------------------------------------------------------------------------- #
# Lean static check                                                           #
# --------------------------------------------------------------------------- #

def strip_lean_comments(source: str) -> str:
    """Lean source without ``--`` line comments, nested ``/- -/`` blocks and strings."""
    out: list[str] = []
    i, depth, n = 0, 0, len(source)
    while i < n:
        two = source[i:i + 2]
        if depth:
            if two == "/-":
                depth, i = depth + 1, i + 2
            elif two == "-/":
                depth, i = depth - 1, i + 2
            else:
                i += 1
        elif two == "/-":
            depth, i = 1, i + 2
        elif two == "--":
            j = source.find("\n", i)
            i = n if j == -1 else j
        elif source[i] == '"':
            j = i + 1
            while j < n and source[j] != '"':
                j += 2 if source[j] == "\\" else 1
            out.append('""')
            i = j + 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


_LEAN_FORBIDDEN: tuple[tuple[str, str], ...] = (
    (r"\bsorry\b", "uses sorry"),
    (r"\badmit\b", "uses admit"),
    (r"^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*axiom\b",
     "declares a new axiom"),
    (r"\bnative_decide\b", "uses native_decide (trusts compiled code)"),
    (r"\bunsafe\b", "uses unsafe"),
    (r"@\[\s*(?:extern|implemented_by)\b", "uses @[extern] or @[implemented_by]"),
)


def check_lean_source(source: str) -> list[str]:
    """Faults that make a Lean file unfit, found before Lean runs."""
    code = strip_lean_comments(source)
    problems: list[str] = []
    imports = re.findall(r"^\s*import\s+(\S+)", code, re.MULTILINE)
    if "Mathlib" not in imports:
        problems.append('the file must start with "import Mathlib"')
    for name in imports:
        if name != "Mathlib" and not name.startswith("Mathlib."):
            problems.append(f"import {name}: only Mathlib may be imported")
    for pattern, problem in _LEAN_FORBIDDEN:
        if re.search(pattern, code, re.MULTILINE):
            problems.append(problem)
    if not re.search(r"^\s*theorem\s", code, re.MULTILINE):
        problems.append("no theorem: state and prove at least one claim of the film")
    if not re.search(r"^\s*#print\s+axioms\s", code, re.MULTILINE):
        problems.append("no #print axioms audit at the end of the file")
    return problems


# --------------------------------------------------------------------------- #
# Lean kernel check                                                           #
# --------------------------------------------------------------------------- #

def lean_project() -> Path | None:
    value = os.environ.get(LEAN_PROJECT_VAR)
    return Path(value).expanduser() if value else None


def lean_timeout() -> int:
    return int(os.environ.get(LEAN_TIMEOUT_VAR, "900"))


_AXIOM_LINE = re.compile(r"'([^']+)' depends on axioms: \[([^\]]*)\]")


def audit_axioms(output: str) -> tuple[dict[str, list[str]], list[str]]:
    """Read ``#print axioms`` output. Return (axioms per theorem, problems)."""
    axioms: dict[str, list[str]] = {}
    problems: list[str] = []
    for name, listed in _AXIOM_LINE.findall(output):
        used = [a.strip() for a in listed.split(",") if a.strip()]
        axioms[name] = used
        extra = sorted(set(used) - STANDARD_AXIOMS)
        if extra:
            problems.append(f"{name} depends on non-standard axioms: {', '.join(extra)}")
    for name in re.findall(r"'([^']+)' does not depend on any axioms", output):
        axioms[name] = []
    return axioms, problems


def build_lean(run_dir: Path, artifact: str) -> dict:
    """Check the file with ``lake env lean`` in the configured Mathlib project."""
    project = lean_project()
    if project is None:
        return {"ran": False, "reason": f"{LEAN_PROJECT_VAR} is not set"}
    if not (project / "lean-toolchain").is_file():
        return {"ran": False, "reason": f"no lean-toolchain file in {project}"}
    lake = shutil.which("lake")
    if not lake:
        return {"ran": False, "reason": "lake not found on PATH (install elan)"}
    try:
        done = subprocess.run(
            [lake, "env", "lean", str((run_dir / artifact).resolve())],
            cwd=project, capture_output=True, text=True, timeout=lean_timeout(),
        )
        output, code = (done.stdout or "") + (done.stderr or ""), done.returncode
    except subprocess.TimeoutExpired:
        output, code = f"lean timed out after {lean_timeout()} s", -1
    (run_dir / "lean_build.log").write_text(output, encoding="utf-8")

    errors = [line for line in output.splitlines() if ": error" in line or line.startswith("error")]
    if code != 0 and not errors:
        errors = [output.strip().splitlines()[-1] if output.strip() else f"lean exit code {code}"]
    if "declaration uses 'sorry'" in output:
        errors.append("Lean reports: declaration uses 'sorry'")
    axioms, axiom_problems = audit_axioms(output)
    return {
        "ran": True,
        "toolchain": (project / "lean-toolchain").read_text(encoding="utf-8").strip(),
        "exit_code": code,
        "log": "lean_build.log",
        "axioms": axioms,
        "errors": errors + axiom_problems,
    }


COMPANIONS: tuple[Companion, ...] = (
    Companion("lean", "lean.md", "07_lean_claims.json", "Companion.lean",
              ("lean", "lean4"), check_lean_source, build_lean),
)

COMPANION_NAMES = tuple(c.name for c in COMPANIONS)


def select(names: list[str] | tuple[str, ...]) -> list[Companion]:
    unknown = set(names) - set(COMPANION_NAMES)
    if unknown:
        raise ValueError(f"unknown companion(s): {', '.join(sorted(unknown))}")
    return [c for c in COMPANIONS if c.name in names]


def check(companion: Companion, run_dir: Path) -> tuple[list[str], dict]:
    """Static check, then the build when one is available. Return (failures, build)."""
    source = (run_dir / companion.artifact).read_text(encoding="utf-8")
    failures = companion.static_check(source)
    build: dict = {"ran": False, "reason": "static check failed"}
    if not failures and companion.build is not None:
        build = companion.build(run_dir, companion.artifact)
        failures = list(build.get("errors", []))
    return failures, build
