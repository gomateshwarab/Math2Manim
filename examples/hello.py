from manim import *


class Hello(ThreeDScene):
    def construct(self):
        self.set_camera_orientation(phi=70 * DEGREES, theta=-45 * DEGREES)
        axes = ThreeDAxes()
        label = MathTex(r"e^{i\pi} + 1 = 0").to_corner(UL)
        self.add_fixed_in_frame_mobjects(label)
        self.play(Create(axes), Write(label))
        self.move_camera(theta=45 * DEGREES, run_time=3)
