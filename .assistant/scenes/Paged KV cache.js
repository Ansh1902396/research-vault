// 64 slots of GPU memory. One slot holds the KV cache of one token. Every token keeps its identity, so re-cutting memory moves the tokens themselves.
const SLOTS = 64, COLS = 16;
const REQ = [['A', 5, 11], ['B', 3, 7], ['C', 7, 15], ['D', 2, 7], ['E', 4, 7], ['F', 6, 12], ['G', 3, 10], ['H', 5, 9]]; // name, prompt tokens, final length
const TONE = { A: 'blue', B: 'violet', C: 'teal', D: 'coral', E: 'blue', F: 'violet', G: 'teal', H: 'coral', P: 'teal', 1: 'blue', 2: 'violet' };
const need = (len, B) => Math.ceil(len / B);

// First come, first served. A block is taken only when a token needs it. If none is free, the latest arrival is evicted whole.
function serve(B, now) {
  const free = Array.from({ length: SLOTS / B }, (_, i) => i);
  const all = REQ.map(([id, prompt, total], n) => ({ id, n, len: prompt, total, blocks: [], state: 'waiting' }));
  const take = () => free.shift();
  const give = r => { free.push(...r.blocks); free.sort((a, b) => a - b); r.blocks = []; };
  const running = () => all.filter(r => r.state === 'running');
  const admit = () => { for (const r of all) { if (r.state !== 'waiting' && r.state !== 'evicted') continue; if (need(r.len, B) > free.length) break; while (r.blocks.length < need(r.len, B)) r.blocks.push(take()); r.state = 'running'; } };
  admit();
  for (let t = 1; t <= now; t++) {
    running().filter(r => r.len >= r.total).forEach(r => { give(r); r.state = 'done'; });
    for (const r of running()) {
      if (r.state !== 'running') continue;
      if (need(r.len + 1, B) > r.blocks.length) {
        if (!free.length) { const last = running().pop(); give(last); last.state = 'evicted'; if (last === r) continue; }
        r.blocks.push(take());
      }
      r.len++;
    }
    admit();
  }
  const tokens = [];
  running().forEach(r => { for (let i = 0; i < r.len; i++) tokens.push({ key: `${r.id}:${i}`, id: r.id, slot: r.blocks[Math.floor(i / B)] * B + i % B }); });
  return { all, running: running(), tokens, owned: running().flatMap(r => r.blocks.map(b => ({ b, id: r.id }))) };
}

// Two answers to one 7-token prompt. Full prompt blocks stay shared; the half-full one is copied when the first answer writes.
function share(B, now) {
  const P = 7, tokens = [], owned = [], count = need(P, B); let next = count;
  for (let i = 0; i < P; i++) tokens.push({ key: `P:${i}`, id: 'P', slot: i });
  for (let b = 0; b < count; b++) owned.push({ b, id: 'P', both: now === 0 || (b + 1) * B <= P });
  if (now > 0) {
    const part = P % B, base = P - part, map = { 1: {}, 2: {} };
    if (part) {
      map[1][count - 1] = next++; map[2][count - 1] = count - 1;
      owned.push({ b: map[1][count - 1], id: '1' });
      for (let i = base; i < P; i++) tokens.push({ key: `copy:${i}`, id: 'P', slot: map[1][count - 1] * B + i % B, born: i });
    }
    for (let i = P; i < P + now; i++) for (const a of ['1', '2']) {
      const l = Math.floor(i / B);
      if (map[a][l] === undefined) { map[a][l] = next++; owned.push({ b: map[a][l], id: a }); }
      tokens.push({ key: `answer${a}:${i}`, id: a, slot: map[a][l] * B + i % B });
    }
  }
  return { tokens, owned, blocks: next, apart: 2 * need(P + now, B) };
}
const sharing = s => s.step === 5;

