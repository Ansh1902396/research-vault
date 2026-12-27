"""The motion kit's look for Manim videos: same colours, cards, wires and pace as the interactive pages."""

import numpy as np
from manim import *  # noqa: F403

STAGE, CARD, LINE, DOTS, INK, SOFT = "#161616", "#2a2a2a", "#3d3d3a", "#2b2b2a", "#f0f0ec", "#b0b0a9"
BLUE, VIOLET, TEAL, CORAL, AMBER, ON_AMBER = "#5ba5f5", "#c58af0", "#4cc4a9", "#f08a5d", "#f2c14b", "#2b2205"
SERIF, SANS, MONO = "Charter", "Helvetica Neue", "Menlo"
config.background_color = STAGE


def words(text, size=26, color=INK, font=SANS, weight=NORMAL, **kw):
    # Drawn double size and scaled down, which keeps letter spacing even. Larger would make long lines wrap.
    return Text(text, font=font, font_size=size * 2, color=color, weight=weight, **kw).scale(0.5)


class Film(Scene):
    """A Scene with a dotted stage, one line of narration at the bottom, and card, wire and counter helpers."""

    def setup(self):
        dots = VGroup(*[Dot([x, y, 0], radius=0.014, color=DOTS) for x in np.arange(-6.75, 7, 0.5) for y in np.arange(-3.75, 4, 0.5)])
        self.add(dots)
        self.line = None

    def title(self, kicker, question):
        tag = words(kicker.upper(), 17, BLUE, MONO)
        chip = VGroup(RoundedRectangle(width=tag.width + 0.3, height=0.36, corner_radius=0.06, stroke_width=0, fill_color=BLUE, fill_opacity=0.16), tag)
        ask = words(question, 46, font=SERIF)
        ask.width = min(ask.width, 12)
        group = VGroup(chip, ask).arrange(DOWN, buff=0.35)
        self.play(FadeIn(chip, shift=UP * 0.15), run_time=0.5)
        self.play(FadeIn(ask, shift=UP * 0.2), run_time=0.8)
        self.wait(1.8)
        self.play(FadeOut(group, shift=UP * 0.4), run_time=0.6)

    def say(self, text, hold=0.0):
        """Swap the narration line. It stays while you animate; `hold` waits before going on."""
        new = words(text, 27, SOFT).to_edge(DOWN, buff=0.45)
        new.width = min(new.width, 12.6)
        self.play(*([FadeOut(self.line, shift=UP * 0.12)] if self.line else []), FadeIn(new, shift=UP * 0.12), run_time=0.45)
        self.line = new
        if hold:
            self.wait(hold)

    def node(self, label, value=None, tone=BLUE, width=1.9, height=0.95, active=False):
        face = RoundedRectangle(width=width, height=height, corner_radius=0.2, stroke_color=AMBER if active else LINE, stroke_width=1.5, fill_color=AMBER if active else CARD, fill_opacity=1)
        ink = ON_AMBER if active else INK
        if value is None:
            text = VGroup(words(label, 24, ink, weight=MEDIUM))
        else:
            text = VGroup(words(label, 18, ink if active else tone, weight=MEDIUM), words(value, 30, ink, SERIF)).arrange(DOWN, buff=0.1)
        card = VGroup(face, text.move_to(face))
        card.face, card.words = face, text
        return card

    def wire(self, a, b, tone=BLUE, bend=0.5, side="y"):
        """A connector with rounded corners from one point to another. Its path is `.path`, for `flow`."""
        a, b = np.array(a, dtype=float), np.array(b, dtype=float)
        if side == "y":
            turn = a[1] + (b[1] - a[1]) * bend
            corners = [a, [a[0], turn, 0], [b[0], turn, 0], b]
        else:
            turn = a[0] + (b[0] - a[0]) * bend
            corners = [a, [turn, a[1], 0], [turn, b[1], 0], b]
        corners = [np.array(c, dtype=float) for c in corners]
        path = VMobject(stroke_color=tone, stroke_width=3)
        if np.linalg.norm(corners[1] - corners[2]) < 0.02:
            path.set_points_as_corners([a, b])
        else:
            path.start_new_path(a)
            for before, corner, after in ((corners[0], corners[1], corners[2]), (corners[1], corners[2], corners[3])):
                r = min(0.16, np.linalg.norm(corner - before) / 2.01, np.linalg.norm(after - corner) / 2.01)
                path.add_line_to(corner + r * normalize(before - corner))
                path.add_quadratic_bezier_curve_to(corner, corner + r * normalize(after - corner))
            path.add_line_to(b)
        head = Triangle(color=tone, fill_opacity=1, stroke_width=0).scale(0.09)
        way = normalize(b - corners[2]) if np.linalg.norm(b - corners[2]) > 0.02 else normalize(b - a)
        head.rotate(angle_of_vector(way) - PI / 2).move_to(b - way * 0.06)
        port = Circle(radius=0.05, color=tone, stroke_width=2.5, fill_color=STAGE, fill_opacity=1).move_to(a)
        group = VGroup(path, port, head)
        group.path = path
        return group

    def flow(self, *wires, count=4, run_time=1.4):
        """Dots travelling along wires, for "data goes this way"."""
        moves = []
        for w in wires:
            for _ in range(count):
                moves.append((Dot(radius=0.055, color=w.path.get_stroke_color()), w.path))
        self.play(LaggedStart(*[MoveAlongPath(d, p, rate_func=smooth, remover=True) for d, p in moves], lag_ratio=0.12), run_time=run_time)

    def counter(self, value, label, tone=INK, form="{:,.0f}"):
        """A number that counts. Animate it with `counter.track.animate.set_value(…)`."""
        track = ValueTracker(value)
        tag = words(label.upper(), 15, SOFT, MONO)
        number = always_redraw(lambda: words(form.format(track.get_value()), 36, tone, MONO).next_to(tag, DOWN, buff=0.12, aligned_edge=LEFT))
        group = VGroup(tag, number)
        group.track = track
        return group
