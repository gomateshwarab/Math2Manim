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
        "04_math.json": {
            "equations": ["a^2 + b^2 = c^2"],
            "claims": [
                {"id": "c1", "act": 1, "statement": "3^2 + 4^2 = 5^2", "proved_in_literature": True},
                {"id": "c2", "act": 1, "proved_in_literature": True,
                 "statement": "if a^2 + b^2 = c^2 then (a+b)^2 = c^2 + 4 * (ab/2)"},
            ],
            "checked": True,
        },
        "05_storyboard.json": {"shots": [{"id": 1, "camera": "orbit", "shows": "axes + formula"}]},
        "06_scene_notes.json": {"scene_class": "OfflineScene"},
    }


OFFLINE_LEAN = """import Mathlib

/-!
Math2Manim companion: offline rehearsal file (no model call).

Proves: claim c1, 3^2 + 4^2 = 5^2; claim c2, the big-square picture
(a + b)^2 = c^2 + 4 * (a * b / 2) when a^2 + b^2 = c^2.
Does not prove: the Pythagorean theorem for Euclidean triangles itself.
Written for: Lean 4 with a recent Mathlib.
-/

namespace Companion

/-- Claim c1: the 3-4-5 triangle satisfies a^2 + b^2 = c^2. -/
theorem three_four_five : (3 : ℕ) ^ 2 + 4 ^ 2 = 5 ^ 2 := by norm_num

/-- Claim c2: the big square of side a + b is the tilted square c^2
plus four right triangles of area a * b / 2. -/
theorem big_square (a b c : ℝ) (h : a ^ 2 + b ^ 2 = c ^ 2) :
    (a + b) ^ 2 = c ^ 2 + 4 * (a * b / 2) := by
  rw [← h]
  ring

end Companion

namespace Numeric

#guard (3 : ℕ) ^ 2 + 4 ^ 2 == 5 ^ 2
#guard (3.0 * 3.0 + 4.0 * 4.0 - 25.0 : Float).abs < 1e-9

end Numeric

#print axioms Companion.three_four_five
#print axioms Companion.big_square
"""

OFFLINE_LEAN_NOTES = {
    "claims": [
        {"id": "c1", "theorem": "Companion.three_four_five", "status": "proved"},
        {"id": "c2", "theorem": "Companion.big_square", "status": "proved"},
    ],
    "not_formalised": ["the Pythagorean theorem for Euclidean triangles"],
}

OFFLINE_COMPANIONS = {"lean": (OFFLINE_LEAN, OFFLINE_LEAN_NOTES)}
