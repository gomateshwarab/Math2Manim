"""Lean companion: static check, axiom audit, repair loop, build. No network, no Lean."""

import json
import subprocess

from mathfilm import companions, harness, llm
from mathfilm.models import RunRequest
from mathfilm.offline import OFFLINE_LEAN, OFFLINE_SCENE, offline_artifacts
from mathfilm.stages import STAGES

LEAN = companions.select(["lean"])[0]

GOOD = """import Mathlib

/-! Proves c1. The word sorry in a comment is fine. -/

/-- Claim c1: 2 + 2 = 4. -/
theorem two_add_two : (2 : ℕ) + 2 = 4 := by norm_num

#print axioms two_add_two
"""


def test_offline_lean_file_passes_static_check():
    assert companions.check_lean_source(OFFLINE_LEAN) == []


def test_comments_and_strings_are_ignored():
    assert companions.check_lean_source(GOOD) == []
    src = GOOD.replace("#print", '#eval "sorry admit"\n#print')
    assert companions.check_lean_source(src) == []


def test_static_check_blocks_gaps():
    for bad, word in [
        (GOOD.replace("by norm_num", "by sorry"), "sorry"),
        (GOOD.replace("by norm_num", "by admit"), "admit"),
        (GOOD.replace("by norm_num", "by native_decide"), "native_decide"),
        (GOOD + "\naxiom cheat : False\n", "axiom"),
        (GOOD + "\nprivate axiom cheat : False\n", "axiom"),
        (GOOD.replace("import Mathlib", "import Mathlib\nimport Std"), "only Mathlib"),
        (GOOD.replace("#print axioms two_add_two", ""), "#print axioms"),
    ]:
        problems = companions.check_lean_source(bad)
        assert any(word in p for p in problems), (word, problems)


def test_axiom_audit():
    out = ("'A.ok' depends on axioms: [propext, Classical.choice, Quot.sound]\n"
           "'A.bad' depends on axioms: [propext, sorryAx]\n"
           "'A.pure' does not depend on any axioms\n")
    axioms, problems = companions.audit_axioms(out)
    assert axioms["A.pure"] == [] and "sorryAx" in axioms["A.bad"]
    assert problems == ["A.bad depends on non-standard axioms: sorryAx"]


def test_offline_run_writes_lean_companion(tmp_path, monkeypatch):
    monkeypatch.delenv(companions.LEAN_PROJECT_VAR, raising=False)
    manifest = harness.run(RunRequest(prompt="Why is a^2+b^2=c^2?", offline=True), tmp_path)
    run_dir = tmp_path / manifest.run_id
    lean = manifest.companions["lean"]
    assert manifest.status == "completed"
    assert lean.status == "static_only" and lean.failures == []
    assert (run_dir / "Companion.lean").read_text() == OFFLINE_LEAN
    notes = json.loads((run_dir / "07_lean_claims.json").read_text())
    assert {c["id"] for c in notes["claims"]} == {"c1", "c2"}
    saved = json.loads((run_dir / "manifest.json").read_text())
    assert saved["companions"]["lean"]["status"] == "static_only"


def test_no_lean_skips_companion(tmp_path):
    manifest = harness.run(
        RunRequest(prompt="Why is a^2+b^2=c^2?", offline=True, companions=[]), tmp_path)
    assert manifest.companions == {}
    assert not (tmp_path / manifest.run_id / "Companion.lean").exists()


def _fake_model(monkeypatch, lean_replies):
    """Stage replies from the offline artifacts; Lean replies from the given list."""
    artifacts = offline_artifacts("q")
    stage_replies = []
    for stage in STAGES:
        body = "```json\n" + json.dumps(artifacts[stage.artifact]) + "\n```"
        if stage.writes_scene:
            body += "\n```python\n" + OFFLINE_SCENE + "```"
        stage_replies.append(body)
    replies = stage_replies + list(lean_replies)
    prompts = []

    def complete(system, user, model=None):
        prompts.append((system, user))
        return replies.pop(0)

    monkeypatch.setattr(llm, "complete", complete)
    return prompts


