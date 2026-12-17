// Draws the organic shapes and the arrows after text and formulas are set, then reports layout problems.
// Every shape gets its own random seed from its key, so a change in one box never redraws another one.
const MM = 96 / 25.4, NS = "http://www.w3.org/2000/svg";
const WOBBLE = +document.getElementById("page").dataset.wobble, LINE = +document.getElementById("page").dataset.line;
const back = document.getElementById("back"), front = document.getElementById("front"), page = document.getElementById("page");
const el = (p, n, a) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); p.appendChild(e); return e; };
const rnd = key => { let h = 2166136261; for (const c of key) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return () => { h = Math.imul(h ^ (h >>> 15), 2246822519) + 0x9E3779B9 | 0; let t = h ^ (h >>> 13); t = Math.imul(t, 3266489917); return ((t ^ (t >>> 16)) >>> 0) / 4294967296; }; };
const R = e => { const r = e.getBoundingClientRect(), p = page.getBoundingClientRect(); return { x: (r.left - p.left) / MM, y: (r.top - p.top) / MM, w: r.width / MM, h: r.height / MM }; };
const f = v => v.toFixed(2);

function outline(box, r, amp, seed, inset = 0, vary = 0) {   // rounded box with a gently wandering edge
  if (!WOBBLE) {                             // straight edges, true circular corners
    const x = box.x + inset, y = box.y + inset, w = box.w - 2 * inset, h = box.h - 2 * inset, q = Math.max(0, Math.min(r, box.w / 2, box.h / 2) - inset), a = `A${f(q)} ${f(q)} 0 0 1 `;
    return `M${f(x + q)} ${f(y)}H${f(x + w - q)}${a}${f(x + w)} ${f(y + q)}V${f(y + h - q)}${a}${f(x + w - q)} ${f(y + h)}H${f(x + q)}${a}${f(x)} ${f(y + h - q)}V${f(y + q)}${a}${f(x + q)} ${f(y)}Z`;
  }
  amp *= WOBBLE; vary *= WOBBLE;
  const g = rnd(seed), g2 = rnd(seed + "line"), P = []; r = Math.min(r, box.w / 2, box.h / 2);
  const off = k => (g() - .5) * 2 * amp * k - inset + (g2() - .5) * 2 * vary;
  const { x, y, w, h } = box;
  const side = (x1, y1, x2, y2, nx, ny) => { const L = Math.hypot(x2 - x1, y2 - y1), n = Math.max(1, Math.round(L / 15));
    for (let i = 0; i <= n; i++) { const t = i / n, o = off(i === 0 || i === n ? .35 : 1); P.push([x1 + (x2 - x1) * t + nx * o, y1 + (y2 - y1) * t + ny * o]); } };
  const corner = (cx, cy, a) => { for (const d of [22.5, 45, 67.5]) { const q = (a + d) * Math.PI / 180, o = off(.35); P.push([cx + (r + o) * Math.cos(q), cy + (r + o) * Math.sin(q)]); } };
  side(x + r, y, x + w - r, y, 0, -1); corner(x + w - r, y + r, 270);
  side(x + w, y + r, x + w, y + h - r, 1, 0); corner(x + w - r, y + h - r, 0);
  side(x + w - r, y + h, x + r, y + h, 0, 1); corner(x + r, y + h - r, 90);
  side(x, y + h - r, x, y + r, -1, 0); corner(x + r, y + r, 180);
  const Q = P.filter((p, i) => { const q = P[(i + 1) % P.length]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > .3; });
  let d = `M${f(Q[0][0])} ${f(Q[0][1])}`;
  for (let i = 0, n = Q.length; i < n; i++) { const a = Q[(i - 1 + n) % n], p = Q[i], q = Q[(i + 1) % n], z = Q[(i + 2) % n];
    const s = Math.hypot(q[0] - p[0], q[1] - p[1]) / 3, n1 = Math.hypot(q[0] - a[0], q[1] - a[1]) || 1, n2 = Math.hypot(z[0] - p[0], z[1] - p[1]) || 1;
    d += `C${f(p[0] + (q[0] - a[0]) / n1 * s)} ${f(p[1] + (q[1] - a[1]) / n1 * s)} ${f(q[0] - (z[0] - p[0]) / n2 * s)} ${f(q[1] - (z[1] - p[1]) / n2 * s)} ${f(q[0])} ${f(q[1])}`; }
  return d + "Z";
}
function shape(b, o, key) {                  // area plus a line of changing thickness, like a felt pen
  const amp = o.amp ?? .35, r = o.r ?? 3.5;
  if (o.fill) el(back, "path", { d: outline(b, r, amp, key), fill: o.fill });
  if (o.line) { const t = LINE * (o.lw ?? 1) / 2;
    el(back, "path", { d: outline(b, r, amp, key, -t) + outline(b, r, amp, key, t, t * .55), "fill-rule": "evenodd", fill: o.line }); }
}
function arrow(P, color, w = WOBBLE ? .75 : .6, head = WOBBLE ? 3.1 : 2.8, layer = front) {   // tapered brush stroke along a cubic curve
  const at = t => [0, 1].map(i => (1 - t) ** 3 * P[0][i] + 3 * (1 - t) ** 2 * t * P[1][i] + 3 * (1 - t) * t * t * P[2][i] + t ** 3 * P[3][i]);
  const N = 28, S = []; for (let i = 0; i <= N; i++) S.push(at(i / N));
  let len = 0, cut = N; for (let i = N; i > 0 && len < head * .72; i--) { len += Math.hypot(S[i][0] - S[i - 1][0], S[i][1] - S[i - 1][1]); cut = i - 1; }
  const L = [], Rr = [];
  for (let i = 0; i <= cut; i++) { const a = S[Math.max(0, i - 1)], b = S[Math.min(N, i + 1)], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, k = WOBBLE ? w * (.62 - .24 * i / cut) : w / 2;
    const nx = -(b[1] - a[1]) / n * k, ny = (b[0] - a[0]) / n * k; L.push([S[i][0] + nx, S[i][1] + ny]); Rr.unshift([S[i][0] - nx, S[i][1] - ny]); }
  el(layer, "path", { d: "M" + [...L, ...Rr].map(p => p.map(f).join(" ")).join("L") + "Z", fill: color });
  if (head < .1) return S;
  const e = S[N], q = S[cut], n = Math.hypot(e[0] - q[0], e[1] - q[1]), ux = (e[0] - q[0]) / n, uy = (e[1] - q[1]) / n, s = head * .47;
  const p1 = [e[0] - ux * head - uy * s, e[1] - uy * head + ux * s], p2 = [e[0] - ux * head + uy * s, e[1] - uy * head - ux * s], m = [e[0] - ux * head * .66, e[1] - uy * head * .66];
  el(layer, "path", { d: `M${f(e[0])} ${f(e[1])}Q${f(e[0] - ux * head * .5 - uy * s * .3)} ${f(e[1] - uy * head * .5 + ux * s * .3)} ${p1.map(f).join(" ")}L${m.map(f).join(" ")}L${p2.map(f).join(" ")}Q${f(e[0] - ux * head * .5 + uy * s * .3)} ${f(e[1] - uy * head * .5 - ux * s * .3)} ${f(e[0])} ${f(e[1])}Z`,
    fill: color, stroke: color, "stroke-width": .25, "stroke-linejoin": "round" });
  return S;
}
const hit = (p, b, m = 0) => p[0] > b.x - m && p[0] < b.x + b.w + m && p[1] > b.y - m && p[1] < b.y + b.h + m;
const meet = (a, b, m = 0) => a.x < b.x + b.w - m && b.x < a.x + a.w - m && a.y < b.y + b.h - m && b.y < a.y + a.h - m;

