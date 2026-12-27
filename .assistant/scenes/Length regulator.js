// The word "hello" as four sounds. Each frame cell keeps its identity, so you can follow it from its sound to its place.
const SR = 22050, HOP = 256;
const SOUNDS = [
  { id: 'HH', tone: 'blue', v: [.9, .2, .5, .1], frames: () => 5 },
  { id: 'AH', tone: 'violet', v: [.2, .8, .3, .6], frames: s => s.ah },
  { id: 'L', tone: 'teal', v: [.6, .4, .9, .2], frames: () => 7 },
  { id: 'OW', tone: 'coral', v: [.3, .6, .1, .9], frames: () => 15 },
];
const hz = t => 185 + 55 * Math.sin(Math.PI * Math.min(1, t * 1.5)) - 70 * Math.max(0, t - .35);
const bin = f => Math.max(0, Math.min(255, Math.round(255 * Math.log(f / 80) / Math.log(400 / 80))));
const learned = b => [0, 1, 2, 3].map(i => .38 * Math.sin(b / 256 * 7 + i * 1.9)); // stands in for the learned table
const total = s => SOUNDS.reduce((n, p) => n + p.frames(s), 0);

explainer({
  kicker: 'FastSpeech 2',
  question: 'How do four sounds become thirty-five frames of speech?',
  alt: 'Four sound vectors copied into a row of spectrogram frames, with the pitch of each frame plotted below. Two handles change how long AH lasts and how high the voice is.',
  height: 372, state: { ah: 8, pitch: 1 },
  controls: [
    { name: 'ah', label: 'How long AH lasts', min: 2, max: 20, format: v => `${v} frames` },
    { name: 'pitch', label: 'Pitch', min: .75, max: 1.5, step: .01, format: v => `×${v.toFixed(2)}` },
  ],
  tiles: s => [
    { label: 'Frames', value: total(s), format: v => Math.round(v), note: `5 + ${s.ah} + 7 + 15` },
    { label: 'Sound', value: total(s) * HOP / SR * 1000, format: v => `${Math.round(v)} ms`, note: '11.6 ms a frame' },
    { label: 'Audio samples', value: total(s) * HOP, format: v => Math.round(v).toLocaleString('en'), note: '256 a frame' },
  ],
  steps: [
    { title: 'Text is short, sound is long', text: '“Hello” is four sounds, so the encoder makes four vectors. The spectrogram needs a new column every 11.6 ms. Something has to stretch 4 into 35.', set: { ah: 8, pitch: 1 } },
    { title: 'Copy each vector', text: 'The <b>length regulator</b> repeats each vector for as many frames as that sound lasts: 5, 8, 7 and 15. That is the whole trick. Every frame now exists before any audio does, so the decoder can fill them all at once.' },
    { title: 'Hold the vowel', text: 'AH now lasts 16 frames. The later sounds slide right and keep their own length. Drag the violet handle to stretch it yourself. Do this to every sound and you control speaking speed.', set: { ah: 16 } },
    { title: 'What is still missing?', text: 'Look down any one sound: its frames all hold the same four numbers. What can the decoder not know yet?', set: { ah: 8 }, focus: ['AH'],
      ask: { options: ['How long AH lasts', 'Whether the voice rises or falls'], right: 1, why: 'Length is already set by the number of copies. Nothing says how the voice moves inside a sound, and many different melodies would fit the same text.' } },
    { title: 'Give every frame its own pitch', text: 'Each frame’s pitch picks one of 256 learned vectors, and that vector is <b>added</b> to the copy. Watch the cells change: frames of the same sound are no longer twins.', set: { pitch: 1 } },
    { title: 'Now pitch is a dial', text: 'Multiply the curve by 1.5 before the lookup and the same words come out higher. Drag the round handle up and down. The paper demonstrates 0.75 to 1.50.', set: { pitch: 1.5 } },
  ],
  source: 'FastSpeech 2, §2.3, Figure 1(b) and Appendix E. Simplified: vectors have 4 numbers instead of 256, and the durations and pitch curve are made up for this word. Copying, pitch bins and adding are computed the way the paper describes.',

  draw(k, s, { w, narrow }) {
    const pad = narrow ? 12 : 26, axis = 46, fw = (w - pad * 2 - axis) / 47, cell = 12, y0 = 128, n = total(s);
    const nw = narrow ? 70 : 104, gap = (w - pad * 2 - nw * 4) / 3, copied = s.step >= 1, voiced = s.step >= 4;
    const left = 238, low = 338, y = f => low - (low - left) * Math.log(f / 80) / Math.log(600 / 80);
    const mid = Math.floor(n / 2), rate = f => hz(f / n) * s.pitch;
    let at = 0;
    SOUNDS.forEach((p, j) => {
      const count = p.frames(s), x = pad + j * (nw + gap), x0 = pad + at * fw, cx = x + nw / 2;
      if (copied) k.wire(`${p.id}:wire`, { from: [cx, 74], to: [x0 + count * fw / 2, y0 - 8], side: 'y', bend: [.5, .3, .5, .7][j], tone: p.tone, flow: s.step === 1 });
      k.node(`${p.id}`, { x, y: 18, w: nw, h: 56, label: p.id, value: copied ? `× ${count}` : '1 vector', tone: p.tone });
      for (let i = 0; i < count; i++, at++) {
        const fx = pad + at * fw, wait = at * 16;
        if (!copied) { k.rect(`slot:${at}`, { x: fx + .5, y: y0, w: fw - 2, h: cell * 4 - 1, r: 2, fill: 'none', stroke: 'edge', sw: 1, delay: wait }); continue; }
        const add = voiced ? learned(bin(rate(at))) : [0, 0, 0, 0], home = { x: cx, y: 46, w: 2, h: 2 };
        p.v.forEach((v, c) => k.rect(`${p.id}:${i}:${c}`, { x: fx, y: y0 + c * cell, w: fw - 1.2, h: cell - 1.2, r: 1.5, fill: p.tone, opacity: .1 + .9 * Math.max(0, Math.min(1, v + add[c])), from: home, exit: home, delay: wait }));
        k.dot(`curve:${p.id}:${i}`, { x: fx + fw / 2, y: y(rate(at)), r: narrow ? 2.2 : 3.2, fill: p.id === 'HH' ? 'stage' : p.tone, stroke: p.tone, sw: 1.5, opacity: voiced ? 1 : .25, delay: voiced ? wait : 0 });
      }
    });
    const right = pad + 47 * fw;
    for (const f of [100, 200, 400]) {
      k.line(`grid:${f}`, { x1: pad, y1: y(f), x2: right, y2: y(f) });
      k.text(`grid:${f}:label`, { x: w - (narrow ? 6 : 16), y: y(f), text: `${f} Hz`, size: 11, anchor: 'end', fill: 'faint' });
    }
    if (!narrow || !voiced) k.text('grid:title', { x: pad, y: left - 16, text: voiced ? 'Pitch of each frame' : 'Pitch of each frame, not used yet', size: 12.5, weight: 600, fill: voiced ? 'ink' : 'faint' });
    if (copied) k.handle('hold', { name: 'ah', min: 2, max: 20, label: 'How long AH lasts', format: v => `${v} frames`, tone: 'violet', at: v => ({ x: pad + (5 + v) * fw, y: y0 + cell * 4 + 12 }) });
    if (voiced) {
      const x = pad + (mid + .5) * fw, f = rate(mid);
      k.line('drop', { x1: x, y1: y0 + cell * 4 + 2, x2: x, y2: y(f) - 10, stroke: 'soft', dash: '3 4' });
      k.chip('readout', { x: Math.min(right, w - 20), y: left - 18, anchor: 'end', text: `frame ${mid}: ${Math.round(f)} Hz → vector ${bin(f)}`, tone: 'blue' });
      k.handle('dial', { name: 'pitch', min: .75, max: 1.5, step: .01, label: 'Pitch', format: v => `times ${v.toFixed(2)}`, at: v => ({ x, y: y(hz(mid / n) * v) }) });
    }
  },
});
