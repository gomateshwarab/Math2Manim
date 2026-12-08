"""The ordered stage table. The harness loops over it without stage names."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent / "agents"


@dataclass(frozen=True)
class Stage:
    name: str
    charter: str  # file in agents/
    artifact: str  # JSON file the stage writes in the run folder
    writes_scene: bool = False


STAGES: tuple[Stage, ...] = (
    Stage("intent", "intent.md", "01_intent.json"),
    Stage("cartographer", "cartographer.md", "02_knowledge_tree.json"),
    Stage("curriculum", "curriculum.md", "03_curriculum.json"),
    Stage("math", "math.md", "04_math.json"),
    Stage("storyboard", "storyboard.md", "05_storyboard.json"),
    Stage("composer", "composer.md", "06_scene_notes.json", writes_scene=True),
)


def load_charter(stage: Stage) -> str:
    return (AGENT_DIR / stage.charter).read_text(encoding="utf-8")


def stage_prompt(prompt: str, prior: dict[str, dict]) -> str:
    """The user turn for one stage: the request plus every earlier artifact."""
    import json

    parts = [f"REQUEST:\n{prompt}"]
    for name, payload in prior.items():
        parts.append(f"{name}:\n{json.dumps(payload, indent=2)}")
    return "\n\n".join(parts)
