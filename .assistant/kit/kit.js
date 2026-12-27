// The motion kit. A scene says where things are; the kit keeps each thing's identity and moves it there.
'use strict';
function explainer(spec) {
  const SVG = 'http://www.w3.org/2000/svg', calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const el = (tag, attrs = {}, ...kids) => { const n = document.createElement(tag); for (const k in attrs) k === 'class' ? n.className = attrs[k] : k in n && k !== 'style' ? n[k] = attrs[k] : n.setAttribute(k, attrs[k]); n.append(...kids); return n; };
  const sv = (tag, attrs = {}) => { const n = document.createElementNS(SVG, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); return n; };
  const color = c => !c ? 'none' : /^[a-z-]+$/.test(c) && c !== 'none' && c !== 'transparent' ? `var(--${c})` : c;
  const state = { ...spec.state, step: 0, beat: 0 };

  // ---- page ----
  const svg = sv('svg', { role: 'group', 'aria-label': spec.alt || spec.question }), scene = sv('g'), top = sv('g');
  svg.append(scene, top);
  const tiles = el('div', { class: 'tiles' }), controls = el('div', { class: 'controls' }), bars = el('div', { class: 'bars' });
  const title = el('h2'), text = el('p'), answers = el('div', { class: 'answers' });
  const words = el('div', { class: 'words', 'aria-live': 'polite' }, title, text, answers);
  const back = el('button', { textContent: 'Back' }), next = el('button', { class: 'main', textContent: 'Next' }), play = el('button', { class: 'play', textContent: 'Play' });
  const page = el('main', {}, el('div', { class: 'kicker', textContent: spec.kicker }), el('h1', { textContent: spec.question }));
  const stage = el('div', { class: 'stage' }); stage.append(svg);
  page.append(stage);
  if (spec.tiles) page.append(tiles);
  if (spec.controls?.length) page.append(controls);
  page.append(el('section', { class: 'story' }, bars, words, el('div', { class: 'foot' }, back, next, play)), el('p', { class: 'source', textContent: spec.source }));
  document.body.append(page);

  // ---- motion: every number is a critically damped spring, so any change can be interrupted ----
  const things = new Map();
  let order = [], fresh = false, turning = false, running = 0, last = 0, still = true, focus = null, W = 0, H = 0;
  const NUM = { rect: ['x', 'y', 'w', 'h', 'r', 'opacity', 'sw'], dot: ['x', 'y', 'r', 'opacity', 'sw'], text: ['x', 'y', 'size', 'opacity', 'value'], line: ['x1', 'y1', 'x2', 'y2', 'opacity', 'sw'], wire: ['x1', 'y1', 'x2', 'y2', 'opacity'], curve: ['opacity', 'sw'], html: ['value'], handle: ['x', 'y', 'opacity'] };
  const BASE = { opacity: 1, r: 0, sw: 0, size: 13 };

  function put(type, key, p) {
    let t = things.get(key);
    const nums = NUM[type], to = {};
    for (const n of nums) { const v = p[n] ?? BASE[n]; if (v !== undefined) to[n] = v; }
    if (type !== 'html' && focus && !focus.includes(key.split(':')[0]) && type !== 'handle') to.opacity *= .14;
    if (p.points) p.points.forEach((v, i) => { to['p' + i] = v; });
    if (!t) {
      t = { type, key, node: p.node || make(type), cur: { ...to }, vel: {}, to };
      if (type !== 'html') { t.cur.opacity = 0; Object.assign(t.cur, p.from); }
      things.set(key, t); fresh = true;
      t.wait = turning && !still ? performance.now() + (p.delay || 0) : 0;
    } else {
      if (p.points && t.count !== p.points.length) resample(t, p.points.length);
      let changed = false;
      for (const n in to) if (to[n] !== t.to[n]) changed = true;
      // Delays stagger a step's entrance. A change made by hand is followed at once.
      if (changed) t.wait = turning && p.delay ? performance.now() + p.delay : 0;
      t.to = to; t.leaving = false;
      for (const n in to) t.cur[n] ??= to[n];
    }
    t.count = p.points?.length; t.p = p; t.speed = p.speed || 11;
    paint(t);
    order.push(t);
  }
  function resample(t, count) {
    const a = []; for (let i = 0; i < t.count; i++) { a.push(t.cur['p' + i]); delete t.cur['p' + i]; delete t.vel['p' + i]; }
    const m = a.length / 2, n = count / 2;
    for (let i = 0; i < n; i++) { const f = n < 2 ? 0 : i * (m - 1) / (n - 1), j = Math.min(m - 2, Math.floor(f)), u = f - j; for (const d of [0, 1]) t.cur['p' + (2 * i + d)] = m < 2 ? a[d] : a[2 * j + d] * (1 - u) + a[2 * j + 2 + d] * u; }
  }
  function make(type) {
    if (type === 'wire') { const g = sv('g'); g.append(sv('path', { fill: 'none' }), sv('path', { fill: 'none', class: 'flow' }), sv('circle'), sv('path')); return g; }
    return sv({ rect: 'rect', dot: 'circle', text: 'text', line: 'line', curve: 'path' }[type]);
  }
  function paint(t) { // colours and words change at once; CSS softens the colours
    const { p, node } = t;
    if (t.type === 'html' || t.type === 'handle') return;
    if (t.type === 'wire') {
      const c = color(p.tone || 'blue'), [base, flow, ring, head] = node.children;
      base.setAttribute('stroke', c); base.setAttribute('stroke-width', 1.6); base.setAttribute('opacity', p.flow ? .4 : 1);
      flow.setAttribute('stroke', c); flow.setAttribute('stroke-width', 4); flow.style.display = p.flow && !calm ? '' : 'none';
      ring.setAttribute('r', 3.2); ring.setAttribute('fill', 'var(--stage)'); ring.setAttribute('stroke', c); ring.setAttribute('stroke-width', 1.6); head.setAttribute('fill', c);
      return;
    }
    node.setAttribute('fill', color(p.fill ?? (t.type === 'text' ? 'ink' : t.type === 'curve' || t.type === 'line' ? 'none' : 'soft')));
    if (p.stroke) node.setAttribute('stroke', color(p.stroke)); else node.removeAttribute('stroke');
    if (p.dash) node.setAttribute('stroke-dasharray', p.dash); else node.removeAttribute('stroke-dasharray');
    node.setAttribute('class', p.class || '');
    if (t.type === 'curve') { node.setAttribute('stroke-linejoin', 'round'); node.setAttribute('stroke-linecap', 'round'); }
    if (t.type === 'text') { node.setAttribute('text-anchor', p.anchor || 'start'); node.setAttribute('font-weight', p.weight || 400); if (p.value === undefined) node.textContent = p.text; }
  }
  const round = v => Math.round(v * 100) / 100;
  function apply(t) {
    const { cur: c, node, p } = t, a = (k, v) => node.setAttribute(k, round(v));
    if (t.type === 'html') { node.textContent = (p.format || String)(c.value); return; }
    node.setAttribute('opacity', round(Math.max(0, Math.min(1, c.opacity))));
    if (t.type === 'rect') { a('x', c.x); a('y', c.y); a('width', Math.max(0, c.w)); a('height', Math.max(0, c.h)); a('rx', c.r); a('stroke-width', c.sw); }
    else if (t.type === 'dot') { a('cx', c.x); a('cy', c.y); a('r', Math.max(0, c.r)); a('stroke-width', c.sw); }
    else if (t.type === 'text') { a('x', c.x); a('y', c.y); a('font-size', c.size); if (p.value !== undefined) node.textContent = (p.format || String)(c.value); }
    else if (t.type === 'line') { a('x1', c.x1); a('y1', c.y1); a('x2', c.x2); a('y2', c.y2); a('stroke-width', c.sw || 1); }
    else if (t.type === 'handle') node.setAttribute('transform', `translate(${round(c.x)} ${round(c.y)})`);
    else if (t.type === 'curve') { let d = ''; for (let i = 0; i < t.count; i += 2) d += `${i ? 'L' : 'M'}${round(c['p' + i])} ${round(c['p' + (i + 1)])}`; node.setAttribute('d', d + (p.closed ? 'Z' : '')); a('stroke-width', c.sw || (p.stroke ? 2 : 0)); }
    else if (t.type === 'wire') {
      const { x1, y1, x2, y2 } = c, side = p.side || (Math.abs(x2 - x1) > Math.abs(y2 - y1) ? 'x' : 'y'), [base, flow, ring, head] = node.children;
      const sx = Math.sign(x2 - x1) || 1, sy = Math.sign(y2 - y1) || 1, s = side === 'x' ? sx : sy;
      const ex = side === 'x' ? x2 - s * 6 : x2, ey = side === 'x' ? y2 : y2 - s * 6;
      const b = p.bend ?? .5, m = side === 'x' ? x1 + (ex - x1) * b : y1 + (ey - y1) * b, near = Math.min(b, 1 - b); // bend: how far along the wire turns
      const r = Math.min(10, side === 'x' ? Math.abs(ex - x1) * near : Math.abs(x2 - x1) / 2, side === 'x' ? Math.abs(y2 - y1) / 2 : Math.abs(ey - y1) * near);
      const d = side === 'x'
        ? `M${x1} ${y1}H${m - sx * r}Q${m} ${y1} ${m} ${y1 + sy * r}V${y2 - sy * r}Q${m} ${y2} ${m + sx * r} ${y2}H${ex}`
        : `M${x1} ${y1}V${m - sy * r}Q${x1} ${m} ${x1 + sx * r} ${m}H${x2 - sx * r}Q${x2} ${m} ${x2} ${m + sy * r}V${ey}`;
      base.setAttribute('d', d); flow.setAttribute('d', d); ring.setAttribute('cx', x1); ring.setAttribute('cy', y1);
      head.setAttribute('d', side === 'x' ? `M${x2} ${y2}l${-s * 8} -4.5v9z` : `M${x2} ${y2}l-4.5 ${-s * 8}h9z`);
    }
  }
  function frame(now) {
    const dt = Math.min(.1, (now - last) / 1000 || .016); last = now;
    let busy = false;
    for (const t of things.values()) {
      if (t.wait > now) { busy = true; continue; }
      let moved = false;
      for (const n in t.to) {
        const goal = t.to[n], d = t.cur[n] - goal; let v = t.vel[n] || 0;
        if (Math.abs(d) < .004 && Math.abs(v) < .02) { if (t.cur[n] !== goal) { t.cur[n] = goal; moved = true; } t.vel[n] = 0; continue; }
        const w = t.speed, k = (v + w * d) * dt, e = Math.exp(-w * dt);
        t.vel[n] = (v - w * k) * e; t.cur[n] = goal + (d + k) * e; moved = true;
      }
      if (moved) { apply(t); busy = true; }
      if (t.leaving && !moved) { t.node.remove(); things.delete(t.key); }
    }
    running = busy ? requestAnimationFrame(frame) : 0;
  }
  function wake() { if (!running) { last = performance.now(); running = requestAnimationFrame(frame); } }
  function settle() { // jump to where everything is going
    for (const t of things.values()) { if (t.leaving) { t.node.remove(); things.delete(t.key); continue; } Object.assign(t.cur, t.to); t.vel = {}; t.wait = 0; apply(t); }
  }

  // ---- what a scene can draw ----
  const pen = document.createElement('canvas').getContext('2d');
  const width = (s, size = 13, weight = 500) => { pen.font = `${weight} ${size}px system-ui, -apple-system, sans-serif`; return pen.measureText(s).width; };
  const k = {
    rect: (key, p) => put('rect', key, p), dot: (key, p) => put('dot', key, p), text: (key, p) => put('text', key, p), line: (key, p) => put('line', key, { sw: 1, stroke: 'line', ...p }),
    curve: (key, p) => put('curve', key, { ...p, points: p.points.flat() }), wire: (key, p) => put('wire', key, { ...p, x1: p.from[0], y1: p.from[1], x2: p.to[0], y2: p.to[1], from: undefined }), width,
    node(key, { x, y, w = 96, h = 56, label, value, format, tone = 'blue', active, from, delay, fill }) {
      const mid = x + w / 2, both = label !== undefined && value !== undefined, at = from && { x: from.x + w / 2, y: from.y + h / 2 };
      k.rect(key, { x, y, w, h, r: 12, fill: active ? 'amber' : fill || 'card', stroke: active ? 'amber' : 'line', sw: 1, class: 'box', from, delay });
      if (label !== undefined) k.text(`${key}:label`, { x: mid, y: both ? y + h * .3 : y + h / 2, text: label, size: Math.max(11, Math.min(1, (w - 16) / width(label, 13.5, 600)) * (both ? 11.5 : 13.5)), weight: 600, anchor: 'middle', fill: active ? 'on-amber' : both ? tone : 'ink', from: at, delay });
      if (value !== undefined) k.text(`${key}:value`, { x: mid, y: label === undefined ? y + h / 2 : y + h * .67, ...(typeof value === 'number' ? { value, format } : { text: value }), size: 20, anchor: 'middle', class: 'serif', fill: active ? 'on-amber' : 'ink', from: at, delay });
    },
    chip(key, { x, y, text, tone = 'blue', anchor = 'middle', delay, from }) {
      const w = width(text, 13, 600) + 24, left = anchor === 'middle' ? x - w / 2 : anchor === 'end' ? x - w : x;
      k.rect(key, { x: left, y: y - 15, w, h: 30, r: 10, fill: `color-mix(in srgb, var(--${tone}) 14%, var(--card))`, stroke: `color-mix(in srgb, var(--${tone}) 45%, var(--card))`, sw: 1, delay, from });
      k.text(`${key}:text`, { x: left + w / 2, y, text, size: 13, weight: 600, anchor: 'middle', fill: 'ink', delay });
    },
    // A point the reader drags. `at(value)` says where it sits for each value of state[name]; the kit works out the reverse.
    handle(key, { name, min, max, step = 1, at, label, format = String, tone = 'blue' }) {
      let t = things.get(key);
      const read = () => t.info, { x, y } = at(state[name]);
      if (!t) {
        const g = sv('g', { class: 'handle', role: 'slider', tabindex: 0 });
        g.append(sv('circle', { r: 24, fill: 'transparent' }), sv('circle', { r: 14, class: 'halo', fill: color(tone) }), sv('circle', { r: 7, fill: '#fff', stroke: color(tone), 'stroke-width': 4 }));
        top.append(g);
        const nudge = by => { const i = read(); stop(); set({ [name]: snap(state[name] + by * i.step, i) }); };
        g.onkeydown = e => { const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key]; if (by) { e.preventDefault(); e.stopPropagation(); nudge(by); } };
        g.onpointerdown = e => {
          e.preventDefault(); g.focus({ preventScroll: true }); stop();
          const move = ev => {
            const box = svg.getBoundingClientRect(), px = (ev.clientX - box.left) * W / box.width, py = (ev.clientY - box.top) * H / box.height, i = read();
            let best = state[name], near = Infinity;
            for (let v = i.min; v <= i.max + 1e-9; v += i.step) { const q = i.at(snap(v, i)), d = (q.x - px) ** 2 + (q.y - py) ** 2; if (d < near) { near = d; best = snap(v, i); } }
            if (best !== state[name]) set({ [name]: best });
          };
          const up = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); };
          addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up);
        };
        put('handle', key, { node: g, x, y, speed: 28 });
        t = things.get(key);
      } else put('handle', key, { node: t.node, x, y, speed: 28 });
      t.node.children[1].setAttribute('fill', color(tone)); t.node.children[2].setAttribute('stroke', color(tone));
      t.info = { min, max, step, at };
      for (const [a, v] of Object.entries({ 'aria-label': label, 'aria-valuemin': min, 'aria-valuemax': max, 'aria-valuenow': state[name], 'aria-valuetext': format(state[name]) })) t.node.setAttribute(a, v);
    },
  };
  const snap = (v, { min, max, step }) => +Math.max(min, Math.min(max, min + Math.round((v - min) / step) * step)).toFixed(6);

  function draw() {
    if (!W) return;
    order = []; fresh = false; focus = spec.steps[state.step].focus || null;
    spec.draw(k, state, { w: W, h: H, narrow: W < 520 });
    spec.tiles && spec.tiles(state).forEach((t, i) => {
      let box = tiles.children[i];
      if (!box) { box = el('div', { class: 'tile' }, el('span'), el('b'), el('small')); tiles.append(box); }
      box.children[0].textContent = t.label; box.children[2].textContent = t.note || '';
      if (typeof t.value === 'number') put('html', `tile${i}`, { node: box.children[1], value: t.value, format: t.format }); else { things.delete(`tile${i}`); box.children[1].textContent = t.value; }
    });
    const kept = new Set(order);
    for (const t of things.values()) if (!kept.has(t)) {
      if (t.type === 'html') { things.delete(t.key); continue; }
      t.leaving = true; t.wait = 0; t.to = { ...t.to, opacity: 0, ...t.p.exit };
    }
    if (fresh) for (const t of order) if (t.type !== 'html' && t.type !== 'handle') scene.append(t.node);
    for (const sync of syncs) sync();
    if (still || calm) settle(); else { for (const t of order) if (!t.drawn) { apply(t); t.drawn = true; } wake(); }
  }
  function set(change) { document.documentElement.classList.remove('still'); Object.assign(state, change); draw(); }

  // ---- controls ----
  const syncs = [];
  for (const c of spec.controls || []) {
    if (c.options) {
      const buttons = c.options.map(o => { const b = el('button', { type: 'button', textContent: o.label ?? o.value }); b.onclick = () => { stop(); set({ [c.name]: o.value }); }; return b; });
      controls.append(el('div', { class: 'control pills', role: 'group', 'aria-label': c.label }, el('header', {}, c.label), el('div', { class: 'options' }, ...buttons)));
      syncs.push(() => buttons.forEach((b, i) => b.setAttribute('aria-pressed', state[c.name] === c.options[i].value)));
    } else {
      const input = el('input', { type: 'range', min: c.min, max: c.max, step: c.step || 1, 'aria-label': c.label }), out = el('output');
      const ruler = el('div', { class: 'ruler' }, input); ruler.style.setProperty('--ticks', Math.min(30, Math.round((c.max - c.min) / (c.step || 1))));
      input.oninput = () => { stop(); set({ [c.name]: +input.value }); };
      controls.append(el('div', { class: 'control' }, el('header', {}, c.label, out), ruler));
      syncs.push(() => { input.value = state[c.name]; out.textContent = (c.format || String)(state[c.name]); input.setAttribute('aria-valuetext', out.textContent); });
    }
  }

  // ---- story ----
  const HOLD = spec.hold || 7000; let timer = 0;
  const dots = spec.steps.map((s, i) => { const b = el('button', { type: 'button', 'aria-label': `Step ${i + 1}: ${s.title}` }, el('i')); b.onclick = () => { stop(); go(i); }; bars.append(b); return b; });
  function go(i) {
    const s = spec.steps[i]; state.step = i;
    title.textContent = s.title; text.innerHTML = s.text; answers.replaceChildren();
    if (s.ask) s.ask.options.forEach((o, j) => {
      const b = el('button', { type: 'button', textContent: o });
      b.onclick = () => { stop(); [...answers.children].forEach((x, n) => { x.disabled = true; if (n === s.ask.right) x.className = 'right'; else if (n === j) x.className = 'wrong'; }); text.innerHTML = `<b>${j === s.ask.right ? 'Yes.' : 'Not quite.'}</b> ${s.ask.why}`; if (s.ask.set) set(s.ask.set); };
      answers.append(b);
    });
    dots.forEach((b, j) => { b.className = j < i ? 'done' : j === i ? `now${timer ? ' timed' : ''}` : ''; b.setAttribute('aria-current', j === i ? 'step' : 'false'); });
    back.disabled = i === 0; next.disabled = i === spec.steps.length - 1;
    turning = true; set(s.set || {}); turning = false;
  }
  function stop() { clearTimeout(timer); timer = 0; play.textContent = 'Play'; dots.forEach(b => b.classList.remove('timed')); }
  function run(i) { timer = 1; go(i); clearTimeout(timer); const s = spec.steps[i]; if (i === spec.steps.length - 1 || s.ask) return void (timer = setTimeout(stop, HOLD)); timer = setTimeout(() => run(i + 1), HOLD); }
  document.documentElement.style.setProperty('--hold', `${HOLD}ms`);
  back.onclick = () => { stop(); go(state.step - 1); };
  next.onclick = () => { stop(); go(state.step + 1); };
  play.onclick = () => { if (timer) return stop(); play.textContent = 'Pause'; run(state.step === spec.steps.length - 1 ? 0 : state.step); };
  addEventListener('keydown', e => { if (e.target.matches?.('input, .handle')) return; if (e.key === 'ArrowRight' && !next.disabled) next.click(); if (e.key === 'ArrowLeft' && !back.disabled) back.click(); });
  if (spec.beat && !calm) setInterval(() => { if (!document.hidden) set({ beat: state.beat + 1 }); }, spec.beat);

  // ---- size and theme ----
  const dark = matchMedia('(prefers-color-scheme: dark)'), root = document.documentElement;
  if (!root.dataset.theme) { const match = () => { root.dataset.theme = dark.matches ? 'dark' : 'light'; }; match(); dark.addEventListener('change', match); }
  addEventListener('message', e => { if (e.source === parent && (e.data?.theme === 'dark' || e.data?.theme === 'light')) root.dataset.theme = e.data.theme; });
  new ResizeObserver(() => {
    const w = Math.round(stage.clientWidth);
    if (w && w !== W) { const first = !W; W = w; H = typeof spec.height === 'function' ? spec.height(w) : spec.height || 360; svg.setAttribute('viewBox', `0 0 ${W} ${H}`); still = !first; first ? go(0) : draw(); still = false; }
  }).observe(stage);
  if (parent !== window) new ResizeObserver(() => parent.postMessage({ explainerHeight: Math.ceil(page.getBoundingClientRect().height) }, '*')).observe(page);

  // ---- self-check: walks every step and reports text that is cut off, too small or overlapping ----
  window.kit = {
    state, set, go, steps: spec.steps.length, settle() { document.documentElement.classList.add('still'); settle(); }, // for screenshots: also skips colour fades
    audit() {
      const found = [], was = state.step;
      spec.steps.forEach((s, i) => {
        go(i); settle();
        const texts = [...things.values()].filter(t => t.type === 'text' && !t.leaving && t.cur.opacity > .3 && t.node.textContent.trim()).map(t => ({ key: t.key, b: t.node.getBBox(), size: t.cur.size }));
        for (const { key, b, size } of texts) {
          if (b.x < -.5 || b.y < -.5 || b.x + b.width > W + .5 || b.y + b.height > H + .5) found.push(`step ${i + 1}: "${key}" runs outside the picture`);
          if (size < 10) found.push(`step ${i + 1}: "${key}" is smaller than 10px`);
        }
        texts.forEach((a, m) => texts.slice(m + 1).forEach(c => { const x = Math.min(a.b.x + a.b.width, c.b.x + c.b.width) - Math.max(a.b.x, c.b.x), y = Math.min(a.b.y + a.b.height, c.b.y + c.b.height) - Math.max(a.b.y, c.b.y); if (x > 1 && y > 3) found.push(`step ${i + 1}: "${a.key}" overlaps "${c.key}"`); }));
      });
      go(was);
      return found.length ? found : 'clean';
    },
  };
}
