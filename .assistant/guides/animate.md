# Making an explainer

An explainer answers one question by letting the reader change something and watch what follows. If a still picture would answer it, draw that in the note instead.

The bar is a good video lesson that you can also grab: things **move to** where they end up, one idea is lit at a time, real numbers count along, and the reader predicts before they're told.

## Plan first
1. Write the question in one line: "Why does each judge look at a different period?"
2. Find **the thing that moves**. What does the method do to its data: copy it, fold it, weigh it, pass it on? Show that same data moving. This is the explainer; the rest is labels.
3. Pick one or two controls that change the answer, and make at least one a **handle on the picture itself**.
4. Write 4 to 6 steps. Each adds one idea in at most three sentences. Make one a prediction (`ask`) placed just before its answer appears.

## Build
Write one scene and call `save_explainer(name, scene)`. It joins the scene to the motion kit, opens the page, and returns what is wrong with it and a picture of every step. The source stays in `.assistant/scenes/`. Read a finished scene first: `Multi-period discriminator.js` for data that rearranges, `Joining FastSpeech 2 and HiFi-GAN.js` for a flow across papers.

```js
explainer({
  kicker: 'HiFi-GAN', question: '…?', alt: 'What the picture shows, for a screen reader.',
  height: 380,                              // or w => w < 520 ? 460 : 380
  state: { fold: 3 },                       // plus state.step and state.beat, which the kit adds
  beat: 900,                                // optional: state.beat grows every 900 ms, for something that keeps scanning
  controls: [
    { name: 'tone', label: 'Tone', min: 2, max: 12, step: 1, format: v => `${v} samples` },
    { name: 'fold', label: 'Fold every', options: [{ value: 2 }, { value: 3 }] },
  ],
  tiles: s => [{ label: 'Rows', value: s.fold, format: v => Math.round(v), note: 'one per phase' }],  // numbers count to their new value
  steps: [
    { title: '…', text: 'May use <b>bold</b>.', set: { fold: 3 }, focus: ['grid'] },   // focus dims every key that doesn't start with one of these
    { title: '…', text: 'The question', ask: { options: ['A', 'B'], right: 1, why: '…', set: { fold: 5 } } },
  ],
  source: 'Paper, § and figure. What is simplified.',
  draw(k, s, { w, h, narrow }) { … },       // say where everything is for this state; never animate by hand
});
```

**Keys are the whole idea.** `draw` runs again on every change. A thing with the same key glides to its new place, a new key fades in, a missing key leaves. So key by *what it is* (`sample:41`), never by where it is (`row2:col5`).

| Call | Draws |
| --- | --- |
| `k.node(key, { x, y, w, h, label, value, format, tone, active })` | A card. `active` fills it amber: one at a time |
| `k.wire(key, { from: [x, y], to: [x, y], side: 'x' or 'y', tone, flow, bend })` | A connector with a port and an arrowhead. `flow` sends dots along it. Give crossing wires different `bend` (0 to 1) |
| `k.rect` `k.dot` `k.line` `k.curve` `k.text` `k.chip` | Shapes. Numbers glide: `x y w h r opacity sw size value` |
| `k.handle(key, { name, min, max, step, at: v => ({ x, y }), label, format, tone })` | A point to drag, also with arrow keys. `at` says where each value sits |

Any shape takes `from` and `exit` (where it's born and where it goes when it leaves) and `delay` in ms, to stagger a step. Colours are names: `blue violet teal coral amber ink soft faint line card stage`.

## Rules
- **Compute, don't fake.** Run the real operation on small data. If something is simplified, say so in `source`.
- One colour per thing, the same in every step. Never rely on colour alone.
- Amber means "look here". Use it once per step.
- Don't call things "dark" or "light" in the text: the two themes swap them. Say "outlined", "filled" or "the ringed one".
- Leave room. If two labels fight, cut one.

## Check
1. `save_explainer` opens the page at 800 px and 360 px wide and lists text that is cut off, too small or overlapping. Fix and save again until every step fits.
2. Look at the picture it returns, step by step. Does each step show what its text says? Is the thing to look at the thing that stands out? A page that passes can still be dull or wrong.
3. Confirm one displayed number by hand.
4. With browser tools, also drag each handle to both ends: start the `explainers` server in `.claude/launch.json` and open `http://localhost:8799/<name>.html`. Without them, say that the handles weren't tried.

Changed the kit? Run `.assistant/.venv/bin/python .assistant/explainers.py` to rebuild every page.

## Videos
For something to post, or a story that needs no controls. 20 to 60 seconds, silent, readable without sound.

`.assistant/kit/film.py` gives Manim the same look: `Film` with `title`, `say`, `node`, `wire`, `flow` and `counter`. Equations work without LaTeX: `MathTypst("x^2")`. Start from `.assistant/scenes/Length regulator.py`, then:

    cd .assistant && PYTHONPATH=kit manim render -qh --media_dir cache/film "scenes/<Name>.py" <Class> -o "<Name>.mp4"

Draft with `-ql`, look at frames from the start, middle and end, then render with `-qh`, copy the file to `Files/<Name>.mp4` and embed it with `![[<Name>.mp4]]`.
