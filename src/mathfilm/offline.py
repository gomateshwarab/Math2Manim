"""Fixed artifacts for tests and rehearsals. No model call."""

from __future__ import annotations

OFFLINE_SCENE = '''from manim import *


class OfflineScene(ThreeDScene):
    def construct(self):
        self.set_camera_orientation(phi=65 * DEGREES, theta=-45 * DEGREES)
        axes = ThreeDAxes(x_range=[-3, 3], y_range=[-3, 3], z_range=[-2, 2])
        title = Text("Pythagoras in one picture").scale(0.6).to_corner(UL)
        self.add_fixed_in_frame_mobjects(title)
        formula = MathTex("a^2 + b^2 = c^2").to_corner(DR)
        self.add_fixed_in_frame_mobjects(formula)
        self.play(Create(axes), Write(title))
        self.play(Write(formula))
        self.move_camera(theta=30 * DEGREES, run_time=2)
        self.wait(1)
'''


def offline_artifacts(prompt: str) -> dict[str, dict]:
    return {
        "01_intent.json": {"core_claim": prompt, "audience": "high school", "duration_seconds": 30},
        "02_knowledge_tree.json": {
            "target": "pythagorean theorem",
            "nodes": [
                {"id": "area", "depth": 2, "requires": []},
                {"id": "right_triangle", "depth": 1, "requires": ["area"]},
                {"id": "pythagorean theorem", "depth": 0, "requires": ["right_triangle"]},
            ],
        },
        "03_curriculum.json": {"order": ["area", "right_triangle", "pythagorean theorem"]},
        "04_math.json": {"equations": ["a^2 + b^2 = c^2"], "checked": True},
        "05_storyboard.json": {"shots": [{"id": 1, "camera": "orbit", "shows": "axes + formula"}]},
        "06_scene_notes.json": {"scene_class": "OfflineScene"},
    }
