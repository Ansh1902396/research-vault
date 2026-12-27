"""FastSpeech 2's length regulator in half a minute. Durations are made up for the word "hello"; the copying is the real rule."""

from film import *  # noqa: F403

SOUNDS = [("HH", 5, BLUE, (.9, .2, .5, .1)), ("AH", 8, VIOLET, (.2, .8, .3, .6)), ("L", 7, TEAL, (.6, .4, .9, .2)), ("OW", 15, CORAL, (.3, .6, .1, .9))]
WIDE, TALL, LEFT_EDGE = 0.27, 0.3, -5.8


def column(values, tone):
    return VGroup(*[RoundedRectangle(width=WIDE - 0.03, height=TALL - 0.03, corner_radius=0.04, stroke_width=0, fill_color=tone, fill_opacity=.12 + .88 * v) for v in values]).arrange(DOWN, buff=0.03)


class LengthRegulator(Film):
    def construct(self):
        self.title("FastSpeech 2", "How do four sounds become speech?")
        cards = VGroup(*[self.node(name, "1 vector", tone) for name, _, tone, _ in SOUNDS]).arrange(RIGHT, buff=1.1).to_edge(UP, buff=0.7)
        self.play(LaggedStart(*[FadeIn(c, shift=DOWN * 0.2) for c in cards], lag_ratio=0.15), run_time=1.0)
        self.say("“Hello” is four sounds, so the encoder makes four vectors.", 1.8)

        frames = self.counter(4, "frames")
        sound = self.counter(4 * 11.61, "sound", form="{:,.0f} ms")
        VGroup(frames, sound).arrange(RIGHT, buff=1.4).move_to([LEFT_EDGE + 1.7, -1.75, 0])
        self.play(FadeIn(frames), FadeIn(sound), run_time=0.5)
        self.say("A spectrogram needs a new column every 11.6 ms. Four is far too few.", 2.0)
        self.say("So copy each vector for as long as its sound lasts.")

        blocks, wires, start = [], VGroup(), 0
        for j, (card, (name, count, tone, values)) in enumerate(zip(cards, SOUNDS)):
            block = VGroup(*[column(values, tone).move_to([LEFT_EDGE + (start + i + .5) * WIDE, 0.1, 0]) for i in range(count)])
            wire = self.wire(card.face.get_bottom(), [block.get_center()[0], block.get_top()[1] + 0.1, 0], tone, bend=[.5, .3, .5, .7][j])
            value = words(f"× {count}", 30, INK, SERIF).move_to(card.words[1])
            start += count
            self.play(Create(wire.path), FadeIn(wire[1:]), Transform(card.words[1], value), run_time=0.45)
            births = [c.copy().scale(0.2).move_to(card.face.get_bottom()).set_opacity(0) for c in block]
            self.play(LaggedStart(*[ReplacementTransform(b, c) for b, c in zip(births, block)], lag_ratio=0.09),
                      frames.track.animate.set_value(max(4, start)), sound.track.animate.set_value(max(4, start) * 11.61), run_time=0.5 + count * 0.07)
            blocks.append(block); wires.add(wire)
        self.wait(0.6)
        self.say("35 frames, all there before any audio exists. The decoder fills them at once.")
        self.flow(*wires, count=3, run_time=1.6)
        self.wait(1.2)

        self.say("Hold the vowel: AH goes from 8 frames to 15, and the rest just slides along.")
        extra = VGroup(*[column(SOUNDS[1][3], VIOLET).move_to([LEFT_EDGE + (13 + i + .5) * WIDE, 0.1, 0]) for i in range(7)])
        shift = RIGHT * 7 * WIDE
        self.play(cards[1].words[1].animate.become(words("× 15", 30, INK, SERIF).move_to(cards[1].words[1])), FadeOut(wires), blocks[2].animate.shift(shift), blocks[3].animate.shift(shift),
                  frames.track.animate.set_value(42), sound.track.animate.set_value(42 * 11.61), run_time=0.9)
        self.play(LaggedStart(*[FadeIn(c, scale=0.5) for c in extra], lag_ratio=0.08), run_time=0.7)
        self.wait(1.4)
        self.say("That is speaking speed as a dial, with nothing retrained.", 2.4)
