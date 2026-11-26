/* Verstack motion effects: scans, voice, screens and links.
   Data flow: a clip builds a Drawing (components.js), then adds effects that live inside the
   drawing's SVG (so the camera moves them and nearer solids hide them) or, for links between
   several drawings, in one overlay SVG on the card. Every effect element carries the class
   vs-fx: it is motion, not imagery, so the centring check ignores it. Effects are ink only;
   the frame's one lime element stays a drawing's part, the trace dot or a ring. Scans are the
   one exception: a lime gradient beam and sweep, which fade before the lime part lights.
   Each effect returns an object with at(...) driven by the clip's render(t). */
window.VS = window.VS || {};

(() => {
  const NS = "http://www.w3.org/2000/svg";
  const { ease, prog, lerp, clamp } = VS.engine;
  const LIME = "#a5fc22";
  let uid = 0;

  /** An SVG element marked as an effect. */
  const fx = (tag, attrs = {}, parent = null) => {
    const e = document.createElementNS(NS, tag);
    e.classList.add("vs-fx");
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.appendChild(e);
    return e;
  };
  /** Ink line style with a fixed width on screen. */
  const ink = (d, w = 1.5, extra = {}) => ({ fill: "none", stroke: d.theme.ink, "stroke-width": w * d.card.u, "vector-effect": "non-scaling-stroke", "stroke-linecap": "round", "stroke-linejoin": "round", ...extra });
  /** Where an effect goes: a named layer of the drawing (cone, screen, floor) or on top. */
  const host = (d, layer) => (layer && d.svg.querySelector(`[data-layer="${layer}"]`)) || d.svg;
  const rand = (seed) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

  /** A face given by anchors <prefix>-tl/-tr/-bl, as local units: 100 across, H down. */
  function quad(d, prefix) {
    const tl = d.anchor(`${prefix}-tl`), tr = d.anchor(`${prefix}-tr`), bl = d.anchor(`${prefix}-bl`);
    const ux = [tr[0] - tl[0], tr[1] - tl[1]], uy = [bl[0] - tl[0], bl[1] - tl[1]];
    const H = (100 * Math.hypot(...uy)) / Math.hypot(...ux);
    return {
      tl, tr, bl, br: [tr[0] + uy[0], tr[1] + uy[1]], H,
      matrix: `matrix(${ux[0] / 100} ${ux[1] / 100} ${uy[0] / H} ${uy[1] / H} ${tl[0]} ${tl[1]})`,
      pt: (u, v) => [tl[0] + (ux[0] * u) / 100 + (uy[0] * v) / H, tl[1] + (ux[1] * u) / 100 + (uy[1] * v) / H],
    };
  }

  // --- scans on an object --------------------------------------------------------------------
  const SHAPES = "polygon,polyline,path,circle,ellipse,rect,line";
  const GEOM = ["points", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "transform", "stroke-width"];
  /** A bare copy of a shape (geometry only, no theme roles), painted one colour: for masks and
      clip paths, so theme and lime code never touch it. */
  const bare = (el, colour, parent) => {
    const k = document.createElementNS(NS, el.tagName);
    GEOM.forEach((a) => { if (el.hasAttribute(a)) k.setAttribute(a, el.getAttribute(a)); });
    const filled = el.getAttribute("fill") && el.getAttribute("fill") !== "none";
    k.setAttribute("fill", filled ? colour : "none");
    k.setAttribute("stroke", colour);
    parent.appendChild(k);
    return k;
  };
  /** Points on a shape's outline, in drawing units. */
  function outlinePts(el) {
    const tag = el.tagName;
    if (tag === "polygon" || tag === "polyline") return el.getAttribute("points").trim().split(/\s+/).map((q) => q.split(",").map(Number));
    if (tag === "line") return [[+el.getAttribute("x1"), +el.getAttribute("y1")], [+el.getAttribute("x2"), +el.getAttribute("y2")]];
    if (tag === "path") { const L = el.getTotalLength(), n = 48; return Array.from({ length: n + 1 }, (_, i) => { const q = el.getPointAtLength((L * i) / n); return [q.x, q.y]; }); }
    const b = el.getBBox();
    return [[b.x, b.y], [b.x + b.width, b.y], [b.x, b.y + b.height], [b.x + b.width, b.y + b.height]];
  }
  /** Things drawn after the target in the objects group: nearer solids that hide it. */
  const nearer = (d, root) => [...(root.closest("#objects") || d.svg).querySelectorAll(SHAPES)].filter((el) => !root.contains(el) && !el.closest(".vs-fx") && root.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING);
  /** A vertical lime gradient: a band whose leading edge is brightest. up: the band rises. */
  function bandGradient(defs, up) {
    const id = `vsband${++uid}`;
    const lg = fx("linearGradient", { id, x1: 0, y1: up ? 1 : 0, x2: 0, y2: up ? 0 : 1 }, defs);
    [[0, 0], [0.62, 0.32], [1, 0.82]].forEach(([o, a]) => fx("stop", { offset: o, "stop-color": LIME, "stop-opacity": a }, lg));
    return id;
  }
  /** Moves a band across a box (down, or up when rising) and grows the captured tint behind it,
      so by the end of the pass the whole shape is tinted. */
  function sweepBand(band, done, box, s, up, bandH, open) {
    const H = box.y1 - box.y0, lead = up ? box.y1 - s * (H + bandH) : box.y0 - bandH + s * (H + bandH);
    band.setAttribute("y", lead);
    band.style.opacity = s > 0 && s < 1 ? open : 0;
    const top = up ? Math.max(box.y0, lead + bandH) : box.y0, bot = up ? box.y1 : Math.min(box.y1, lead);
    done.setAttribute("y", top);
    done.setAttribute("height", Math.max(0, bot - top));
    done.style.opacity = 0.17 * open;
  }

  /** How lit a scan slice is, by its distance (in slices) behind the moving scan line: a bright
      line, a trail fading to a light tint, and the tint on everything already scanned. */
  const sliceLevel = (dd, trail) => (dd < -1 ? 0 : dd < 0 ? 0.85 * (dd + 1) : dd < trail ? 0.85 - 0.68 * (dd / trail) : 0.17);
  const pathPts = (dd) => (dd.match(/-?[\d.]+,-?[\d.]+/g) || []).map((q) => q.split(",").map(Number));

  /** A scan of one whole object that follows its geometry. The build slices the object's real
      3D solids by height (assets: drawings[name].scans[group]): slice k is where a horizontal
      plane meets each solid's visible surface, a chevron across a box's two front faces, an arc
      round a cylinder, less what nearer parts hide. The scan line runs down (or up) through the
      slices with a fading trail, a lime gradient beam fans from the phone's camera to the line,
      and the whole object is left lightly tinted. Nearer objects in a room still hide it.
      target: a CSS selector for the object's group. at(t, t0, t1): opens at t0, sweeps, fades out
      by t1. A drawing without slices gets a flat band masked to the object's outline. */
  function Scan(d, cam, target, { layer = "cone", up = false, beam = true } = {}) {
    const root = d.svg.querySelector(target);
    const shapes = [...root.querySelectorAll(SHAPES)], pts = shapes.flatMap(outlinePts);
    const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]);
    const pad = 4;
    const box = { x0: Math.min(...xs) - pad, x1: Math.max(...xs) + pad, y0: Math.min(...ys) - pad, y1: Math.max(...ys) + pad };
    const g = fx("g", {}, host(d, layer)), defs = fx("defs", {}, g), hide = nearer(d, root);
    // the object's own outline, less whatever stands in front of it in the room
    const shapeMask = `vsmask${++uid}`;
    const m = fx("mask", { id: shapeMask, maskUnits: "userSpaceOnUse", x: box.x0, y: box.y0, width: box.x1 - box.x0, height: box.y1 - box.y0 }, defs);
    shapes.forEach((el) => bare(el, "#fff", m));
    hide.forEach((el) => bare(el, "#000", m));
    const c = d.anchor(cam);
    let beamEl = null, lg = null;
    if (beam) {
      const gid = `vsbeam${++uid}`;
      lg = fx("linearGradient", { id: gid, gradientUnits: "userSpaceOnUse", x1: c[0], y1: c[1], x2: c[0], y2: c[1] }, defs);
      [[0, 0.5], [0.6, 0.2], [1, 0.1]].forEach(([o, a]) => fx("stop", { offset: o, "stop-color": LIME, "stop-opacity": a }, lg));
      const beamMask = `vsmask${++uid}`, bm = fx("mask", { id: beamMask, maskUnits: "userSpaceOnUse", x: -1e5, y: -1e5, width: 2e5, height: 2e5 }, defs);
      fx("rect", { x: -1e5, y: -1e5, width: 2e5, height: 2e5, fill: "#fff" }, bm);
      hide.forEach((el) => bare(el, "#000", bm));
      beamEl = fx("polygon", { fill: `url(#${gid})`, mask: `url(#${beamMask})` }, g);
    }
    const sweep = fx("g", { mask: `url(#${shapeMask})` }, g);
    const sliced = ((VS.assets.drawings[d.name] || {}).scans || {})[target.replace(/^#/, "")];

    if (sliced && sliced.some(Boolean)) {
      const N = sliced.length, trail = Math.max(4, Math.round(0.28 * N));
      // WHY: neighbouring slices share edges; anti-aliasing would leave light seams between them,
      // so slices draw crisp and a slight blur (inside the object's crisp outline mask) smooths
      // the steps of the trail.
      const blur = `vsblur${++uid}`;
      fx("feGaussianBlur", { stdDeviation: (1.6 * d.card.u) / d.kk }, fx("filter", { id: blur, x: "-5%", y: "-5%", width: "110%", height: "110%" }, defs));
      const lit = fx("g", { filter: `url(#${blur})` }, sweep);
      const els = sliced.map((dd) => (dd ? fx("path", { d: dd, fill: LIME, "fill-rule": "evenodd", "shape-rendering": "crispEdges" }, lit) : null));
      // the beam fans from the camera to each slice's outline
      const fans = sliced.map((dd) => {
        const q = pathPts(dd);
        if (!q.length) return null;
        const mid = q.reduce((s2, p) => [s2[0] + p[0] / q.length, s2[1] + p[1] / q.length], [0, 0]);
        return { points: hull([c, ...q]).map((p) => p.join(",")).join(" "), mid };
      });
      return {
        g, box, at(t, t0, t1) {
          const open = ease(prog(t, t0, 0.4)) * (1 - ease(prog(t, t1, 0.45)));
          const s = prog(t, t0 + 0.3, Math.max(0.3, t1 - t0 - 0.55)), run = N + trail + 1;
          const lead = up ? -1 + s * run : N + 1 - s * run;
          els.forEach((el, i) => { if (el) el.style.opacity = open * sliceLevel(up ? lead - (i + 1) : i - lead, trail); });
          if (!beamEl) return;
          let k = Math.floor(up ? lead - 0.5 : lead);
          k = Math.max(0, Math.min(N - 1, k));
          for (let j = 0; j < N && !fans[k]; j++) k = Math.max(0, Math.min(N - 1, up ? k - 1 : k + 1));
          const f = fans[k], live = s > 0 && s < 1 && lead > -1 && lead < N + 1;
          if (!f) { beamEl.style.opacity = 0; return; }
          beamEl.setAttribute("points", f.points);
          lg.setAttribute("x2", f.mid[0]); lg.setAttribute("y2", f.mid[1]);
          beamEl.style.opacity = live ? open : 0;
        },
      };
    }

    // fallback: a flat band masked to the outline
    if (beamEl) {
      const mid = [(box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2];
      beamEl.setAttribute("points", hull([c, ...pts]).map((q) => q.join(",")).join(" "));
      lg.setAttribute("x2", mid[0]); lg.setAttribute("y2", mid[1]);
    }
    const bandH = 0.32 * (box.y1 - box.y0);
    const done = fx("rect", { x: box.x0, width: box.x1 - box.x0, height: 0, fill: LIME }, sweep);
    const band = fx("rect", { x: box.x0, width: box.x1 - box.x0, height: bandH, fill: `url(#${bandGradient(defs, up)})` }, sweep);
    return {
      g, box, at(t, t0, t1) {
        const open = ease(prog(t, t0, 0.4)) * (1 - ease(prog(t, t1, 0.45)));
        if (beamEl) beamEl.style.opacity = open;
        sweepBand(band, done, box, prog(t, t0 + 0.3, Math.max(0.3, t1 - t0 - 0.55)), up, bandH, open);
      },
    };
  }

  /** The same lime sweep on a screen's content (the phone's viewfinder), in screen units. */
  function ScreenSweep(s, { up = false } = {}) {
    const defs = fx("defs", {}, s.body), box = { x0: 0, x1: 100, y0: 0, y1: s.H }, bandH = 0.3 * s.H;
    const done = fx("rect", { x: 0, width: 100, height: 0, fill: LIME }, s.body);
    const band = fx("rect", { x: 0, width: 100, height: bandH, fill: `url(#${bandGradient(defs, up)})` }, s.body);
    return { at(t, t0, t1) { const open = ease(prog(t, t0, 0.3)) * (1 - ease(prog(t, t1, 0.45))); sweepBand(band, done, box, prog(t, t0 + 0.2, Math.max(0.3, t1 - t0 - 0.45)), up, bandH, open); } };
  }

  /** Voice: arcs leaving a point (a mouth, a phone), facing one way on screen. */
  function Waves(d, anchor, { dir = 0, spread = 70, n = 3, reach = 120, start = 58 } = {}) {
    const [x, y] = d.anchor(anchor), g = fx("g", {}, d.svg);
    const arcs = Array.from({ length: n }, () => fx("path", ink(d, 3), g));
    return {
      g, at(t, t0, t1) {
        const on = ease(prog(t, t0, 0.3)) * (1 - ease(prog(t, t1, 0.3)));
        arcs.forEach((a, i) => {
          const ph = ((t - t0) * 0.9 + i / n) % 1, r = ((start + ph * reach) * d.card.u) / d.kk;
          const a0 = ((dir - spread / 2) * Math.PI) / 180, a1 = ((dir + spread / 2) * Math.PI) / 180;
          a.setAttribute("d", `M ${x + r * Math.cos(a0)} ${y + r * Math.sin(a0)} A ${r} ${r} 0 0 1 ${x + r * Math.cos(a1)} ${y + r * Math.sin(a1)}`);
          a.style.opacity = t < t0 ? 0 : on * Math.min(1, (1 - ph) * 1.6);
        });
      },
    };
  }

  /** An expanding ring at an anchor (a ping, an alert). */
  function Pulse(d, anchor, { reach = 70, n = 2 } = {}) {
    const [x, y] = d.anchor(anchor), g = fx("g", {}, d.svg);
    const rings = Array.from({ length: n }, () => fx("circle", { cx: x, cy: y, ...ink(d, 2) }, g));
    return {
      g, at(t, t0, t1) {
        const on = ease(prog(t, t0, 0.2)) * (1 - ease(prog(t, t1, 0.3)));
        rings.forEach((c, i) => {
          const ph = ((t - t0) * 0.8 + i / n) % 1;
          c.setAttribute("r", ((8 + ph * reach) * d.card.u) / d.kk);
          c.style.opacity = t < t0 ? 0 : on * (1 - ph);
        });
      },
    };
  }

  // --- screen content -----------------------------------------------------------------------
  /** A group mapped onto a screen (anchors <prefix>-tl/-tr/-bl), clipped to the screen's own
      shape (the element marked data-screen, so content corners match the screen's corners;
      a rounded rect when the drawing marks none), placed in the drawing's screen layer (under
      the hands) or before the website phone's record button. Content is drawn in local units:
      100 across, H down. */
  function ScreenGroup(d, prefix = "scr", { radius = 9 } = {}) {
    const q = quad(d, prefix);
    let parent = d.svg.querySelector('[data-layer="screen"]');
    let before = null;
    if (!parent) { const btn = d.svg.querySelector("[data-ground]"); parent = d.svg; before = btn ? btn.previousElementSibling : null; }
    const id = `vsclip${++uid}`, shape = d.svg.querySelector("[data-screen]");
    if (shape) {
      const outer = fx("g", { "clip-path": `url(#${id})` });
      parent.insertBefore(outer, before);
      const cp = fx("clipPath", { id }, outer);
      bare(shape, "#fff", cp);
      const g = fx("g", { transform: q.matrix }, outer);
      return { g, body: fx("g", {}, g), q, W: 100, H: q.H };
    }
    const g = fx("g", { transform: q.matrix });
    parent.insertBefore(g, before);
    const cp = fx("clipPath", { id }, g);
    fx("rect", { x: 0, y: 0, width: 100, height: q.H, rx: radius }, cp);
    const body = fx("g", { "clip-path": `url(#${id})` }, g);
    return { g, body, q, W: 100, H: q.H };
  }

  const pal = (d) => {
    const r = d.theme.roles, dark = d.theme.name === "dark";
    // Dark mode: screen elements step up from the screen toward the light ink, so they read.
    return dark
      ? { bg: r.top, bar: VS.engine.mix(r.top, d.theme.ink, 0.16), deep: VS.engine.mix(r.top, d.theme.ink, 0.32), dark: d.theme.ink, ink: d.theme.ink, muted: r.muted }
      : { bg: r.top, bar: r.side, deep: r.right, dark: r.accent, ink: d.theme.ink, muted: r.muted };
  };
  const rect = (p, x, y, w, h, r, fill, extra = {}) => fx("rect", { x, y, width: w, height: h, rx: r, fill, ...extra }, p);
  const show = (el, t, t0, dur = 0.35, rise = 4) => { const p = ease(prog(t, t0, dur)); el.style.opacity = p; el.setAttribute("transform", `translate(0 ${(1 - p) * rise})`); };

  /** Screen contents. Each kind returns at(t, t0) for its own little story. */
  const Content = {
    /** Camera viewfinder: corner brackets, a sweeping scan line, then a box around the subject. */
    viewfinder(d, s, { bg = true } = {}) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      if (bg) rect(g, 0, 0, 100, H, 0, P.bar, { opacity: 0.55 });
      const m = 12, L = 14, br = [[m, m + L, m, m, m + L, m], [100 - m - L, m, 100 - m, m, 100 - m, m + L], [m, H - m - L, m, H - m, m + L, H - m], [100 - m - L, H - m, 100 - m, H - m, 100 - m, H - m - L]];
      br.forEach((b) => fx("polyline", { points: `${b[0]},${b[1]} ${b[2]},${b[3]} ${b[4]},${b[5]}`, ...ink(d, 2) }, g));
      fx("line", { x1: 46, y1: H / 2, x2: 54, y2: H / 2, ...ink(d, 1.2) }, g);
      fx("line", { x1: 50, y1: H / 2 - 4, x2: 50, y2: H / 2 + 4, ...ink(d, 1.2) }, g);
      const line = fx("line", { x1: 8, x2: 92, ...ink(d, 2.4) }, g);
      const box = rect(g, 24, H * 0.3, 52, H * 0.4, 4, "none", ink(d, 2));
      return {
        at(t, t0, dur = 2.2) {
          const p = prog(t, t0, dur), y = 10 + (H - 20) * ((Math.sin((p * 2 - 0.25) * 2 * Math.PI) + 1) / 2);
          line.setAttribute("y1", y); line.setAttribute("y2", y);
          line.style.opacity = p > 0 && p < 1 ? 1 : 0;
          box.style.opacity = ease(prog(t, t0 + dur * 0.75, 0.3));
        },
      };
    },
    /** A library drawing seen through the camera, with the viewfinder over it. */
    object(d, s, name) {
      const a = VS.assets.drawings[name], P = pal(d);
      rect(s.body, 0, 0, 100, s.H, 0, P.bg);
      const tpl = document.createElement("template");
      tpl.innerHTML = a.svg;
      const src = tpl.content.firstElementChild;
      const nest = fx("svg", { x: 10, y: s.H * 0.18, width: 80, height: s.H * 0.64, viewBox: src.getAttribute("viewBox"), preserveAspectRatio: "xMidYMid meet" }, s.body);
      [...src.children].forEach((c) => nest.appendChild(c));
      nest.querySelectorAll("polygon,polyline,line,path,ellipse,circle").forEach((n) => {
        if (n.dataset.f) n.setAttribute("fill", d.theme.roles[n.dataset.f]);
        if (n.dataset.ground) n.setAttribute("fill", d.theme.roles[n.dataset.ground] || d.theme.roles.top);
        if (n.dataset.s) n.setAttribute("stroke", d.theme.roles[n.dataset.s]);
        n.setAttribute("vector-effect", "non-scaling-stroke");
        n.style.strokeWidth = `${1.0 * d.card.u}px`;
        n.removeAttribute("data-ground");
      });
      const vf = Content.viewfinder(d, { ...s, body: fx("g", {}, s.body) }, { bg: false });
      vf.underlay = nest;
      return { nest, at(t, t0, dur) { nest.style.opacity = ease(prog(t, t0 - 0.4, 0.4)); vf.at(t, t0, dur); } };
    },
    /** Talking: a waveform that moves while the person speaks. */
    wave(d, s) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H, n = 15;
      rect(g, 0, 0, 100, H, 0, P.bg);
      const ring = fx("circle", { cx: 50, cy: H * 0.82, r: 9, fill: P.dark }, g);
      const bars = Array.from({ length: n }, (_, i) => rect(g, 12 + i * 5.3, 0, 3.4, 1, 1.7, P.ink));
      return {
        at(t, t0, t1 = Infinity) {
          const on = ease(prog(t, t0, 0.3)) * (1 - ease(prog(t, t1, 0.3)));
          bars.forEach((b, i) => {
            const h = 3 + on * 26 * Math.abs(Math.sin(t * 6.3 + i * 0.9) * Math.sin(t * 2.1 + i * 0.37));
            b.setAttribute("y", H * 0.42 - h / 2); b.setAttribute("height", h);
          });
          ring.setAttribute("r", 9 + on * 1.5 * Math.abs(Math.sin(t * 5)));
        },
      };
    },
    /** A list filling in: findings, steps, messages. */
    rows(d, s, { n = 5, check = -1 } = {}) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      rect(g, 0, 0, 100, H, 0, P.bg);
      rect(g, 10, 10, 46, 7, 3, P.dark);
      // rows share the screen's whole height (a phone is tall, a laptop wide)
      const step = Math.min(30, (H - 30) / n), rh = Math.min(20, step * 0.78);
      const rows = Array.from({ length: n }, (_, i) => {
        const r = fx("g", {}, g), y = 24 + i * step;
        rect(r, 8, y, 84, rh, 4, "none", ink(d, 1.1));
        fx("circle", { cx: 16, cy: y + rh / 2, r: Math.min(4, rh * 0.24), fill: i === check ? P.ink : P.bar }, r);
        rect(r, 24, y + rh * 0.28, 40 - (i % 3) * 8, rh * 0.18, 1.4, P.bar);
        rect(r, 24, y + rh * 0.58, 26 + (i % 2) * 10, rh * 0.16, 1.2, P.bar);
        return r;
      });
      return { at(t, t0, step = 0.28) { rows.forEach((r, i) => show(r, t, t0 + i * step)); } };
    },
    /** A ring that fills, then a check: a capture finishing. */
    progress(d, s) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H, R = 22, C = 2 * Math.PI * R;
      rect(g, 0, 0, 100, H, 0, P.bg);
      fx("circle", { cx: 50, cy: H / 2, r: R, ...ink(d, 4), stroke: P.bar }, g);
      const arc = fx("circle", { cx: 50, cy: H / 2, r: R, ...ink(d, 4), transform: `rotate(-90 50 ${H / 2})`, "stroke-dasharray": `${C} ${C}` }, g);
      const tick = fx("polyline", { points: `${40},${H / 2} ${47},${H / 2 + 7} ${61},${H / 2 - 8}`, ...ink(d, 3.4) }, g);
      return {
        at(t, t0, dur = 1.8) {
          arc.setAttribute("stroke-dashoffset", C * (1 - ease(prog(t, t0, dur))));
          const k = ease(prog(t, t0 + dur, 0.35)); tick.style.opacity = k; tick.setAttribute("stroke-dasharray", `${60 * k} 60`);
        },
      };
    },
    /** Messages back and forth (residents, vendors, the agent). */
    chat(d, s, { n = 5 } = {}) {
      // (n grows to fill a tall screen)
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      rect(g, 0, 0, 100, H, 0, P.bg);
      n = Math.max(n, Math.floor((H - 16) / 26));
      const step = Math.min(26, (H - 16) / n);
      const msgs = Array.from({ length: n }, (_, i) => {
        const m = fx("g", {}, g), me = i % 2 === 1, w = 50 + ((i * 17) % 22), y = 10 + i * step;
        const x = me ? 92 - w : 8;
        rect(m, x, y, w, step - 6, 6, me ? P.dark : "none", me ? {} : ink(d, 1.1));
        rect(m, x + 6, y + 5, w - 18, 2.6, 1.3, me ? P.bg : P.bar);
        if (step > 16) rect(m, x + 6, y + 10, w - 28, 2.6, 1.3, me ? P.bg : P.bar);
        return m;
      });
      return { at(t, t0, gap = 0.45) { msgs.forEach((m, i) => show(m, t, t0 + i * gap)); } };
    },
    /** A month where scattered visits gather onto one day: jobs batched into fewer visits. */
    calendar(d, s) {
      const P = pal(d), H = s.H, cw = 84 / 7, ch = Math.min(cw * 1.05, (H - 30) / 5);
      rect(s.body, 0, 0, 100, H, 0, P.bg);
      // the month sits in the middle of a tall screen
      const g = fx("g", { transform: `translate(0 ${Math.max(0, (H - (30 + 5 * ch)) / 2)})` }, s.body);
      rect(g, 8, 8, 40, 6, 3, P.dark);
      const cell = (r, c) => [8 + c * cw + cw / 2, 22 + r * ch + ch / 2];
      for (let r = 0; r < 5; r++) for (let c = 0; c < 7; c++) rect(g, 8 + c * cw + 1, 22 + r * ch + 1, cw - 2, ch - 2, 2, "none", ink(d, 0.9));
      const target = cell(2, 3);
      const day = rect(g, 8 + 3 * cw + 1, 22 + 2 * ch + 1, cw - 2, ch - 2, 2, P.ink);
      const from = [[0, 1], [1, 5], [3, 0], [4, 4], [0, 6], [2, 1]].map(([r, c]) => cell(r, c));
      const dots = from.map(() => fx("circle", { r: 2.2, fill: P.ink }, g));
      return {
        at(t, t0, dur = 1.2) {
          const p = ease(prog(t, t0 + 0.5, dur));
          dots.forEach((dot, i) => {
            const a = from[i]; dot.setAttribute("cx", lerp(a[0], target[0] + (i - 2.5) * 0.9, p)); dot.setAttribute("cy", lerp(a[1], target[1], p));
            dot.style.opacity = ease(prog(t, t0 + i * 0.06, 0.25)) * (1 - prog(t, t0 + 0.5 + dur, 0.2));
          });
          day.style.opacity = ease(prog(t, t0 + 0.5 + dur, 0.3));
        },
      };
    },
    /** A dashboard: sidebar, figures, bars that rise and a line that draws. */
    dashboard(d, s) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      rect(g, 0, 0, 100, H, 0, P.bg);
      rect(g, 0, 0, 16, H, 0, P.bar, { opacity: 0.6 });
      for (let i = 0; i < 5; i++) rect(g, 4, 10 + i * 8, 8, 3, 1.5, i === 1 ? P.dark : P.deep);
      const tiles = [0, 1, 2].map((i) => { const t = fx("g", {}, g); rect(t, 21 + i * 26, 7, 23, 13, 2.5, "none", ink(d, 1)); rect(t, 24 + i * 26, 10, 10, 2.4, 1.2, P.bar); rect(t, 24 + i * 26, 14.5, 14 - i * 3, 3.2, 1.6, P.dark); return t; });
      fx("rect", { x: 21, y: 24, width: 46, height: H - 30, rx: 2.5, ...ink(d, 1) }, g);
      const bars = Array.from({ length: 8 }, (_, i) => rect(g, 25 + i * 5.1, 0, 3.2, 1, 1, i === 5 ? P.dark : P.deep));
      fx("rect", { x: 70, y: 24, width: 25, height: H - 30, rx: 2.5, ...ink(d, 1) }, g);
      const pts = Array.from({ length: 7 }, (_, i) => [73 + i * 3.2, H - 12 - (Math.sin(i * 1.3) * 0.5 + 0.5) * (H - 46) * 0.8 - i * 0.6]);
      const line = fx("polyline", { points: pts.map((p) => p.join(",")).join(" "), ...ink(d, 1.8) }, g);
      const len = pts.reduce((a, p, i) => a + (i ? Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0), 0);
      const hs = [0.45, 0.62, 0.5, 0.78, 0.66, 0.92, 0.58, 0.7];
      return {
        at(t, t0) {
          tiles.forEach((x, i) => show(x, t, t0 + i * 0.15));
          bars.forEach((b, i) => { const h = (H - 40) * hs[i] * ease(prog(t, t0 + 0.4 + i * 0.07, 0.5)); b.setAttribute("y", H - 9 - h); b.setAttribute("height", Math.max(0.01, h)); });
          const k = ease(prog(t, t0 + 0.6, 1.0)); line.setAttribute("stroke-dasharray", `${len * k} ${len}`);
        },
      };
    },
    /** A work board: four columns, one card moving to done. */
    board(d, s) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H, cw = 21;
      rect(g, 0, 0, 100, H, 0, P.bg);
      for (let c = 0; c < 4; c++) {
        rect(g, 4 + c * 24, 6, 16, 3, 1.5, P.deep);
        for (let k = 0; k < 3 - (c % 2); k++) { const y = 13 + k * 13; rect(g, 4 + c * 24, y, cw, 11, 2, "none", ink(d, 1)); rect(g, 7 + c * 24, y + 3, 13, 2.2, 1.1, P.bar); rect(g, 7 + c * 24, y + 6.5, 8, 2.2, 1.1, P.bar); }
      }
      const card = fx("g", {}, g);
      rect(card, 0, 0, cw, 11, 2, P.dark);
      rect(card, 3, 3, 13, 2.2, 1.1, P.bg);
      rect(card, 3, 6.5, 8, 2.2, 1.1, P.bg);
      return {
        at(t, t0, dur = 1.6) {
          const p = ease(prog(t, t0, dur)), c = p * 3, x = 4 + c * 24, y = 13 + 3 * 13 - Math.sin(p * Math.PI) * 6;
          card.setAttribute("transform", `translate(${x} ${y})`);
        },
      };
    },
    /** A portfolio map: buildings appear as markers; one is flagged early. */
    map(d, s, { flag = 3 } = {}) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      rect(g, 0, 0, 100, H, 0, P.bg);
      for (let i = 1; i < 6; i++) fx("line", { x1: 0, y1: (H * i) / 6 + (i % 2) * 3, x2: 100, y2: (H * i) / 6 - (i % 2) * 3, ...ink(d, 0.8), stroke: P.bar }, g);
      for (let i = 1; i < 8; i++) fx("line", { x1: (100 * i) / 8, y1: 0, x2: (100 * i) / 8 + (i % 3) * 3, y2: H, ...ink(d, 0.8), stroke: P.bar }, g);
      const at = [[22, 0.3], [41, 0.62], [63, 0.25], [76, 0.55], [30, 0.78], [55, 0.45]];
      const marks = at.map(([x, f], i) => { const m = fx("g", {}, g); rect(m, x - 4, H * f - 4, 8, 8, 2, i === flag ? P.ink : P.dark); return m; });
      const ping = fx("circle", { cx: at[flag][0], cy: H * at[flag][1], ...ink(d, 1.6) }, g);
      return {
        at(t, t0) {
          marks.forEach((m, i) => show(m, t, t0 + i * 0.12));
          const ph = ((t - t0 - 1.0) * 0.8) % 1; ping.setAttribute("r", 5 + ph * 14); ping.style.opacity = t > t0 + 1.0 ? 1 - ph : 0;
        },
      };
    },
    /** A report page building itself: header, photo, findings. */
    doc(d, s) {
      const P = pal(d), g = fx("g", {}, s.body), H = s.H;
      rect(g, 0, 0, 100, H, 0, P.bg);
      const parts = [];
      const a = fx("g", {}, g); rect(a, 10, 9, 44, 6, 3, P.dark); parts.push(a);
      const b = fx("g", {}, g); rect(b, 10, 21, 36, 26, 3, P.bar); fx("polyline", { points: "12,44 22,30 29,38 35,31 44,44", ...ink(d, 1) }, b); parts.push(b);
      for (let i = 0; i < 4; i++) { const r = fx("g", {}, g); rect(r, 52, 22 + i * 6.5, 36 - (i % 2) * 10, 3, 1.5, P.bar); parts.push(r); }
      for (let i = 0; i < Math.floor((H - 60) / 8); i++) { const r = fx("g", {}, g); rect(r, 10, 56 + i * 8, 80 - (i % 3) * 14, 3, 1.5, P.bar); parts.push(r); }
      return { at(t, t0, step = 0.12) { parts.forEach((p, i) => show(p, t, t0 + i * step)); } };
    },
    /** A real app screen (product-ui capture), shown inside the device's screen. */
    image(d, s, kind, screen, { pan = 0 } = {}) {
      const meta = kind === "mobile" ? { vb: "14 14 393 852", w: 421, h: 880 } : { vb: "0 0 1440 900", w: 1440, h: 900 };
      const nest = fx("svg", { x: 0, y: 0, width: 100, height: s.H, viewBox: meta.vb, preserveAspectRatio: "xMidYMin slice" }, s.body);
      const img = fx("image", { href: `${VS.base}product-ui/${kind}/screens/${screen}.png`, width: meta.w, height: meta.h }, nest);
      return { nest, at(t, t0, dur = 3) { const p = ease(prog(t, t0, dur)) * pan; img.setAttribute("transform", `translate(0 ${-p * meta.h * 0.25})`); } };
    },
  };

  // --- several drawings in one card, and links between them --------------------------------
  /** Lay out several drawings in one card. items: { name, x, y, h, lime } with x, y the centre
      as a share of the card and h the share of the card height the drawing fills. The whole
      group is then centred both ways. Returns the drawings and an overlay SVG for links. */
  function Compose(card, items) {
    const ds = items.map((it) => {
      const d = VS.components.Drawing(card, it.name, { fill: it.h, fillW: it.w ?? it.h * 1.4, lime: it.lime ?? null, limeOff: !it.lime });
      d.place = [it.x * card.w, it.y * card.h];
      return d;
    });
    // union of each drawing's box in card px at its place, then shift everything to centre it
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    ds.forEach((d) => { const w = d.rest.width * d.k, h = d.rest.height * d.k; x0 = Math.min(x0, d.place[0] - w / 2); x1 = Math.max(x1, d.place[0] + w / 2); y0 = Math.min(y0, d.place[1] - h / 2); y1 = Math.max(y1, d.place[1] + h / 2); });
    const dx = card.w / 2 - (x0 + x1) / 2, dy = card.h / 2 - (y0 + y1) / 2;
    ds.forEach((d) => {
      d.place = [d.place[0] + dx, d.place[1] + dy];
      d.home = () => d.look(d.base.cx - (d.place[0] - card.w / 2) / d.k, d.base.cy - (d.place[1] - card.h / 2) / d.k);
      d.home();
    });
    const over = document.createElementNS(NS, "svg");
    over.classList.add("vs-fx-layer");
    over.setAttribute("width", card.w); over.setAttribute("height", card.h);
    Object.assign(over.style, { position: "absolute", left: "0", top: "0", overflow: "visible", pointerEvents: "none" });
    // WHY: links run under the drawings, so each line and its dot tuck under the objects they join.
    card.el.insertBefore(over, card.el.firstChild);
    return { ds, over };
  }

  /** Where an anchor of a drawing sits on the card, in px. */
  const at = (d, n) => d.point(n);
  const centre = (d) => [d.place ? d.place[0] : d.card.w / 2, d.place ? d.place[1] : d.card.h / 2];

  /** A link between two card points: a dashed line that draws on, and a dot that runs along
      it. lime: the running dot is the frame's lime element while it moves. */
  function Link(card, over, a, b, { bend = 0.18, lime = false } = {}) {
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = -(b[1] - a[1]), ny = b[0] - a[0];
    const c = [mx + nx * bend, my + ny * bend];
    const path = document.createElementNS(NS, "path");
    path.classList.add("vs-fx", "vs-link");
    path.setAttribute("d", `M ${a[0]} ${a[1]} Q ${c[0]} ${c[1]} ${b[0]} ${b[1]}`);
    Object.entries({ fill: "none", stroke: card.theme.ink, "stroke-width": 1.6 * card.u, "stroke-linecap": "round" }).forEach(([k, v]) => path.setAttribute(k, v));
    over.appendChild(path);
    const L = path.getTotalLength();
    const dot = document.createElementNS(NS, "circle");
    dot.classList.add(lime ? "vs-dot" : "vs-fx");
    dot.setAttribute("r", (lime ? 10 : 7) * card.u);
    dot.setAttribute("fill", lime ? LIME : card.theme.ink);
    if (lime) { dot.setAttribute("stroke", card.theme.dot); dot.setAttribute("stroke-width", 2 * card.u); }
    over.appendChild(dot);
    return {
      path, dot, L,
      /** Line draws on from t0 over dur; the dot runs over [r0, r0 + rdur], repeat times. */
      at(t, t0, dur, r0 = Infinity, rdur = 0.9, { repeat = 1, out = Infinity } = {}) {
        const p = ease(prog(t, t0, dur)), o = 1 - ease(prog(t, out, 0.4));
        path.style.strokeDasharray = `${L} ${L}`;
        path.style.strokeDashoffset = L * (1 - p);
        path.style.opacity = 0.5 * o;
        const q = prog(t, r0, rdur * repeat);
        if (q <= 0 || q >= 1) { dot.style.opacity = 0; return; }
        const k = (q * repeat) % 1, pt = path.getPointAtLength(ease(k) * L);
        dot.setAttribute("cx", pt.x); dot.setAttribute("cy", pt.y);
        dot.style.opacity = o;
      },
    };
  }

  // --- staged draw-on ---------------------------------------------------------------------
  /** Draw a drawing's groups one after another: stages [{ g: "room", t0, span, dur }].
      Items outside every named group draw with the first stage. */
  function drawStages(d, t, stages, highlightAt = Infinity, clearAt = Infinity) {
    if (!d.stageOf) {
      d.stageOf = d.items.map((it) => {
        const g = it.el.closest("g[id]");
        const i = stages.findIndex((s) => g && (g.id === s.g || g.closest(`#${s.g}`)));
        return i < 0 ? 0 : i;
      });
      d.stageIdx = stages.map((_, si) => d.items.filter((__, k) => d.stageOf[k] === si).length);
    }
    const seen = stages.map(() => 0);
    d.items.forEach((it, k) => {
      const si = d.stageOf[k], st = stages[si], n = d.stageIdx[si], i = seen[si]++;
      const s = st.t0 + (n > 1 ? i / (n - 1) : 0) * st.span, dur = st.dur ?? 0.5;
      const p = ease(prog(t, s, dur));
      if (p >= 1) { it.el.style.strokeDasharray = "none"; it.el.style.strokeDashoffset = 0; }
      else { it.el.style.strokeDasharray = `${it.len} ${it.len}`; it.el.style.strokeDashoffset = it.len * (1 - p); }
      if (it.fill !== "none") it.el.style.fillOpacity = prog(t, s + dur * 0.55, dur * 0.45);
    });
    VS.moves.lime(d, t, highlightAt, clearAt);
  }

  function hull(p) {
    p = p.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = [];
    for (const q of p) { while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop(); lo.push(q); }
    for (const q of p.slice().reverse()) { while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop(); up.push(q); }
    return lo.slice(0, -1).concat(up.slice(0, -1));
  }

  /** Hide the website phone's record button (screens that are not the capture view). */
  const hideButton = (d) => { const b = d.svg.querySelector("[data-ground]"); if (b) { b.style.visibility = "hidden"; if (b.previousElementSibling) b.previousElementSibling.style.visibility = "hidden"; } };

  VS.fx = { hideButton, quad, Scan, ScreenSweep, Waves, Pulse, ScreenGroup, Content, Compose, Link, drawStages, at, centre, svg: fx, ink };
})();
