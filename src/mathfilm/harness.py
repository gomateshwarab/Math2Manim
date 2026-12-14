"""Run the stages in order, check the scene, repair it, and render it."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from mathfilm import companions, llm
from mathfilm.models import (
    MANIFEST_FILE, MEDIA_DIR, REQUEST_FILE, SCENE_FILE, VALIDATION_FILE,
    CompanionResult, RunManifest, RunRequest,
)
from mathfilm.offline import OFFLINE_COMPANIONS, OFFLINE_SCENE, offline_artifacts
from mathfilm.stages import STAGES, load_charter, stage_prompt
from mathfilm.validation import validate_scene

COMPOSER = next(s for s in STAGES if s.writes_scene)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path: Path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def new_run_dir(runs_dir: Path, prompt: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")[:40] or "run"
    run_dir = runs_dir / f"{datetime.now():%Y%m%d-%H%M%S}-{slug}"
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir


def run(request: RunRequest, runs_dir: Path = Path("runs")) -> RunManifest:
    run_dir = new_run_dir(runs_dir, request.prompt)
    model = "offline" if request.offline else llm.DEFAULT_MODEL
    manifest = RunManifest(
        run_id=run_dir.name, prompt=request.prompt, model=model,
        offline=request.offline, created_utc=_now(),
    )
    save = lambda: _write_json(run_dir / MANIFEST_FILE, manifest.model_dump())  # noqa: E731
    save()
    _write_json(run_dir / REQUEST_FILE, request.model_dump())
    try:
        if request.offline:
            for name, payload in offline_artifacts(request.prompt).items():
                _write_json(run_dir / name, payload)
            (run_dir / SCENE_FILE).write_text(OFFLINE_SCENE, encoding="utf-8")
            manifest.stages = [s.name for s in STAGES]
        else:
            _run_stages(run_dir, request.prompt, manifest, save)

        failures, scene_name = validate_scene((run_dir / SCENE_FILE).read_text())
        while failures and not request.offline and manifest.repairs < request.max_repairs:
            manifest.repairs += 1
            _repair(run_dir, failures)
            failures, scene_name = validate_scene((run_dir / SCENE_FILE).read_text())
        _write_json(run_dir / VALIDATION_FILE, {"passed": not failures, "errors": failures})
        if failures:
            raise RuntimeError("scene failed validation: " + "; ".join(failures))

        manifest.scene_name = scene_name
        _run_companions(run_dir, request, manifest, save)
        if request.render:
            manifest.video_path = render(run_dir, scene_name, request.quality)
        manifest.status = "completed"
    except Exception as exc:
        manifest.status, manifest.error = "failed", str(exc)
        raise
    finally:
        manifest.completed_utc = _now()
        save()
    return manifest


def _run_stages(run_dir: Path, prompt: str, manifest: RunManifest, save) -> None:
    prior: dict[str, dict] = {}
    for stage in STAGES:
        text = llm.complete(load_charter(stage), stage_prompt(prompt, prior))
        payload = llm.extract_json(text)
        _write_json(run_dir / stage.artifact, payload)
        (run_dir / f"{stage.name}.raw.txt").write_text(text, encoding="utf-8")
        prior[stage.artifact] = payload
        if stage.writes_scene:
            (run_dir / SCENE_FILE).write_text(llm.extract_python(text), encoding="utf-8")
        manifest.stages.append(stage.name)
        save()
        print(f"  [{stage.name:12}] -> {stage.artifact}")


def _repair(run_dir: Path, failures: list[str]) -> None:
    source = (run_dir / SCENE_FILE).read_text()
    text = llm.complete(
        load_charter(COMPOSER),
        "Repair this Manim scene. Keep the class name. Return the JSON object and "
        "the complete file in one ```python block.\n\nFAILURES:\n- "
        + "\n- ".join(failures) + "\n\nFILE:\n" + source,
    )
    (run_dir / SCENE_FILE).write_text(llm.extract_python(text), encoding="utf-8")


def _run_companions(run_dir: Path, request: RunRequest, manifest: RunManifest, save) -> None:
    """Write and check each companion. A companion failure never fails the film."""
    for companion in companions.select(request.companions):
        try:
            result = _run_companion(companion, run_dir, request)
        except Exception as exc:  # recorded in the manifest, the film goes on
            result = CompanionResult(status="failed", artifact=companion.artifact,
                                     notes=companion.notes, error=str(exc))
        manifest.companions[companion.name] = result
        save()
        print(f"  [{companion.name:12}] -> {companion.artifact} ({result.status})")


def _companion_prompt(run_dir: Path, prompt: str) -> str:
    prior = {s.artifact: json.loads((run_dir / s.artifact).read_text()) for s in STAGES}
    scene = (run_dir / SCENE_FILE).read_text(encoding="utf-8")
    return stage_prompt(prompt, prior) + f"\n\n{SCENE_FILE}:\n```python\n{scene}```"


def _write_companion(companion: companions.Companion, run_dir: Path, text: str) -> None:
    (run_dir / companion.artifact).write_text(
        llm.extract_code(text, *companion.fences), encoding="utf-8")
    try:
        _write_json(run_dir / companion.notes, llm.extract_json(text))
    except llm.LLMError:
        pass  # the claim map is useful but optional; the file is what gets checked


def _run_companion(companion: companions.Companion, run_dir: Path,
                   request: RunRequest) -> CompanionResult:
    if request.offline:
        source, notes = OFFLINE_COMPANIONS[companion.name]
        (run_dir / companion.artifact).write_text(source, encoding="utf-8")
        _write_json(run_dir / companion.notes, notes)
    else:
        text = llm.complete(load_charter(companion), _companion_prompt(run_dir, request.prompt))
        (run_dir / f"{companion.name}.raw.txt").write_text(text, encoding="utf-8")
        _write_companion(companion, run_dir, text)

    repairs = 0
    failures, build = companions.check(companion, run_dir)
    while failures and not request.offline and repairs < request.max_repairs:
        repairs += 1
        source = (run_dir / companion.artifact).read_text(encoding="utf-8")
        text = llm.complete(
            load_charter(companion),
            f"Repair this {companion.name} file. Return the JSON object and the complete "
            f"file in one ```{companion.fences[0]} block.\n\nFAILURES:\n- "
            + "\n- ".join(failures) + "\n\nFILE:\n" + source,
        )
        (run_dir / f"{companion.name}.repair{repairs}.raw.txt").write_text(text, encoding="utf-8")
        _write_companion(companion, run_dir, text)
        failures, build = companions.check(companion, run_dir)

    if failures:
        status = companions.FAILED
    elif build.get("ran"):
        status = companions.PASSED
    else:
        status = companions.CHECKED
    return CompanionResult(status=status, artifact=companion.artifact, notes=companion.notes,
                           repairs=repairs, failures=failures, build=build)


def render(run_dir: Path, scene_name: str, quality: str) -> str:
    manim = shutil.which("manim")
    if not manim:
        raise RuntimeError("manim not found; run: pip install -e '.[render]'")
    cmd = [manim, f"-q{quality}", "--media_dir", MEDIA_DIR, SCENE_FILE, scene_name]
    done = subprocess.run(cmd, cwd=run_dir, capture_output=True, text=True, timeout=1800)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout)[-3000:])
    videos = [p for p in sorted((run_dir / MEDIA_DIR).rglob("*.mp4"))
              if "partial_movie_files" not in p.parts]
    if not videos:
        raise RuntimeError("manim wrote no mp4")
    return str(videos[-1])
