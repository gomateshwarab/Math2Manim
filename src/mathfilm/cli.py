"""Command line: mathfilm run | runs | doctor."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from mathfilm import __version__, harness, llm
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
    sub.add_parser("runs", help="List runs")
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
    return 0 if ok and key else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        request = RunRequest(
            prompt=args.prompt, render=args.render, quality=args.quality,
            max_repairs=args.max_repairs, offline=args.offline,
        )
        print(json.dumps(harness.run(request).model_dump(), indent=2))
        return 0
    if args.command == "runs":
        for manifest in sorted(Path("runs").glob("*/manifest.json")):
            data = json.loads(manifest.read_text())
            print(f"{data['run_id']}\t{data['status']}\t{data['prompt'][:60]}")
        return 0
    return doctor()


if __name__ == "__main__":
    raise SystemExit(main())
