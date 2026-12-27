// Every tree node keeps its identity (its path from the output), so changing the gaps makes the same 27 paths slide apart.
const N = 55, T = [-1, 0, 1];
const gaps = g => [1, g, g * g];
const reach = g => 1 + 2 * (1 + g + g * g);
const paths = (o, g) => T.flatMap(c => T.flatMap(b => T.map(a => ({ c, b, a, top: o, p1: o + c * g * g, p2: o + c * g * g + b * g, p3: o + c * g * g + b * g + a }))));
const counts = (o, g) => paths(o, g).reduce((m, p) => m.set(p.p3, (m.get(p.p3) || 0) + 1), new Map());
const shared = s => { const B = counts(s.b, s.g); return [...counts(s.a, s.g).keys()].filter(i => B.has(i)); };
const inside = i => i >= 0 && i < N;

explainer({
  kicker: 'MelGAN',
  question: 'Why do the gaps grow by exactly three?',
  alt: 'One output point at the top fans out through three filter layers to the input points it depends on. Bars under the inputs count how often each is read.',
  height: 392, state: { g: 1, a: 27, b: 39, stage: 1 },
  controls: [
    { name: 'g', label: 'Gap grows each layer by', options: [{ value: 1 }, { value: 2 }, { value: 3 }, { value: 4 }] },
  ],
  tiles: s => { const c = counts(s.a, s.g); return [
    { label: 'Width seen', value: reach(s.g), format: v => `${Math.round(v)}`, note: 'points, edge to edge' },
    { label: 'Points skipped', value: reach(s.g) - c.size, format: v => `${Math.round(v)}`, note: 'inside that width' },
    s.step === 4 ? { label: 'Inputs shared', value: shared(s).length, format: v => `${Math.round(v)}`, note: 'by both outputs' }
      : s.step === 5 ? { label: 'Width in time', value: reach(s.g) * 32 / 22.05, format: v => `${v.toFixed(1)} ms`, note: 'after the first stretch' }
      : { label: 'Most reads of one point', value: Math.max(...c.values()), format: v => `${Math.round(v)}`, note: '1 is even' },
  ]; },
  steps: [
    { title: 'One output, three small filters', text: 'Each filter reads 3 points. Stack three of them and the output at the top depends on only <b>7</b> inputs. The bars show how often each one is read: the middle gets 7 reads, the edges 1.', set: { g: 1, a: 27 } },
    { title: 'Spread the filters out', text: 'Leave gaps between the points a filter reads: 1, then 3, then 9. This is <b>dilation</b>. The weights are the same number as before, but the output now sees 27 inputs, each exactly once.', set: { g: 3, a: 27 } },
    { title: 'Grow by two and it gets uneven', text: 'Gaps of 1, 2 and 4 see 15 inputs, but some are read three times and others once. The paper blames uneven patterns like this for a hiss in the audio.', set: { g: 2, a: 27 } },
    { title: 'So why not grow faster?', text: 'Gaps of 1, 4 and 16 would reach wider still, with no extra weights. What goes wrong?', set: { g: 3, a: 27 },
      ask: { options: ['Nothing, wider is better', 'Some inputs are never read', 'Inputs are read too often'], right: 1, set: { g: 4 }, why: 'The width is 43 but there are only 27 paths, so 16 inputs fall in the holes (ringed). With filters 3 wide, growing by 3 is the most you can do without holes.' } },
    { title: 'Far-apart outputs now agree', text: 'Two outputs 12 points apart share <b>15</b> inputs, so they are built from much of the same evidence. Drag either output. Then set the growth to 1 and see the sharing vanish.', set: { g: 3, a: 20, b: 32 } },
    { title: 'Repeat at every stretch', text: 'MelGAN puts this stack after each of its four stretches. After the first, one point stands for 32 samples, so 27 points span 39 ms. Without the stacks the listening score fell from 3.09 to 2.60.', set: { g: 3, a: 27 } },
  ],
  source: 'MelGAN, §2.1, Figure 1 and Table 2. All paths are counted, not drawn by hand. Simplified: one channel, no skip connections, and only the dilated filters, whose second filter is 1 wide in the official code.',

  draw(k, s, { w, narrow }) {
    const pad = narrow ? 16 : 30, dx = (w - pad * 2) / (N - 1), X = i => pad + i * dx, Y = [52, 122, 192, 262], g = s.g, [d1, d2, d3] = gaps(g), r = narrow ? 1.5 : 2.2;
    const two = s.step === 4;
    Y.forEach((y, l) => { for (let i = 0; i < N; i++) k.dot(`bg:${l}:${i}`, { x: X(i), y, r, fill: 'faint', opacity: .5 }); });
    k.text('t:out', { x: pad, y: 24, text: 'Output', size: 12.5, weight: 600 });
    [[d3, 0], [d2, 1], [d1, 2]].forEach(([d, l]) => k.text(`t:gap:${l}`, { x: pad - (narrow ? 8 : 0), y: Y[l] + 39, text: `gap ${d}`, size: 12, fill: 'soft' }));
    k.text('t:in', { x: pad, y: 374, text: narrow ? 'Input: bars count the reads' : 'Input: each bar counts how often that point is read', size: 12.5, weight: 600 });

    const tree = (id, o, tone) => {
      const seen = new Set();
      paths(o, g).forEach(p => {
        const n1 = `${id}:${p.c}`, n2 = `${n1}:${p.b}`, n3 = `${n2}:${p.a}`;
        [[n1, 0, p.top, p.p1], [n2, 1, p.p1, p.p2], [n3, 2, p.p2, p.p3]].forEach(([key, l, u, v]) => {
          if (seen.has(key) || !inside(u) || !inside(v)) return;
          seen.add(key);
          k.line(`wire:${key}`, { x1: X(u), y1: Y[l], x2: X(v), y2: Y[l + 1], stroke: tone, sw: 1.3, opacity: .6, delay: l * 120 });
          k.dot(`node:${key}`, { x: X(v), y: Y[l + 1], r: narrow ? 2.6 : 4, fill: tone, delay: l * 120 });
        });
      });
    };
    tree('A', s.a, 'blue');
    if (two) tree('B', s.b, 'teal');

    const c = counts(s.a, g), bw = Math.max(3, dx * .66);
    c.forEach((n, i) => { if (inside(i)) k.rect(`bar:${i - s.a}`, { x: X(i) - bw / 2, y: 278, w: bw, h: n * 10, r: 1.5, fill: 'blue', opacity: .75 }); });
    const half = (reach(g) - 1) / 2;
    for (let i = s.a - half; i <= s.a + half; i++) if (inside(i) && !c.has(i)) k.dot(`hole:${i - s.a}`, { x: X(i), y: Y[3], r: narrow ? 2.8 : 5, fill: 'none', stroke: 'coral', sw: 1.8 });
    if (two) shared(s).filter(inside).forEach(i => k.dot(`both:${i}`, { x: X(i), y: Y[3], r: narrow ? 3 : 5.5, fill: 'amber' }));
    k.handle('outA', { name: 'a', min: 0, max: N - 1, step: 1, label: 'First output', format: v => `point ${v + 1}`, tone: 'blue', at: v => ({ x: X(v), y: Y[0] }) });
    if (two) k.handle('outB', { name: 'b', min: 0, max: N - 1, step: 1, label: 'Second output', format: v => `point ${v + 1}`, tone: 'teal', at: v => ({ x: X(v), y: Y[0] }) });
  },
});
