# Notes for AI coding agents

## Architecture

- `src/mathfilm/stages.py` holds the ordered stage table. The harness loops over it and knows no
  stage names. To add a stage: add one row and one charter in `src/mathfilm/agents/`.
- `src/mathfilm/llm.py` is the only file that talks to a model provider (`complete()`), using the
  Google Gemini API via the `google-genai` SDK. Keep all Gemini-specific code in that file.
- `src/mathfilm/harness.py` writes everything for a run into `runs/<run-id>/` and updates
  `manifest.json` after each stage.
- `src/mathfilm/companions.py` holds the companion table (now: `lean`). A companion runs after the
  scene passes validation and before render. It checks the film; it must never fail the film.
  The harness catches every companion error and records it in `manifest.companions`.
- `src/mathfilm/validation.py` runs before every render. If you add a rule to the composer
  charter, add a matching check here when it can be checked statically.

## Commands

```bash
pip install -e ".[dev,render]"
python -m pytest                       # must stay offline: no network, no API key
mathfilm run "..." --offline --render  # end-to-end rehearsal with the fixed scene
```

## Rules

- Never print, log or commit an API key. `mathfilm doctor` shows only "set" or "MISSING".
- Tests must not call a model. Use `offline=True` or monkeypatch `llm.complete`.
- Keep failed runs; do not delete run folders in code.
- The static check is not a sandbox. Do not describe it as one.
- The Lean static check never accepts `sorry`, `admit`, new axioms or `native_decide`. Do not
  weaken it to make a run pass; a claim that cannot be proved is omitted, not assumed.
- Tests must not need Lean. Monkeypatch `subprocess.run` in `companions` to fake `lake`.
- Generated scenes target Manim Community v0.19 (`ThreeDScene`; move the camera with
  `move_camera()` / `set_camera_orientation()`, never `self.camera.animate`).
