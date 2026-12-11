import json

from mathfilm import harness, llm
from mathfilm.models import RunRequest
from mathfilm.stages import STAGES, load_charter
from mathfilm.validation import validate_scene


def test_offline_run_writes_full_bundle(tmp_path):
    manifest = harness.run(RunRequest(prompt="Why is a^2+b^2=c^2?", offline=True), tmp_path)
    run_dir = tmp_path / manifest.run_id
    assert manifest.status == "completed"
    assert manifest.scene_name == "OfflineScene"
    for stage in STAGES:
        assert (run_dir / stage.artifact).is_file()
    assert json.loads((run_dir / "validation.json").read_text())["passed"] is True


def test_every_charter_exists():
    for stage in STAGES:
        assert "OUTPUT" in load_charter(stage)


def test_validation_blocks_dangerous_code():
    bad = "import os\nfrom manim import *\nclass A(Scene):\n    def construct(self):\n        eval('1')\n"
    failures, _ = validate_scene(bad)
    assert any("os" in f for f in failures)
    assert any("eval" in f for f in failures)


def test_validation_needs_one_scene():
    failures, name = validate_scene("from manim import *\n")
    assert name is None and failures


def test_extract_json_and_python():
    reply = 'Notes\n```json\n{"a": 1}\n```\n```python\nprint(1)\n```'
    assert llm.extract_json(reply) == {"a": 1}
    assert llm.extract_python(reply) == "print(1)\n"


def test_complete_needs_gemini_key(monkeypatch):
    for var in llm.KEY_VARS:
        monkeypatch.delenv(var, raising=False)
    try:
        llm.complete("system", "user")
    except llm.LLMError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("complete() ran without a key")


def test_complete_sends_system_and_user_to_gemini(monkeypatch):
    """Fake the google-genai client: no network, no real key."""
    from google import genai
    from google.genai import types

    seen = {}

    class FakeModels:
        def generate_content(self, model, contents, config):
            seen.update(model=model, contents=contents, config=config)
            return types.GenerateContentResponse(candidates=[types.Candidate(
                content=types.Content(role="model", parts=[
                    types.Part(text="hidden reasoning", thought=True),
                    types.Part(text='```json\n{"ok": true}\n```'),
                ]))])

    class FakeClient:
        def __init__(self, api_key):
            seen["key_given"] = bool(api_key)
            self.models = FakeModels()

        def close(self):
            pass

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(genai, "Client", FakeClient)
    text = llm.complete("SYSTEM", "USER", model="gemini-test")
    assert llm.extract_json(text) == {"ok": True}
    assert "hidden reasoning" not in text
    assert seen["model"] == "gemini-test" and seen["contents"] == "USER"
    assert seen["config"].system_instruction == "SYSTEM" and seen["key_given"]