// In the Bonum font alpha looks like a, and nu like v. These two glyphs come from the matching Schola font (both by MathJax).
const GLYPHS = {
  "1D6FC": [20, "M620 165L600 174C582 132 556 80 519 58C506 50 484 45 471 45C438 45 407 89 430 173C434 190 450 232 461 249L600 466L519 466L466 385L459 385C454 434 423 475 369 475C296 475 240 434 195 388C142 336 90 246 82 145C77 56 116-9 197-9C253-9 306 26 358 92L368 89C373 37 396-9 450-9C537-9 592 85 620 165M427 328C426 301 416 270 402 234C388 197 373 165 354 138C304 64 259 27 216 27C172 27 159 74 163 126C168 192 191 259 232 326C255 363 278 391 302 410C326 430 347 439 367 439C413 439 431 383 427 328Z"],
  "1D708": [54, "M496 420C498 449 488 475 461 475C426 475 422 434 416 392C413 351 407 320 401 297C386 243 355 195 309 150C270 111 204 73 152 49L146 53C170 103 194 168 217 250C242 333 257 406 264 471L84 461L76 430C94 431 119 431 154 431C168 431 173 423 173 408C170 364 157 305 134 232C112 158 83 80 46 0L72-9C108-1 150 15 197 39C303 95 387 162 446 269C478 328 493 379 496 420Z"],
};

