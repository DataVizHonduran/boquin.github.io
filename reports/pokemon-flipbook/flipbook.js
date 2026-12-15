// Creature Flipbook — procedural original creatures drawn as a hand-sketched flipbook.
// Frame i of n: pencil gesture -> firm outline + features -> watercolor + hatching -> ink + highlights.

const FB = (() => {
  // ---------- seeded randomness ----------
  function fnv1a(str) {
    let h = 0x811c9dc5;
    for (const b of new TextEncoder().encode(str)) {
      h ^= b;
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h >>> 0;
  }
  function rng(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => x * x * (3 - 2 * x);

  function isoWeek(d = new Date()) {
    const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    const day = t.getUTCDay() || 7;
    t.setUTCDate(t.getUTCDate() + 4 - day);
    const y = t.getUTCFullYear();
    const w = Math.ceil(((t - Date.UTC(y, 0, 1)) / 864e5 + 1) / 7);
    return `${y}-W${String(w).padStart(2, "0")}`;
  }

  // ---------- geometry helpers (unit coords, creature ~ [-1,1]) ----------
  function blob(cx, cy, rx, ry, harm, N = 56) {
    const pts = [];
    for (let k = 0; k < N; k++) {
      const th = (k / N) * Math.PI * 2;
      let m = 1;
      for (const [f, a, p] of harm) m += a * Math.sin(f * th + p);
      pts.push([cx + Math.cos(th) * rx * m, cy + Math.sin(th) * ry * m]);
    }
    return pts;
  }
  const ellipse = (cx, cy, rx, ry, N = 32) => blob(cx, cy, rx, ry, [], N);
  function subdivide(pts, closed, times = 3) {
    // Chaikin smoothing
    for (let s = 0; s < times; s++) {
      const out = [];
      const L = pts.length;
      const lim = closed ? L : L - 1;
      if (!closed) out.push(pts[0]);
      for (let i = 0; i < lim; i++) {
        const p = pts[i], q = pts[(i + 1) % L];
        out.push([0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]]);
        out.push([0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]]);
      }
      if (!closed) out.push(pts[L - 1]);
      pts = out;
    }
    return pts;
  }
  const harmonics = (r, amp) => [2, 3, 4, 5].map((f) => [f, (r() - 0.5) * amp, r() * 6.28]);

  // ---------- species ----------
  const SYL = ["ba", "zu", "mi", "lo", "ka", "pip", "ru", "fen", "dra", "chu", "vo", "nix", "ta", "gle", "orb", "spri", "mo", "quil", "bun", "zap"];

  function species(seed) {
    const r = rng(seed);
    const pick = (a) => a[Math.floor(r() * a.length)];
    const hue = Math.floor(r() * 360);
    const sp = {
      seed,
      type: pick(["blob", "biped", "quad", "serpent"]),
      ears: pick(["pointy", "round", "horns", "antenna", "none"]),
      tail: pick(["bolt", "curl", "leaf", "flame", "none"]),
      wings: r() < 0.3,
      eyes: pick([2, 2, 2, 1, 3]),
      spots: r() < 0.55 ? 2 + Math.floor(r() * 4) : 0,
      color: `hsl(${hue},62%,62%)`,
      accent: `hsl(${(hue + 140 + Math.floor(r() * 80)) % 360},58%,58%)`,
      cheek: `hsl(${(hue + 330) % 360},80%,72%)`,
      name: "",
    };
    const n = 2 + Math.floor(r() * 2);
    for (let i = 0; i < n; i++) sp.name += pick(SYL);
    sp.name = sp.name[0].toUpperCase() + sp.name.slice(1);
    sp.parts = buildParts(sp, r);
    // pen order: body/head first, then features by order; each part gets a time slot ~ its stroke length
    sp.seq = sp.parts.filter((pt) => !pt.nolin).sort((a, b) => (b.core - a.core) || (a.order - b.order));
    let L = 0;
    for (const pt of sp.seq) {
      let len = 0;
      const q = pt.closed ? pt.pts.concat([pt.pts[0]]) : pt.pts;
      for (let k = 1; k < q.length; k++) len += Math.hypot(q[k][0] - q[k - 1][0], q[k][1] - q[k - 1][1]);
      pt.len = Math.max(len, 0.15); pt.start = L; L += pt.len;
    }
    sp.total = L;
    sp.parts.forEach((pt, k) => (pt.wseed = (seed ^ Math.imul(k + 1, 0x9e3779b1)) >>> 0));
    return sp;
  }

  // Part: {pts, closed, fill, core, order, shade, hl, width}
  function buildParts(sp, r) {
    const P = [];
    const add = (o) => P.push(Object.assign({ closed: true, fill: null, core: false, order: 0.5, shade: false, hl: false }, o));
    let body, head, face;

    if (sp.type === "blob") {
      body = { cx: 0, cy: 0.12, rx: 0.62 + r() * 0.15, ry: 0.55 + r() * 0.12 };
      head = body;
      face = { cx: 0, cy: -0.02, s: 0.9 };
    } else if (sp.type === "biped") {
      body = { cx: 0, cy: 0.38, rx: 0.42 + r() * 0.1, ry: 0.4 + r() * 0.08 };
      head = { cx: 0, cy: -0.3, rx: 0.42 + r() * 0.08, ry: 0.38 + r() * 0.06 };
      face = { cx: 0, cy: -0.28, s: 0.75 };
    } else if (sp.type === "quad") {
      body = { cx: 0.1, cy: 0.28, rx: 0.62 + r() * 0.12, ry: 0.32 + r() * 0.06 };
      head = { cx: -0.5, cy: -0.25, rx: 0.36, ry: 0.33 };
      face = { cx: -0.55, cy: -0.24, s: 0.65 };
    } else {
      body = { cx: 0.1, cy: 0.45, rx: 0.5, ry: 0.28 };
      head = { cx: -0.1, cy: -0.42, rx: 0.36, ry: 0.32 };
      face = { cx: -0.12, cy: -0.4, s: 0.65 };
    }
    const top = { x: head.cx, y: head.cy - head.ry };
    const back = { x: body.cx + body.rx * 0.85, y: body.cy };

    // wings (behind)
    if (sp.wings) {
      for (const s of [-1, 1]) {
        const wx = body.cx + s * body.rx * 0.6, wy = body.cy - body.ry * 0.6;
        const pts = subdivide([[wx, wy], [wx + s * 0.55, wy - 0.55], [wx + s * 0.75, wy - 0.15], [wx + s * 0.45, wy + 0.1]], true, 3);
        add({ pts, fill: sp.accent, order: 0.7 });
      }
    }
    // tail
    if (sp.tail !== "none") {
      const bx = back.x, by = back.y;
      let pts, closed = true, fill = sp.accent;
      if (sp.tail === "bolt") {
        pts = [[bx, by - 0.05], [bx + 0.25, by - 0.25], [bx + 0.18, by - 0.32], [bx + 0.5, by - 0.6], [bx + 0.3, by - 0.28], [bx + 0.36, by - 0.22], [bx + 0.05, by + 0.08]];
      } else if (sp.tail === "leaf") {
        pts = subdivide([[bx, by], [bx + 0.3, by - 0.15], [bx + 0.55, by - 0.55], [bx + 0.2, by - 0.4]], true, 3);
      } else if (sp.tail === "flame") {
        pts = subdivide([[bx, by + 0.05], [bx + 0.35, by - 0.05], [bx + 0.45, by - 0.35], [bx + 0.38, by - 0.6], [bx + 0.3, by - 0.38], [bx + 0.2, by - 0.5], [bx + 0.08, by - 0.2]], true, 3);
        fill = "hsl(28,95%,62%)";
      } else {
        pts = [];
        for (let k = 0; k <= 40; k++) {
          const a = k * 0.28, rad = 0.32 * (1 - k / 48);
          pts.push([bx + 0.25 + Math.cos(-a) * rad * 0.9,by - 0.25 + Math.sin(-a) * rad]);
        }
        pts.unshift([bx, by]);
        closed = false; fill = null;
      }
      add({ pts, closed, fill, order: 0.55, width: closed ? 1 : 2.4 });
    }
    // legs / feet (behind body)
    if (sp.type === "quad") {
      for (const dx of [-0.4, -0.15, 0.25, 0.5]) {
        const x = body.cx + dx * body.rx;
        add({ pts: subdivide([[x - 0.08, body.cy], [x + 0.08, body.cy], [x + 0.09, body.cy + body.ry + 0.22], [x - 0.09, body.cy + body.ry + 0.22]], true, 2), fill: sp.color, order: 0.2, shade: true });
      }
    } else if (sp.type !== "serpent") {
      for (const s of [-1, 1]) add({ pts: ellipse(body.cx + s * body.rx * 0.5, body.cy + body.ry * 0.95, 0.17, 0.09), fill: sp.color, order: 0.2 });
    }
    // ears / horns (behind head)
    if (sp.ears !== "none") {
      for (const s of [-1, 1]) {
        const ex = top.x + s * head.rx * 0.55, ey = top.y + head.ry * 0.25;
        let pts, closed = true, fill = sp.color;
        if (sp.ears === "pointy") pts = subdivide([[ex - s * 0.12, ey + 0.05], [ex + s * 0.15, ey - 0.45], [ex + s * 0.16, ey + 0.08]], true, 2);
        else if (sp.ears === "round") pts = ellipse(ex + s * 0.05, ey - 0.12, 0.17, 0.17);
        else if (sp.ears === "horns") { pts = subdivide([[ex - s * 0.06, ey], [ex + s * 0.22, ey - 0.3], [ex + s * 0.08, ey - 0.42], [ex + s * 0.07, ey + 0.02]], true, 2); fill = "hsl(40,40%,85%)"; }
        else { pts = subdivide([[ex - s * 0.05, ey], [ex + s * 0.05, ey - 0.3], [ex + s * 0.15, ey - 0.45]], false, 3); closed = false; fill = null; }
        add({ pts, closed, fill, order: 0.35, width: closed ? 1 : 1.8 });
        if (sp.ears === "antenna") add({ pts: ellipse(ex + s * 0.15, ey - 0.48, 0.06, 0.06, 16), fill: sp.accent, order: 0.4 });
      }
    }
    // serpent coil segments
    if (sp.type === "serpent") {
      add({ pts: blob(0.05, 0.05, 0.3, 0.3, harmonics(r, 0.05)), fill: sp.color, core: true, shade: true, hl: true });
    }
    // body + head (core)
    add({ pts: blob(body.cx, body.cy, body.rx, body.ry, harmonics(r, 0.08)), fill: sp.color, core: true, shade: true, hl: true });
    // spots (on body flanks, under belly patch)
    for (let k = 0; k < sp.spots; k++) {
      const side = k % 2 ? 1 : -1;
      add({ pts: ellipse(body.cx + side * body.rx * (0.6 + r() * 0.22), body.cy + body.ry * (r() - 0.5) * 0.8, 0.05 + r() * 0.04, 0.05 + r() * 0.04, 16), fill: sp.accent, order: 0.75 });
    }
    // belly patch
    add({ pts: ellipse(body.cx - (sp.type === "quad" ? 0.1 : 0), body.cy + body.ry * 0.2, body.rx * 0.55, body.ry * 0.5), fill: "hsl(45,70%,90%)", order: 0.6 });
    if (head !== body) add({ pts: blob(head.cx, head.cy, head.rx, head.ry, harmonics(r, 0.06)), fill: sp.color, core: true, shade: true, hl: true });
    // arms
    if (sp.type === "biped" || sp.type === "blob") {
      for (const s of [-1, 1]) {
        const ax = body.cx + s * body.rx * 0.85, ay = body.cy - body.ry * 0.1;
        add({ pts: subdivide([[ax, ay], [ax + s * 0.18, ay + 0.08], [ax + s * 0.12, ay + 0.2]], false, 3), closed: false, order: 0.45, width: 1.8 });
      }
    }
    // face
    const fs = face.s, eyes = [];
    const ex = sp.eyes === 1 ? [0] : sp.eyes === 2 ? [-0.17, 0.17] : [-0.22, 0, 0.22];
    for (const dx of ex) {
      const e = { x: face.cx + dx * fs, y: face.cy - 0.05 * fs + (dx === 0 && sp.eyes === 3 ? -0.08 : 0), r: (sp.eyes === 1 ? 0.13 : 0.085) * fs };
      eyes.push(e);
      add({ pts: ellipse(e.x, e.y, e.r * 0.85, e.r, 20), fill: "#2a2320", order: 0.3, eye: e });
    }
    add({ pts: subdivide([[face.cx - 0.09 * fs, face.cy + 0.12 * fs], [face.cx, face.cy + 0.18 * fs], [face.cx + 0.09 * fs, face.cy + 0.12 * fs]], false, 3), closed: false, order: 0.4, width: 1.6 });
    for (const s of [-1, 1]) add({ pts: ellipse(face.cx + s * 0.27 * fs, face.cy + 0.1 * fs, 0.06 * fs, 0.04 * fs, 16), fill: sp.cheek, order: 0.8, nolin: true });

    sp.guides = { head, body };
    return P;
  }

  // ---------- drawing ----------
  function wobble(pts, amp, r) {
    if (amp <= 0) return pts;
    const f1 = 1 + Math.floor(r() * 3), p1 = r() * 6.28, p2 = r() * 6.28, p3 = r() * 6.28;
    const L = pts.length;
    return pts.map(([x, y], k) => {
      const u = (k / L) * Math.PI * 2;
      return [x + amp * (Math.sin(f1 * u + p1) + 0.5 * Math.sin(3 * u + p3)), y + amp * Math.sin(f1 * u + p2)];
    });
  }
  function trace(ctx, pts, closed) {
    const L = pts.length;
    if (L < 2) return;
    ctx.beginPath();
    if (!closed) {
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < L - 1; i++) {
        const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
        ctx.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
      }
      ctx.lineTo(pts[L - 1][0], pts[L - 1][1]);
      return;
    }
    const m0 = [(pts[L - 1][0] + pts[0][0]) / 2, (pts[L - 1][1] + pts[0][1]) / 2];
    ctx.moveTo(m0[0], m0[1]);
    for (let i = 0; i < L; i++) {
      const q = pts[(i + 1) % L];
      ctx.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + q[0]) / 2, (pts[i][1] + q[1]) / 2);
    }
    ctx.closePath();
  }
  function partial(pts, closed, frac) {
    if (frac >= 1) return { pts, closed };
    const k = Math.max(2, Math.ceil(pts.length * frac));
    return { pts: (closed ? pts.concat([pts[0]]) : pts).slice(0, k), closed: false };
  }

  function paper(ctx, W, H, seed) {
    ctx.fillStyle = "#fbf6ea";
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = "rgba(90,140,200,0.13)";
    ctx.lineWidth = 1;
    const gap = Math.max(14, W / 18);
    for (let y = gap * 1.5; y < H; y += gap) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
    ctx.strokeStyle = "rgba(220,90,90,0.18)";
    ctx.beginPath(); ctx.moveTo(W * 0.1, 0); ctx.lineTo(W * 0.1, H); ctx.stroke();
    const r = rng(seed ^ 0xabcdef);
    ctx.fillStyle = "rgba(120,100,70,0.08)";
    for (let k = 0; k < W / 3; k++) ctx.fillRect(r() * W, r() * H, 1, 1);
  }

  // progress of one part along the pen path, given overall progress p in [0,1]
  const local = (pt, sp, p) => (p >= 1 ? 1 : pt.nolin ? 0 : clamp((p * sp.total - pt.start) / pt.len));

  // ---------- Pokémon mode: trace official artwork's line art ----------
  // Gen-1 evolution lines (only forms within #1-151). Nested array = branch, picked by week seed.
  const CHAINS = [[1,2,3],[4,5,6],[7,8,9],[10,11,12],[13,14,15],[16,17,18],[19,20],[21,22],[23,24],[25,26],[27,28],
    [29,30,31],[32,33,34],[35,36],[37,38],[39,40],[41,42],[43,44,45],[46,47],[48,49],[50,51],[52,53],[54,55],[56,57],
    [58,59],[60,61,62],[63,64,65],[66,67,68],[69,70,71],[72,73],[74,75,76],[77,78],[79,80],[81,82],[83],[84,85],[86,87],
    [88,89],[90,91],[92,93,94],[95],[96,97],[98,99],[100,101],[102,103],[104,105],[106],[107],[108],[109,110],[111,112],
    [113],[114],[115],[116,117],[118,119],[120,121],[122],[123],[124],[125],[126],[127],[128],[129,130],[131],[132],
    [133,[134,135,136]],[137],[138,139],[140,141],[142],[143],[144],[145],[146],[147,148,149],[150],[151]];
  const evoLine = (seed) => CHAINS[seed % CHAINS.length].map((x) => (Array.isArray(x) ? x[(seed >>> 8) % x.length] : x));
  const ART = (id) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${id}.png`;
  const S = 220; // working resolution of the line-art grid
  const loaded = {};

  function loadImg(src) {
    return new Promise((ok, bad) => {
      const im = new Image();
      im.crossOrigin = "anonymous";
      im.onload = () => ok(im);
      im.onerror = bad;
      im.src = src;
    });
  }

  // Promise of a drawable species for a Pokémon id; falls back to an original creature if artwork can't load.
  function loadPokemon(id, seed) {
    return (loaded[id] ??= (async () => {
      try {
        const [img, name] = await Promise.all([
          loadImg(ART(id)),
          fetch(`https://pokeapi.co/api/v2/pokemon-species/${id}`).then((r) => r.json())
            .then((j) => (j.names.find((x) => x.language.name === "en") || {}).name || j.name)
            .catch(() => `#${id}`),
        ]);
        return pokeSpecies(seed, id, img, name);
      } catch (e) {
        return species((seed ^ Math.imul(id, 2654435761)) >>> 0);
      }
    })());
  }

  function pokeSpecies(seed, id, img, name) {
    const c = document.createElement("canvas");
    c.width = c.height = S;
    const g = c.getContext("2d", { willReadFrequently: true });
    g.drawImage(img, 0, 0, S, S);
    const d = g.getImageData(0, 0, S, S).data;
    const A = (x, y) => (x < 0 || y < 0 || x >= S || y >= S ? 0 : d[(y * S + x) * 4 + 3]);
    const mask = new Uint8Array(S * S), Lm = new Float32Array(S * S);
    for (let i = 0; i < S * S; i++) Lm[i] = 0.3 * d[i * 4] + 0.59 * d[i * 4 + 1] + 0.11 * d[i * 4 + 2];
    const Lv = (x, y) => Lm[Math.min(S - 1, Math.max(0, y)) * S + Math.min(S - 1, Math.max(0, x))];
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const k = (y * S + x) * 4;
      if (d[k + 3] < 128) continue;
      const edge = A(x - 1, y) < 128 || A(x + 1, y) < 128 || A(x, y - 1) < 128 || A(x, y + 1) < 128;
      // interior lines: Sobel on luminance, only the darker side of an edge (keeps lines 1px thick)
      const gx = Lv(x + 1, y - 1) + 2 * Lv(x + 1, y) + Lv(x + 1, y + 1) - Lv(x - 1, y - 1) - 2 * Lv(x - 1, y) - Lv(x - 1, y + 1);
      const gy = Lv(x - 1, y + 1) + 2 * Lv(x, y + 1) + Lv(x + 1, y + 1) - Lv(x - 1, y - 1) - 2 * Lv(x, y - 1) - Lv(x + 1, y - 1);
      const g = Math.hypot(gx, gy), dark = Lm[y * S + x] < (Lv(x - 1, y) + Lv(x + 1, y) + Lv(x, y - 1) + Lv(x, y + 1)) / 4;
      if (Lm[y * S + x] < 75 || edge || (g > 140 && dark)) mask[y * S + x] = 1;
    }
    // connected strokes: DFS from each component's topmost pixel; biggest (silhouette) first, then top-to-bottom
    const seen = new Uint8Array(S * S), comps = [];
    for (let i0 = 0; i0 < S * S; i0++) {
      if (!mask[i0] || seen[i0]) continue;
      const out = [], st = [i0];
      seen[i0] = 1;
      while (st.length) {
        const i = st.pop();
        out.push(i);
        const x = i % S, y = (i / S) | 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const nx = x + dx, ny = y + dy, j = ny * S + nx;
          if ((dx || dy) && nx >= 0 && ny >= 0 && nx < S && ny < S && mask[j] && !seen[j]) { seen[j] = 1; st.push(j); }
        }
      }
      if (out.length > 3) comps.push(out);
    }
    comps.sort((a, b) => b.length - a.length);
    const order = comps.length ? comps[0].concat(...comps.slice(1).sort((a, b) => a[0] - b[0])) : [];
    // cached full layers
    const layer = (color) => {
      const l = document.createElement("canvas");
      l.width = l.height = S;
      const lg = l.getContext("2d");
      lg.fillStyle = color;
      for (const i of order) lg.fillRect(i % S, (i / S) | 0, 1, 1);
      return l;
    };
    const wash = document.createElement("canvas");
    wash.width = wash.height = S;
    const wg = wash.getContext("2d");
    wg.filter = "saturate(0.7) brightness(1.08) blur(1.2px)";
    wg.drawImage(img, 0, 0, S, S);
    return { kind: "poke", seed, id, name, img, order, pencil: layer("rgb(80,80,88)"), ink: layer("rgb(28,22,24)"), wash };
  }

  function drawPoke(ctx, sp, i, n, W, H, under) {
    const t = n > 1 ? i / (n - 1) : 1;
    const sketch = clamp(t / 0.5), s3 = clamp((t - 0.5) / 0.25), s4 = clamp((t - 0.75) / 0.25);
    const art = clamp((s4 - 0.6) / 0.4);
    paper(ctx, W, H, sp.seed);
    if (under) under(ctx);
    const D = W * 0.8 * (0.82 + 0.16 * ease(t)), ox = (W - D) / 2, oy = (H - D) / 2 + H * 0.02, p = D / S;
    const N = sp.order.length;
    let tip = null;
    const dots = (k, color) => {
      ctx.fillStyle = color;
      for (let j = 0; j < k; j++) { const q = sp.order[j]; ctx.fillRect(ox + (q % S) * p, oy + ((q / S) | 0) * p, p * 1.15, p * 1.15); }
      if (k > 0 && k < N) { const q = sp.order[k - 1]; tip = [ox + (q % S) * p, oy + ((q / S) | 0) * p]; }
    };
    // pencil
    ctx.globalAlpha = 0.7 * (1 - 0.8 * s4);
    const kp = Math.floor(sketch * N);
    if (kp >= N) ctx.drawImage(sp.pencil, ox, oy, D, D); else dots(kp, "rgb(80,80,88)");
    // watercolor
    if (s3 > 0) { ctx.globalAlpha = s3 * 0.85 * (1 - art); ctx.drawImage(sp.wash, ox, oy, D, D); }
    // ink
    if (s4 > 0) {
      ctx.globalAlpha = 1 - art;
      const ki = Math.floor(s4 * N);
      if (ki >= N) ctx.drawImage(sp.ink, ox, oy, D, D); else dots(ki, "rgb(28,22,24)");
    }
    // real artwork resolves on the last pages
    if (art > 0) { ctx.globalAlpha = art; ctx.drawImage(sp.img, ox, oy, D, D); }
    ctx.globalAlpha = 1;
    if (tip) pencilTip(ctx, tip[0], tip[1], W / 240);
  }

  function pencilTip(ctx, x, y, u) {
    const L = 34 * u;
    ctx.save();
    ctx.lineWidth = 7 * u; ctx.lineCap = "butt";
    ctx.strokeStyle = "#f2c14e";
    ctx.beginPath(); ctx.moveTo(x + 5 * u, y - 5 * u); ctx.lineTo(x + L, y - L); ctx.stroke();
    ctx.strokeStyle = "#e89aa0";
    ctx.beginPath(); ctx.moveTo(x + L - 1, y - L + 1); ctx.lineTo(x + L + 5 * u, y - L - 5 * u); ctx.stroke();
    ctx.fillStyle = "#e9cfa3";
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 2.5 * u, y - 7.5 * u); ctx.lineTo(x + 7.5 * u, y - 2.5 * u); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#333";
    ctx.beginPath(); ctx.arc(x, y, 1.8 * u, 0, 6.28); ctx.fill();
    ctx.restore();
  }

  function pageLabels(ctx, sp, i, n, W, H, showName) {
    ctx.fillStyle = "rgba(60,50,40,0.7)";
    ctx.font = `${Math.round(W / 16)}px 'Patrick Hand', 'Comic Sans MS', cursive`;
    ctx.textAlign = "right";
    ctx.fillText(`${i + 1} / ${n}`, W - W * 0.04, H - H * 0.04);
    if (showName) { ctx.textAlign = "left"; ctx.fillText(sp.name, W * 0.13, H * 0.09); }
  }

  function drawFrame(ctx, sp, i, n, W, H, under) {
    if (sp.kind === "poke") return drawPoke(ctx, sp, i, n, W, H, under);
    const t = n > 1 ? i / (n - 1) : 1;
    const sketch = clamp(t / 0.5);            // pencil traces every part in order
    const s2 = clamp((t - 0.2) / 0.3);        // lines tighten
    const s3 = clamp((t - 0.5) / 0.25);       // watercolor + hatching
    const s4 = clamp((t - 0.75) / 0.25);      // ink traces in the same order, highlights
    ctx.save();
    paper(ctx, W, H, sp.seed);
    if (under) under(ctx);

    const scale = W * 0.34 * (0.8 + 0.16 * ease(t) + 0.05 * Math.sin(Math.PI * s4));
    ctx.translate(W / 2, H * 0.53);
    ctx.scale(scale, scale);
    const px = 1 / scale;
    ctx.lineJoin = ctx.lineCap = "round";
    const jit = 0.028 * (1 - ease(s2)) + 0.004 * (1 - s4);
    let tip = null;

    for (const part of sp.parts) {
      const pv = local(part, sp, sketch);
      if (pv <= 0) continue;
      const w = wobble(part.pts, jit, rng(part.wseed)); // stable shape per part: tightens, never jumps

      // watercolor fill (eyes ink in as soon as they're drawn)
      const fa = part.eye ? pv : part.nolin ? s3 : s3 * pv;
      if (part.fill && part.closed && fa > 0) {
        ctx.globalAlpha = fa * 0.92;
        ctx.fillStyle = part.fill;
        trace(ctx, part.eye ? w : wobble(part.pts, jit * 0.5, rng(part.wseed)), true); ctx.fill();
        ctx.globalAlpha = 1;
        if (part.shade && s3 > 0) {
          ctx.save();
          trace(ctx, part.pts, true); ctx.clip();
          ctx.strokeStyle = `rgba(40,30,60,${0.28 * s3 * (1 - 0.5 * s4)})`;
          ctx.lineWidth = px * 1.1;
          const xs = part.pts.map((p) => p[0]), ys = part.pts.map((p) => p[1]);
          const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
          const cy = (y0 + y1) / 2, n = Math.floor(34 * s3); // hatch lines appear one by one
          ctx.beginPath();
          for (let k = 0; k < n; k++) {
            const ox = x0 + (x1 - x0) * (0.35 + k * 0.03);
            ctx.moveTo(ox, y1); ctx.lineTo(ox + (y1 - y0) * 0.6, cy);
          }
          ctx.stroke();
          ctx.restore();
        }
      }
      if (part.nolin) continue;

      // pencil, traced up to the pen position
      const p = partial(w, part.closed, pv);
      ctx.strokeStyle = `rgba(70,70,75,${(0.6 + 0.3 * s2) * (1 - 0.7 * s4)})`;
      ctx.lineWidth = px * (part.width || 1) * 1.3;
      trace(ctx, p.pts, p.closed); ctx.stroke();
      if (pv < 1) tip = p.pts[p.pts.length - 1];

      // ink, same order
      const iv = local(part, sp, s4);
      if (iv > 0) {
        const wi = wobble(part.pts, 0.004, rng(part.wseed));
        const q = partial(wi, part.closed, iv);
        ctx.strokeStyle = "rgb(28,22,24)";
        ctx.lineWidth = px * (part.width || 1) * 2.4;
        trace(ctx, q.pts, q.closed); ctx.stroke();
        if (iv < 1) tip = q.pts[q.pts.length - 1];
      }
    }

    // highlights
    if (s4 > 0) {
      ctx.fillStyle = `rgba(255,255,255,${0.6 * s4})`;
      for (const part of sp.parts) {
        if (part.hl) {
          const xs = part.pts.map((p) => p[0]), ys = part.pts.map((p) => p[1]);
          const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
          ctx.beginPath();
          ctx.ellipse(x0 + (x1 - x0) * 0.3, y0 + (y1 - y0) * 0.25, (x1 - x0) * 0.1, (y1 - y0) * 0.06, -0.6, 0, 6.28);
          ctx.fill();
        }
        if (part.eye) {
          ctx.beginPath();
          ctx.arc(part.eye.x - part.eye.r * 0.3, part.eye.y - part.eye.r * 0.35, part.eye.r * 0.32, 0, 6.28);
          ctx.fill();
        }
      }
    }

    // pencil tip at the pen position
    if (tip) {
      const [x, y] = tip, L = 0.42;
      ctx.lineWidth = px * 9; ctx.lineCap = "butt";
      ctx.strokeStyle = "#f2c14e";
      ctx.beginPath(); ctx.moveTo(x + 0.06, y - 0.06); ctx.lineTo(x + L, y - L); ctx.stroke();
      ctx.strokeStyle = "#e89aa0";
      ctx.beginPath(); ctx.moveTo(x + L - 0.02, y - L + 0.02); ctx.lineTo(x + L + 0.06, y - L - 0.06); ctx.stroke();
      ctx.fillStyle = "#e9cfa3";
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 0.03 + px * 4, y - 0.09 + px * 4); ctx.lineTo(x + 0.09 - px * 4, y - 0.03 - px * 4); ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#333";
      ctx.beginPath(); ctx.arc(x, y, px * 2.2, 0, 6.28); ctx.fill();
    }
    ctx.restore();

  }

  // ---------- book: one Pokémon per SEG pages; unlocked evolutions continue after a FLASH ----------
  const SEG = 150, FLASH = 15;
  // forms: species to draw in order (base, then unlocked evolutions); i = global page, n = PLW
  function drawBook(ctx, forms, i, n, W, H) {
    const end = forms.length * SEG;
    if (i >= end) return celebrate(ctx, forms[forms.length - 1], i - end, i, n, W, H);
    const k = Math.min(forms.length - 1, Math.floor(i / SEG));
    const li = Math.min(SEG - 1, i - k * SEG);
    let done;
    if (k > 0 && li < FLASH) {
      // evolution flash: previous form glows white
      drawFrame(ctx, forms[k - 1], SEG - 1, SEG, W, H);
      const a = Math.pow((li + 1) / FLASH, 0.6);
      const g = ctx.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, W * 0.7);
      g.addColorStop(0, `rgba(255,255,255,${a})`);
      g.addColorStop(0.5, `rgba(255,255,240,${a * 0.95})`);
      g.addColorStop(1, `rgba(255,250,235,${a * 0.8})`);
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      done = false;
    } else {
      const off = k > 0 ? FLASH : 0, len = SEG - off;
      drawFrame(ctx, forms[k], li - off, len, W, H);
      done = li === SEG - 1;
    }
    pageLabels(ctx, forms[k], i, n, W, H, done);
  }

  // Pages left after the final form: rays behind, sparkles on top. Bigger PLW (full at 300) = more of both.
  function celebrate(ctx, sp, ci, i, n, W, H) {
    const grand = clamp(n / 300), fade = clamp((ci + 1) / 4);
    const cx = W / 2, cy = H * 0.53;
    const rays = (g) => {
      const k = 8 + Math.round(16 * grand), R = W * 0.8, rot = ci * 0.02;
      g.fillStyle = `rgba(255,196,60,${(0.15 + 0.15 * grand) * fade})`;
      for (let j = 0; j < k; j++) {
        const a = rot + (j * 2 * Math.PI) / k, w = Math.PI / k / 1.6;
        g.beginPath(); g.moveTo(cx, cy);
        g.arc(cx, cy, R, a - w, a + w); g.closePath(); g.fill();
      }
    };
    drawFrame(ctx, sp, SEG - 1, SEG, W, H, rays);
    const r = rng(sp.seed ^ 0x5eed), count = 8 + Math.round(42 * grand);
    for (let j = 0; j < count; j++) {
      const x = W * (0.08 + 0.84 * r()), y = H * (0.08 + 0.84 * r()), ph = r() * 6.28, sz = (3 + 6 * r()) * (W / 300);
      const tw = Math.max(0, Math.sin(ci * 0.35 + ph)) * fade;
      if (tw <= 0) continue;
      ctx.fillStyle = j % 3 ? `rgba(255,215,80,${tw})` : `rgba(255,255,255,${tw})`;
      ctx.beginPath();
      for (let q = 0; q < 8; q++) {
        const a = (q * Math.PI) / 4, rr = q % 2 ? sz * tw * 0.3 : sz * tw * 1.6;
        ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
      }
      ctx.closePath(); ctx.fill();
    }
    pageLabels(ctx, sp, i, n, W, H, true);
  }

  // ---------- player ----------
  class Player {
    constructor(canvas, forms, n, ui = {}) {
      const sp = Array.isArray(forms) ? forms : [forms];
      this.c = canvas; this.ctx = canvas.getContext("2d");
      this.sp = sp; this.n = Math.max(1, n | 0); this.i = this.n - 1;
      this.ui = ui; this.playing = false; this.fps = 12;
      if (ui.range) { ui.range.max = this.n - 1; ui.range.value = this.i; ui.range.oninput = () => { this.pause(); this.show(+ui.range.value); }; }
      if (ui.btn) ui.btn.onclick = () => (this.playing ? this.pause() : this.play());
      this.show(this.i);
    }
    show(i) {
      this.i = i;
      const dpr = window.devicePixelRatio || 1, W = this.c.clientWidth || this.c.width, H = this.c.clientHeight || this.c.height;
      if (this.c.width !== Math.round(W * dpr)) { this.c.width = Math.round(W * dpr); this.c.height = Math.round(H * dpr); }
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      drawBook(this.ctx, this.sp, i, this.n, W, H);
      if (this.ui.range) this.ui.range.value = i;
    }
    play() {
      if (this.i >= this.n - 1) this.i = -1;
      this.playing = true; if (this.ui.btn) this.ui.btn.textContent = "❚❚";
      let last = performance.now(), acc = 0;
      const step = (now) => {
        if (!this.playing) return;
        acc += now - last; last = now;
        const adv = Math.floor(acc / (1000 / this.fps));
        if (adv > 0) {
          acc -= adv * (1000 / this.fps);
          const ni = Math.min(this.n - 1, this.i + adv);
          this.show(ni);
          if (ni >= this.n - 1) return this.pause();
        }
        requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
    pause() { this.playing = false; if (this.ui.btn) this.ui.btn.textContent = "▶"; }
  }

  return { fnv1a, isoWeek, species, loadPokemon, evoLine, SEG, drawFrame, drawBook, Player };
})();