def _lean_reply(source):
    return ('```json\n{"claims": [{"id": "c1", "theorem": "two_add_two", "status": "proved"}],'
            ' "not_formalised": []}\n```\n```lean\n' + source + "```")


def test_lean_author_is_repaired(tmp_path, monkeypatch):
    monkeypatch.delenv(companions.LEAN_PROJECT_VAR, raising=False)
    bad = GOOD.replace("by norm_num", "by sorry")
    prompts = _fake_model(monkeypatch, [_lean_reply(bad), _lean_reply(GOOD)])
    manifest = harness.run(RunRequest(prompt="Why is a^2+b^2=c^2?"), tmp_path)
    lean = manifest.companions["lean"]
    assert lean.status == "static_only" and lean.repairs == 1
    assert "LEAN AUTHOR" in prompts[len(STAGES)][0]
    assert "04_math.json" in prompts[len(STAGES)][1] and "scene.py" in prompts[len(STAGES)][1]
    assert "uses sorry" in prompts[-1][1]
    assert (tmp_path / manifest.run_id / "Companion.lean").read_text() == GOOD


def test_lean_failure_never_fails_the_film(tmp_path, monkeypatch):
    bad = GOOD.replace("by norm_num", "by sorry")
    _fake_model(monkeypatch, [_lean_reply(bad)] * 3)
    manifest = harness.run(RunRequest(prompt="Why is a^2+b^2=c^2?", max_repairs=2), tmp_path)
    assert manifest.status == "completed"
    assert manifest.companions["lean"].status == "failed"
    assert manifest.companions["lean"].repairs == 2


def test_lean_reply_without_code_is_recorded(tmp_path, monkeypatch):
    _fake_model(monkeypatch, ["no code here"])
    manifest = harness.run(RunRequest(prompt="Why is a^2+b^2=c^2?"), tmp_path)
    assert manifest.status == "completed"
    assert "lean" in manifest.companions["lean"].error


def test_build_uses_lake_and_reads_axioms(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    project.mkdir()
    (project / "lean-toolchain").write_text("leanprover/lean4:v4.99.0\n")
    (tmp_path / "Companion.lean").write_text(GOOD)
    monkeypatch.setenv(companions.LEAN_PROJECT_VAR, str(project))
    monkeypatch.setattr(companions.shutil, "which", lambda name: "/usr/bin/" + name)
    seen = {}

    def fake_run(cmd, cwd, **kwargs):
        seen.update(cmd=cmd, cwd=cwd)
        return subprocess.CompletedProcess(
            cmd, 0, "'two_add_two' depends on axioms: [propext]\n", "")

    monkeypatch.setattr(companions.subprocess, "run", fake_run)
    failures, build = companions.check(LEAN, tmp_path)
    assert failures == [] and build["ran"] and build["axioms"] == {"two_add_two": ["propext"]}
    assert seen["cmd"][1:3] == ["env", "lean"] and seen["cwd"] == project
    assert build["toolchain"] == "leanprover/lean4:v4.99.0"

    def failing_run(cmd, cwd, **kwargs):
        return subprocess.CompletedProcess(
            cmd, 1, "Companion.lean:6:0: error: unknown identifier 'foo'\n"
                    "'two_add_two' depends on axioms: [sorryAx]\n", "")

    monkeypatch.setattr(companions.subprocess, "run", failing_run)
    failures, build = companions.check(LEAN, tmp_path)
    assert any("unknown identifier" in f for f in failures)
    assert any("sorryAx" in f for f in failures)
    assert (tmp_path / "lean_build.log").is_file()


def test_build_skipped_without_project(tmp_path, monkeypatch):
    monkeypatch.delenv(companions.LEAN_PROJECT_VAR, raising=False)
    (tmp_path / "Companion.lean").write_text(GOOD)
    failures, build = companions.check(LEAN, tmp_path)
    assert failures == [] and build["ran"] is False


def test_lean_charter_exists():
    assert "OUTPUT" in harness.load_charter(LEAN)
    assert "claims" in (harness.load_charter(STAGES[3]))
