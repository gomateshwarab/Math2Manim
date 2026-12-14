"""Command line: mathfilm run | runs | doctor."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from mathfilm import __version__, companions, harness, llm
from mathfilm.models import RunRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mathfilm")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Make one film")
    run.add_argument("prompt")
    run.add_argument("--render", action="store_true")
    run.add_argument("-q", "--quality", default="l", choices=list("lmhpk"))
    run.add_argument("--max-repairs", type=int, default=2)
    run.add_argument("--offline", action="store_true")
    run.add_argument("--no-lean", action="store_true",
                     help="Do not write the Lean companion file")
    sub.add_parser("runs", help="List runs")
    lean = sub.add_parser("lean", help="Check the Lean companion of an earlier run again")
    lean.add_argument("run_dir", type=Path)
    sub.add_parser("doctor", help="Check tools and key")
    return parser


def doctor() -> int:
    ok = True
    for tool in ("manim", "ffmpeg", "latex"):
        found = shutil.which(tool)
        print(f"{tool:8} {'ok' if found else 'MISSING'}")
        ok = ok and bool(found)
    key = bool(llm.api_key())
    print(f"api key  {'set' if key else 'MISSING'} (GEMINI_API_KEY)")  # never print the key
    print(f"model    {llm.DEFAULT_MODEL}")
    project = companions.lean_project()
    lake = shutil.which("lake")
    if project is None:
        print(f"lean     static check only ({companions.LEAN_PROJECT_VAR} not set)")
    else:
        toolchain = (project / "lean-toolchain").is_file()
        print(f"lean     project {project}: lean-toolchain {'ok' if toolchain else 'MISSING'}, "
              f"lake {'ok' if lake else 'MISSING'}")
    return 0 if ok and key else 1


def lean_again(run_dir: Path) -> int:
    """Check an earlier run's Companion.lean again, for example after installing Lean."""
    companion = companions.select(["lean"])[0]
    if not (run_dir / companion.artifact).is_file():
        print(f"no {companion.artifact} in {run_dir}")
        return 1
    failures, build = companions.check(companion, run_dir)
    print(json.dumps({"failures": failures, "build": build}, indent=2))
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        request = RunRequest(
            prompt=args.prompt, render=args.render, quality=args.quality,
            max_repairs=args.max_repairs, offline=args.offline,
            companions=[] if args.no_lean else ["lean"],
        )
        print(json.dumps(harness.run(request).model_dump(), indent=2))
        return 0
    if args.command == "runs":
        for manifest in sorted(Path("runs").glob("*/manifest.json")):
            data = json.loads(manifest.read_text())
            lean = data.get("companions", {}).get("lean", {}).get("status", "-")
            print(f"{data['run_id']}\t{data['status']}\tlean:{lean}\t{data['prompt'][:60]}")
        return 0
    if args.command == "lean":
        return lean_again(args.run_dir)
    return doctor()


if __name__ == "__main__":
    raise SystemExit(main())
