// 110 samples of a tone. Every sample keeps its identity, so folding is the samples themselves moving into rows.
const N = 110, SR = 22050, JUDGES = [2, 3, 5, 7, 11];
const mean = a => a.reduce((t, v) => t + v, 0) / a.length;
const spread = a => { const m = mean(a); return Math.sqrt(mean(a.map(v => (v - m) ** 2))); };
const pure = tone => Array.from({ length: N }, (_, i) => Math.sin(2 * Math.PI * i / tone + .6));
const heard = s => { const x = pure(s.tone); if (s.step >= 2) x[s.bad] = -x[s.bad] * .9 + (Math.abs(x[s.bad]) < .3 ? .9 : 0); return x; };
const rows = (x, p) => Array.from({ length: p }, (_, r) => x.filter((_, i) => i % p === r));
const pooled = x => Array.from({ length: Math.floor(N / 4) }, (_, i) => mean(x.slice(i * 4, i * 4 + 4)));
const rms = a => Math.sqrt(mean(a.map(v => v * v)));

explainer({
  kicker: 'HiFi-GAN',
  question: 'Why does HiFi-GAN fold audio before judging it?',
  alt: 'A line of audio samples and the same samples folded into rows. A handle picks which sample is wrong, and the wrong sample is marked in both views.',
  height: 392, state: { tone: 3, fold: 5, bad: 61 }, beat: 900,
  controls: [
    { name: 'tone', label: 'The tone repeats every', min: 2, max: 12, format: v => `${v} samples (${(SR / v / 1000).toFixed(1)} kHz)` },
    { name: 'fold', label: 'Fold every', options: JUDGES.map(value => ({ value })) },
  ],
  tiles: s => { const x = heard(s), clean = pure(s.tone); return [
    { label: 'Folded shape', value: `${s.fold} × ${Math.ceil(N / s.fold)}`, note: 'rows × columns' },
    { label: 'Change along a row', value: mean(rows(x, s.fold).map(spread)), format: v => v.toFixed(2), note: '0 means flat rows' },
    { label: 'Left after averaging', value: 100 * rms(pooled(clean)) / rms(clean), format: v => `${Math.round(v)}%`, note: 'of the tone, by fours' },
  ]; },
  steps: [
    { title: 'Audio is one long line', text: 'These are 5 ms of a high, hiss-like tone. A <b>discriminator</b> is the judge that looks for tiny mistakes in lines like this. It looks busy even when it is perfect.', set: { tone: 3, fold: 5 } },
    { title: 'Fold the line into rows', text: 'With a fold of 5, row 1 takes samples 1, 6, 11 and so on. The rows still wave. This tone repeats every 3 samples: which fold would make every row flat?', set: { tone: 3, fold: 5 },
      ask: { options: ['Every 2', 'Every 3', 'Every 5'], right: 1, set: { fold: 3 }, why: 'Now each row holds samples from the same point of the wave, so each row is one flat colour. The judge’s filter (the outlined box) slides along a row and never mixes rows.' } },
    { title: 'One bad sample has nowhere to hide', text: 'One sample is now wrong. In the line it is easy to miss. In the folded view it breaks a flat row. Drag the ringed point along the line and watch where it lands below.', set: { tone: 3, fold: 3, bad: 61 } },
    { title: 'One fold is not enough', text: 'Fold every 5 and the rows wave again, so the mistake blends in. Speech mixes many periods at once, so HiFi-GAN trains <b>five judges</b>, one for each fold.', set: { fold: 5 } },
    { title: 'Averaging hides what folding keeps', text: 'The older multi-scale judge also looks at audio shrunk by averaging. Look at the bottom line: most of this tone is gone before that judge sees it. Folding only moves samples, so nothing is lost.', set: { fold: 3 } },
    { title: 'Why 2, 3, 5, 7 and 11?', text: 'With 2, 4 and 8, each new fold only splits the last one again. Primes give new groupings, and swapping them for powers of two cost 0.20 in listening score (4.10 to 3.90). These are 2 to 11 <b>samples</b>, far shorter than one cycle of a voice (about 200).', set: { fold: 11 } },
  ],
  source: 'HiFi-GAN, §2.3, Figure 2, Table 2 and Appendix B. Simplified: a pure tone instead of speech, 110 samples (5 ms), and one plain average of 4 samples in place of the multi-scale judge’s pooling. All values are computed. The filter’s 5-wide, 3-apart moves follow the official code.',

  draw(k, s, { w, narrow }) {
    const pad = narrow ? 14 : 26, inner = w - pad * 2, x = heard(s), p = s.fold, folded = s.step >= 1, flawed = s.step >= 2, averaged = s.step === 4;
    const line = 72, amp = 32, dx = inner / (N - 1), px = i => pad + i * dx, py = v => line - v * amp;
    const sign = v => v > 0 ? 'coral' : 'blue';
    k.text('line:title', { x: pad, y: 20, text: `The audio: ${N} samples`, size: 12.5, weight: 600 });
    k.line('line:zero', { x1: pad, y1: line, x2: w - pad, y2: line });
    k.curve('line:wave', { points: x.map((v, i) => [px(i), py(v)]), stroke: 'faint', sw: 1.2, opacity: .7 });
    x.forEach((v, i) => k.dot(`line:${i}`, { x: px(i), y: py(v), r: narrow ? 1.7 : 2.8, fill: sign(v), delay: i * 5 }));

    const cols = Math.ceil(N / p), space = averaged ? 100 : 206, cw = Math.min(inner / cols, 44), rh = Math.min(56, space / p), top = 146, gx = (w - cols * cw) / 2;
    if (folded) {
      k.text('grid:title', { x: pad, y: 128, text: `Folded every ${p}`, size: 12.5, weight: 600 });
      x.forEach((v, i) => k.rect(`grid:${i}`, { x: gx + Math.floor(i / p) * cw, y: top + (i % p) * rh, w: cw - 1, h: rh - 1.5, r: Math.min(3, cw / 4), fill: sign(v), opacity: .08 + .92 * Math.min(1, Math.abs(v)), from: { x: px(i), y: py(v), w: 3, h: 3 }, exit: { x: px(i), y: py(v), w: 3, h: 3 }, delay: i * 7, speed: 8 }));
      const stops = Math.floor((cols - 1 - 5) / 3) + 1, c = s.beat % stops, r = Math.floor(s.beat / stops) % p; // 5 wide, 3 apart, one row at a time
      k.rect('filter', { x: gx + c * 3 * cw - 1.5, y: top + r * rh - 1.5, w: cw * 5 + 2, h: rh + 1.5, r: 4, fill: 'none', stroke: 'ink', sw: 2, speed: 14, delay: 900 });
    }
    if (flawed) {
      const c = Math.floor(s.bad / p), r = s.bad % p, bx = gx + (c + .5) * cw, by = top + (r + .5) * rh - .75;
      k.wire('link', { from: [px(s.bad), py(x[s.bad]) + 12], to: [bx, by - Math.max(8, rh / 2 + 2)], side: 'y', tone: 'soft' });
      k.rect('mark', { x: bx - cw / 2 - 3.5, y: by - rh / 2 - 2.5, w: cw + 6, h: rh + 4, r: 5, fill: 'none', stroke: 'amber', sw: 3 });
      k.handle('pick', { name: 'bad', min: 0, max: N - 1, label: 'Which sample is wrong', format: v => `sample ${v + 1}`, tone: 'amber', at: v => ({ x: px(v), y: py(heard({ ...s, bad: v })[v]) }) });
    }
    if (averaged) {
      const a = pooled(x), ax = i => pad + i * inner / (a.length - 1), base = 332;
      k.text('average:title', { x: pad, y: 274, text: 'Averaged by fours', size: 12.5, weight: 600 });
      k.line('average:zero', { x1: pad, y1: base, x2: w - pad, y2: base });
      k.curve('average:wave', { points: a.map((v, i) => [ax(i), base - v * amp]), stroke: 'faint', sw: 1.2 });
      a.forEach((v, i) => k.dot(`average:${i}`, { x: ax(i), y: base - v * amp, r: 3, fill: sign(v), from: { x: px(i * 4 + 1.5), y: line }, delay: i * 20 }));
    }
  },
});