explainer({
  kicker: 'PagedAttention',
  question: 'Why do small blocks let more requests fit in the same GPU?',
  alt: 'A grid of 64 memory slots holding the tokens of up to eight requests. Controls change the block size and the time, and the tokens move to where they would be stored.',
  height: 356, state: { block: 16, now: 0 },
  controls: [{ name: 'block', label: 'Block size', options: [{ value: 16, label: '16 (whole row)' }, { value: 8, label: '8' }, { value: 4, label: '4' }, { value: 2, label: '2' }, { value: 1, label: '1' }] }],
  tiles: s => {
    const v = sharing(s) ? share(s.block, s.now) : serve(s.block, s.now), empty = v.owned.length * s.block - v.tokens.length;
    return sharing(s)
      ? [{ label: 'Blocks used', value: v.blocks, format: x => Math.round(x), note: 'with sharing' }, { label: 'Blocks if copied', value: v.apart, format: x => Math.round(x), note: 'each answer alone' }, { label: 'Reserved, empty', value: empty, format: x => Math.round(x), note: 'slots' }]
      : [{ label: 'Running', value: v.running.length, format: x => Math.round(x), note: 'of 8 requests' }, { label: 'Tokens held', value: v.tokens.length, format: x => Math.round(x), note: 'of 64 slots' }, { label: 'Reserved, empty', value: empty, format: x => Math.round(x), note: 'slots' }];
  },
  steps: [
    { title: 'The old way: a full row each', text: 'Each square is room for one token’s <b>KV cache</b>, the memory a model keeps for every token it has read or written. Nobody knows how long an answer will be, so each request reserves the maximum: 16 slots. Four requests fill the memory and most of it is empty.', set: { block: 16, now: 0 } },
    { title: 'Cut the memory into blocks', text: 'Now cut the same 64 slots into blocks of 4 and hand one out only when a token needs it. How many of the 8 requests can run?', set: { block: 16, now: 0 },
      ask: { options: ['4', '6', 'All 8'], right: 2, set: { block: 4 }, why: 'They need 12 of the 16 blocks. Each request now wastes less than one block, instead of most of a row.' } },
    { title: 'Blocks land anywhere', text: 'Drag the ringed point to write more tokens. A request’s next block is whichever one is free, so its tokens scatter. A small <b>block table</b> remembers the order, and the attention code looks it up.', set: { block: 4, now: 2 } },
    { title: 'Memory can now run out', text: 'Nothing was reserved, so growing requests can collide. At step 3 no block is free, and the latest arrival, H, is <b>evicted</b> whole. It comes back later, by copying it from CPU memory or computing it again.', set: { block: 4, now: 3 } },
    { title: 'How small should a block be?', text: 'Try 1: almost no slot is wasted. But the GPU reads tiny blocks slowly, and in the paper sizes 1 to 4 were clearly slower. Too large, and the empty slots return. The paper settled on <b>16 tokens</b>, for requests of up to 2048.', set: { block: 1, now: 2 } },
    { title: 'One prompt, two answers', text: 'P is a 7-token prompt with two answers, 1 and 2. The outlined block is stored once and used by both. The half-full one was copied when answer 1 wrote into it: <b>copy-on-write</b>. Try a block size of 16 and the saving is gone.', set: { block: 4, now: 3 } },
  ],
  source: 'Kwon et al., §3.1, §4.2 to §4.5, §7.2, Figures 3, 6, 8 and 18b. Simplified: 64 slots, 8 made-up requests of at most 16 tokens, one token per step for everyone, and the lowest free block is taken first. Placement, eviction and all counts are computed.',

  draw(k, s, { w, narrow }) {
    const pad = narrow ? 14 : 26, cw = (w - pad * 2) / COLS, rh = 42, top = 36, B = s.block;
    const at = slot => ({ x: pad + (slot % COLS) * cw, y: top + Math.floor(slot / COLS) * rh });
    const v = sharing(s) ? share(B, s.now) : serve(B, s.now);
    k.text('title', { x: pad, y: 20, text: sharing(s) ? 'GPU memory: one prompt, two answers' : 'GPU memory: 64 slots', size: 12.5, weight: 600 });
    for (let i = 0; i < SLOTS; i++) { const p = at(i); k.rect(`slot:${i}`, { x: p.x + 2, y: p.y + 3, w: cw - 4, h: rh - 8, r: 3, fill: 'line', opacity: .35 }); }
    for (let b = 0; b < SLOTS / B; b++) {
      const p = at(b * B), own = v.owned.find(o => o.b === b);
      k.rect(`block:${B}:${b}`, { x: p.x + .5, y: p.y + 1, w: cw * B - 1, h: rh - 4, r: 5, fill: 'none', stroke: own ? (own.both ? 'amber' : TONE[own.id]) : 'line', sw: own ? (own.both ? 3 : 1.6) : 1 });
    }
    v.tokens.forEach((t, i) => {
      const p = at(t.slot), born = t.born === undefined ? null : at(t.born), box = { w: cw - 6, h: rh - 10 };
      k.rect(`token:${t.key}`, { x: p.x + 3, y: p.y + 4, ...box, r: 3, fill: TONE[t.id], opacity: .85, delay: i * 5, ...(born ? { from: { x: born.x + 3, y: born.y + 4, ...box } } : {}) });
      k.text(`token:name:${t.key}`, { x: p.x + cw / 2, y: p.y + rh / 2 + 3, text: t.id, size: narrow ? 10 : 12, weight: 600, anchor: 'middle', fill: 'card', delay: i * 5 });
    });
    const qy = top + 4 * rh + 26;
    if (!sharing(s)) {
      const list = st => v.all.filter(r => r.state === st).map(r => r.id).join(' ') || 'none';
      const third = (w - pad * 2) / 3;
      [['waiting', 'Waiting'], ['evicted', 'Evicted'], ['done', 'Finished']].forEach(([st, name], i) => k.text(`queue:${st}`, { x: pad + i * third, y: qy, text: `${name}: ${list(st)}`, size: 12.5, weight: st === 'evicted' && list(st) !== 'none' ? 700 : 400 }));
    } else k.text('queue:share', { x: pad, y: qy, text: 'P prompt, 1 and 2 the answers', size: 12.5 });
    const ty = qy + 72, last = 8, x0 = pad + 34, dx = (w - 2 * pad - 68) / last;
    k.text('time:title', { x: pad, y: qy + 28, text: 'Tokens written since the start', size: 12.5, weight: 600 });
    k.line('time:axis', { x1: x0, y1: ty, x2: x0 + last * dx, y2: ty });
    for (let i = 0; i <= last; i++) k.dot(`time:${i}`, { x: x0 + i * dx, y: ty, r: 2.5, fill: 'faint' });
    k.handle('time:pick', { name: 'now', min: 0, max: last, step: 1, label: 'Tokens written since the start', format: x => `${x}`, tone: s.step === 2 ? 'amber' : 'ink', at: x => ({ x: x0 + x * dx, y: ty }) });
  },
});
