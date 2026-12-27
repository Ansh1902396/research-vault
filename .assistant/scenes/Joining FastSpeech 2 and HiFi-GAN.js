// Two mel settings side by side: the same 80 band numbers land on different frequencies.
// The Slaney mel scale, librosa's default: straight up to 1000 Hz, then logarithmic.
const STEP = Math.log(6.4) / 27;
const mel = f => f < 1000 ? f / (200 / 3) : 15 + Math.log(f / 1000) / STEP, hzOf = m => m < 15 ? m * 200 / 3 : 1000 * Math.exp(STEP * (m - 15));
const centre = (lo, hi, b) => hzOf(mel(lo) + (mel(hi) - mel(lo)) * b / 81); // band b of 80
const SETS = { tacotron: { name: 'Tacotron 2 recipe', lo: 125, hi: 7600, floor: .01 }, hifigan: { name: 'HiFi-GAN', lo: 0, hi: 8000, floor: 1e-5 } };
const LEFT = SETS.hifigan, made = s => SETS[s.make];
const say = f => f >= 1000 ? `${(f / 1000).toFixed(2)} kHz` : `${Math.round(f)} Hz`;

explainer({
  kicker: 'Two papers, one voice',
  question: 'Why can’t you plug any spectrogram into any vocoder?',
  alt: 'A flow from text through FastSpeech 2 to a mel spectrogram and HiFi-GAN to audio, above two frequency scales whose 80 bands are joined by lines.',
  height: w => w < 520 ? 420 : 400, state: { make: 'tacotron', band: 8 },
  controls: [
    { name: 'band', label: 'Band to follow', min: 1, max: 80, format: v => `band ${v} of 80` },
    { name: 'make', label: 'FastSpeech 2 writes mels in', options: [{ value: 'tacotron', label: 'Tacotron 2’s settings' }, { value: 'hifigan', label: 'HiFi-GAN’s settings' }] },
  ],
  tiles: s => { const a = centre(made(s).lo, made(s).hi, s.band), b = centre(LEFT.lo, LEFT.hi, s.band); return [
    { label: `Band ${s.band} as written`, value: a, format: say, note: 'by FastSpeech 2' },
    { label: `Band ${s.band} as read`, value: b, format: say, note: 'by HiFi-GAN' },
    { label: 'Moved by', value: 100 * (b / a - 1), format: v => `${v > 0 ? '+' : v < -.05 ? '−' : ''}${Math.abs(v).toFixed(1)}%`, note: a === b ? 'the two agree' : `about ${Math.abs(12 * Math.log2(b / a)).toFixed(1)} semitones` },
    { label: 'Quietest value', value: Math.log(made(s).floor), format: v => v.toFixed(1).replace('-', '−'), note: 'HiFi-GAN expects −11.5' },
  ]; },
  steps: [
    { title: 'Two papers meet at one picture', text: 'FastSpeech 2 turns sounds into a <b>mel spectrogram</b>. HiFi-GAN turns a mel spectrogram into audio. The mel is the only thing they share, so it has to mean the same to both.', set: { make: 'tacotron', band: 8 }, focus: ['flow'] },
    { title: 'A mel is only numbers', text: 'Each frame is 80 numbers, one for each frequency band. Nothing in the file says which band is which frequency. The writer and the reader each assume it.' },
    { title: 'Same band, different frequency', text: 'The Tacotron 2 recipe spreads its bands over 125 to 7600 Hz. HiFi-GAN assumes 0 to 8000 Hz. Follow one line: energy written into it comes out somewhere else. Drag the handle to try other bands.', set: { make: 'tacotron', band: 8 } },
    { title: 'Where does it hurt most?', text: 'Both ends move. Which part of speech is pushed furthest, as a share of its own frequency?',
      ask: { options: ['The lows', 'The middle', 'The highs'], right: 0, set: { band: 2 }, why: 'The lowest bands slide down by five semitones or more, and that is where a voice has its pitch. Near band 58 the two scales cross, and the top moves up by less than one.' } },
    { title: 'Agree on one setting', text: 'Write the mels with HiFi-GAN’s settings and every line is straight. This is the first test in the build: the two mels must match before you train anything.', set: { make: 'hifigan', band: 8 } },
  ],
  source: 'FastSpeech 2 §3.1 follows Tacotron 2 (§2.1 and §2.2: 125 Hz to 7.6 kHz, floor 0.01). HiFi-GAN: official config (0 to 8000 Hz) and code (floor 1e-5). Band centres use the Slaney mel scale, the default in librosa, which HiFi-GAN’s code calls. Neither paper names its scale.',

  draw(k, s, { w, h, narrow }) {
    const pad = narrow ? 12 : 26, set = made(s), same = s.make === 'hifigan';
    // the flow
    const items = [['Sounds', 'flow:in'], ['FastSpeech 2', 'flow:fs'], ['Mel', 'flow:mel'], ['HiFi-GAN', 'flow:hg'], ['Audio', 'flow:out']];
    if (narrow) {
      const nw = (w - pad * 2 - 28) / 3, spots = [[0, 0], [1, 0], [2, 0], [2, 1], [1, 1]].map(([c, r]) => [pad + c * (nw + 14), 18 + r * 62]);
      items.forEach(([label, key], i) => k.node(key, { x: spots[i][0], y: spots[i][1], w: nw, h: 40, label, active: i === 2, delay: i * 120 }));
      k.wire('flow:w0', { from: [spots[0][0] + nw, 38], to: [spots[1][0], 38], side: 'x', flow: true }); k.wire('flow:w1', { from: [spots[1][0] + nw, 38], to: [spots[2][0], 38], side: 'x', flow: true });
      k.wire('flow:w2', { from: [spots[2][0] + nw / 2, 58], to: [spots[3][0] + nw / 2, 80], side: 'y', flow: true }); k.wire('flow:w3', { from: [spots[3][0], 100], to: [spots[4][0] + nw, 100], side: 'x', flow: true });
    } else {
      const nw = 108, gap = (w - pad * 2 - nw * 5) / 4;
      items.forEach(([label, key], i) => {
        k.node(key, { x: pad + i * (nw + gap), y: 22, w: nw, h: 44, label, active: i === 2, delay: i * 120 });
        if (i) k.wire(`flow:w${i}`, { from: [pad + i * (nw + gap) - gap, 44], to: [pad + i * (nw + gap), 44], side: 'x', flow: true, delay: i * 120 });
      });
    }
    if (!narrow && s.step >= 1) k.wire('open', { from: [w / 2, 66], to: [w / 2, h - 252], side: 'y', tone: 'soft' });
    // two scales: the writer's bands above, the reader's below, on one frequency axis
    const y1 = h - 236, y2 = h - 84, X = f => pad + (w - pad * 2) * mel(f) / mel(8000);
    k.text('scale:a', { x: pad, y: y1 - 26, text: narrow ? 'As written' : `As written: ${set.name}, ${set.lo} to ${set.hi} Hz`, size: 12.5, weight: 600 });
    k.text('scale:b', { x: pad, y: y2 + 30, text: narrow ? 'As read' : `As read: ${LEFT.name}, ${LEFT.lo} to ${LEFT.hi} Hz`, size: 12.5, weight: 600 });
    for (let b = 1; b <= 80; b++) {
      const a = X(centre(set.lo, set.hi, b)), c = X(centre(LEFT.lo, LEFT.hi, b)), on = b === s.band;
      k.line(`join:${b}`, { x1: a, y1: y1 + 9, x2: c, y2: y2 - 9, stroke: same ? 'teal' : 'coral', sw: on ? 3 : 1, opacity: s.step === 0 ? 0 : on ? 1 : .28, delay: b * 6 });
      k.rect(`tick:a${b}`, { x: a - 1.25, y: y1 - 9, w: 2.5, h: 18, r: 1.25, fill: on ? 'ink' : 'soft', opacity: on ? 1 : .7, delay: b * 6 });
      k.rect(`tick:b${b}`, { x: c - 1.25, y: y2 - 9, w: 2.5, h: 18, r: 1.25, fill: on ? 'ink' : 'soft', opacity: on ? 1 : .7, delay: b * 6 });
    }
    for (const f of [500, 1000, 2000, 4000, 8000]) k.text(`scale:${f}`, { x: X(f), y: h - 22, text: f < 1000 ? '500 Hz' : `${f / 1000} kHz`, size: 11, anchor: f === 8000 ? 'end' : 'middle', fill: 'faint' });
    if (s.step >= 1) k.handle('grab', { name: 'band', min: 1, max: 80, label: 'Band to follow', format: v => `band ${v}`, tone: same ? 'teal' : 'coral', at: b => ({ x: X(centre(set.lo, set.hi, b)), y: y1 }) });
  },
});