window.drawPoster = () => {
  const problems = [];
  for (const c in GLYPHS) document.querySelectorAll(`path[data-c="${c}"]`).forEach(p => { p.setAttribute("d", GLYPHS[c][1]); p.setAttribute("transform", (p.getAttribute("transform") || "") + ` translate(${GLYPHS[c][0]},0)`); });
  document.querySelectorAll("[data-shape]").forEach(e => { const o = JSON.parse(e.dataset.shape); let b = R(e);
    if (o.grow) b = { x: b.x - o.grow, y: b.y - o.grow, w: b.w + 2 * o.grow, h: b.h + 2 * o.grow }; shape(b, o, e.dataset.key); });

  // computed graphics sit in a wobbly window
  document.querySelectorAll(".map svg").forEach(s => { const b = R(s.parentElement), key = s.parentElement.dataset.key, id = "clip-" + key.replace(/\W/g, "_");
    const c = el(el(s, "defs", {}), "clipPath", { id }); el(c, "path", { d: outline({ x: 0, y: 0, w: b.w, h: b.h }, 3, .35, key) });
    s.querySelector("g").setAttribute("clip-path", `url(#${id})`); });

  // connector arrows between consecutive steps
  const steps = [...document.querySelectorAll(".step")];
  const tiles = [...document.querySelectorAll(".step, .problem")];
  tiles.slice(1).forEach((s, i) => { if (tiles[i].querySelector(".cards")) return; const a = R(tiles[i].querySelector(".tile")), b = R(s.querySelector(".tile")), x = a.x + a.w / 2, y = a.y + a.h - 1.8, e = b.y + .6, h = e - 5.6, g = rnd(s.id + "down"), j = k => (g() - .5) * k * WOBBLE;
    const d = `M${f(x - 2.3 + j(.5))} ${f(y)}Q${f(x + j(.6))} ${f(y - .7)} ${f(x + 2.3 + j(.5))} ${f(y)}Q${f(x + 2 + j(.5))} ${f((y + h) / 2)} ${f(x + 2.2)} ${f(h)}Q${f(x + 3.6)} ${f(h - .5 + j(.4))} ${f(x + 5 + j(.5))} ${f(h - .2)}Q${f(x + 2.9 + j(.5))} ${f(h + 3)} ${f(x + j(.4))} ${f(e)}Q${f(x - 3 + j(.5))} ${f(h + 3)} ${f(x - 5 + j(.5))} ${f(h - .2)}Q${f(x - 3.6)} ${f(h - .5 + j(.4))} ${f(x - 2.2)} ${f(h)}Q${f(x - 2 + j(.5))} ${f((y + h) / 2)} ${f(x - 2.3)} ${f(y)}Z`;
    const clean = `M${f(x - 1.9)} ${f(y)}H${f(x + 1.9)}V${f(h + .5)}H${f(x + 4.3)}L${f(x)} ${f(e - .3)}L${f(x - 4.3)} ${f(h + .5)}H${f(x - 1.9)}Z`, c = tiles[i].dataset.deep;
    if (!WOBBLE) el(front, "path", { d: clean, fill: "#fff", stroke: "#fff", "stroke-width": 1.7, "stroke-linejoin": "round" });
    el(front, "path", WOBBLE ? { d, fill: c, stroke: "#fff", "stroke-width": .7, "stroke-linejoin": "round" } : { d: clean, fill: c, stroke: c, "stroke-width": .7, "stroke-linejoin": "round" }); });
  // links of a problem chain
  document.querySelectorAll(".problem").forEach(p => { const L = [...p.querySelectorAll(".link")].map(R);
    L.slice(1).forEach((b, i) => { const a = L[i], y = a.y + a.h / 2, x = a.x + a.w + .7, e = b.x - .7; arrow([[x, y], [x + 2, y], [e - 2, y], [e, y]], p.dataset.deep); }); });
  // chips in the path of the intro
  const chips = [...document.querySelectorAll(".chip")];
  chips.slice(1).forEach((c, i) => { const a = R(chips[i]), b = R(c), y = a.y + a.h / 2; arrow([[a.x + a.w + .7, y], [a.x + a.w + 2, y - .7 * WOBBLE], [b.x - 3, y + .5 * WOBBLE], [b.x - .7, y]], "#4A5480", .6 + .3 * WOBBLE, 2.6 + .4 * WOBBLE); });
  document.querySelectorAll(".lab").forEach(e => { const b = R(e), y = b.y + b.h / 2, w = b.w, t = R(e.querySelector("span")); 
    const k = WOBBLE, p = e.dataset.deep;
    arrow([[b.x + 1, y + 1.4 * k], [b.x + 14, y - k], [t.x - 14, y + k], [t.x - 2.5, y]], p, .8 + .4 * k, .01);
    arrow([[t.x + t.w + 2.5, y], [t.x + t.w + 12, y - k], [b.x + w - 14, y + 1.2 * k], [b.x + w - 1, y]], p, .8 + .4 * k, 3.6 + .6 * k); });

  // cards: the note above points down at the part of the formula that makes the difference
  document.querySelectorAll(".card").forEach(c => { const id = c.dataset.id, t = document.getElementById(id); if (!t) return;
    const m = R(t), n = R(c.querySelector(".cnote")), box = R(c), fm = R(c.querySelector(".cform svg")), g = { x: m.x - .8, y: m.y - .7, w: m.w + 1.6, h: m.h + 1.4 };
    el(back, "path", { d: outline(g, 1.6, .28, id), fill: c.dataset.mid });
    const x = m.x + m.w / 2, y = n.y + n.h + .3, e = g.y - .3, gap = e - y, s = Math.min(n.x + n.w - 4, x + gap * .8);
    arrow([[s, y], [s, y + gap * .4], [x, e - gap * .6], [x, e]], c.dataset.deep, undefined, Math.min(2.8, gap * .75));
    if (fm.x < box.x + 1 || fm.x + fm.w > box.x + box.w - 1) problems.push(`${id}: formula is too wide for its card`);
    c.querySelectorAll(".csub,.cname,.cgrad,.cnote").forEach(e => { if (e.scrollWidth > e.clientWidth + 1.5 || e.scrollHeight > e.clientHeight + 3 || R(e).w > box.w) problems.push(`${id}: too much text ('${e.textContent.trim().slice(0, 32)}')`); }); });

  // notes point at marked parts of the formulas
  steps.forEach(st => { const id = st.id, deep = st.dataset.deep, mid = st.dataset.mid;
    const rows = [...st.querySelectorAll(".formulas>div")].map(R), notes = [...st.querySelectorAll(".note")];
    notes.forEach(n => { const t = document.getElementById(`${id}--${n.dataset.to}`); if (!t) { problems.push(`${id}: note points to unknown mark '${n.dataset.to}'`); return; }
      const m = R(t), nb = R(n), row = rows.find(r => hit([m.x + m.w / 2, m.y + m.h / 2], r, 2)) || m;
      const g = { x: m.x - .9, y: m.y - .9, w: m.w + 1.8, h: m.h + 1.8 };
      el(back, "path", { d: outline(g, 1.9, .28, id + n.dataset.to), fill: mid });
      const free = row.x + row.w - (m.x + m.w) < 4, ny = nb.y + nb.h / 2, side = n.dataset.side || (free ? "right" : ny < m.y + m.h / 2 ? "top" : "bottom");
      const s = [nb.x - .5, ny], at = n.dataset.at === "" ? .5 : +n.dataset.at, e = side === "right" ? [g.x + g.w + .5, m.y + m.h * at] : [m.x + m.w * at, side === "top" ? g.y - .5 : g.y + g.h + .5];
      const dx = s[0] - e[0], up = side === "top" ? -1 : 1, reach = Math.min(7, 2.5 + Math.abs(s[1] - e[1]) * .6);
      const P = side === "right" ? [s, [s[0] - dx * .45, s[1]], [e[0] + dx * .5, e[1]], e] : [s, [s[0] - dx * .4, s[1]], [e[0] + dx * .12, e[1] + up * reach], e];
      const S = arrow(P, deep);
      rows.forEach((r, i) => { const inner = { x: r.x, y: r.y + r.h * .18, w: r.w, h: r.h * .64 }; if (S.slice(0, -5).some(p => hit(p, inner))) problems.push(`${id}: arrow to '${n.dataset.to}' crosses formula ${i + 1}`); });
      const zone = R(st.querySelector(".math")); if (nb.x + nb.w > zone.x + zone.w + .4) problems.push(`${id}: formulas are too wide and push note '${n.dataset.to}' into the next column (set a smaller formula_size)`);
      rows.forEach((r, i) => { if (meet(r, nb, .3)) problems.push(`${id}: formula ${i + 1} runs into note '${n.dataset.to}'`); }); });
    notes.forEach((a, i) => notes.slice(i + 1).forEach(b => { if (meet(R(a), R(b), .2)) problems.push(`${id}: notes '${a.dataset.to}' and '${b.dataset.to}' overlap`); })); });

  // nothing may leave its block or overlap its neighbour
  document.querySelectorAll(".block").forEach(b => { const o = R(b);
    const inner = b.querySelectorAll("h1,h2,.swash,.text,.item,.foot,.note,.param,.pt,.c,.formulas>div,.chip,.head,.sub span,.map,.link,.fix span,.card,.cgrad");
    for (const e of inner) { const r = R(e); if (r.x < o.x - .4 || r.y < o.y - .4 || r.x + r.w > o.x + o.w + .4 || r.y + r.h > o.y + o.h + .4) { problems.push(`${b.id}: content does not fit ('${e.textContent.trim().slice(0, 32)}')`); break; } }
    b.querySelectorAll(".tile,.side,.name,.c,.intro .text,.body,.head,.link,.rows").forEach(e => { if (e.scrollWidth > e.clientWidth + 1.5 || e.scrollHeight > e.clientHeight + 1.5) problems.push(`${b.id}: too much text in '${e.className}' ('${e.textContent.trim().slice(0, 32)}')`); }); });
  document.querySelectorAll(".step").forEach(s => { const e = R(s); s.querySelectorAll(".pt span").forEach(t => { const r = document.createRange(); r.selectNodeContents(t); const w = r.getBoundingClientRect().right / MM;
    if (w > e.x + e.w - 2) problems.push(`${s.id}: word too long in '${t.textContent.slice(0, 32)}'`); }); });
  document.querySelectorAll("mjx-merror, [data-mjx-error]").forEach(e => problems.push((e.closest(".block")?.id || "poster") + ": formula error: " + (e.getAttribute("data-mjx-error") || e.textContent)));
  return problems;
};
