/* The motion library, part two: people, scans, screens and connected devices.
   Families follow the sales decks: Walk and talk, Talk to the agent, Phone scan, Scan a thing,
   Laptop, Connected, Agents act, Living record, Portfolio, plus draw-ons of the new drawings.
   Same rules as part one (verify.py checks them): imagery only, centred, one lime element at a
   time, light and dark. Data flow: VS.clip() registers each definition; VS.mount() builds it. */
(() => {
  const { Card, Drawing } = VS.components;
  const { draw, lime } = VS.moves;
  const { ease, prog, mix } = VS.engine;
  const F = VS.fx, C = F.Content;
  const LIME = "#a5fc22";
  const one = (f) => Card(f, VS.layout.single(f)[0]);
  const NAME = {
    fridge: "fridge", range: "range", dishwasher: "dishwasher", vanity: "vanity", toilet: "toilet",
    "electrical-panel": "electrical panel", "water-heater": "water heater", furnace: "furnace",
    "washer-dryer": "washer and dryer", thermostat: "thermostat", "rooftop-unit": "rooftop unit",
    condenser: "condenser", "smoke-detector": "smoke detector", toolbox: "tool chest",
  };
  const cap = (s) => s[0].toUpperCase() + s.slice(1);

  /** Draw-on time for a drawing, scaled to its outline count. */
  const span = (d, min = 0.8, max = 2.0) => Math.min(max, Math.max(min, d.items.length * 0.016));

  /** A screen element that turns lime (the frame's one lime element) between t0 and t1. */
  function limeEl(el, ground, t, t0, t1 = Infinity) {
    const h = ease(prog(t, t0, 0.48)) * (1 - ease(prog(t, t1, 0.4)));
    el.style.fill = mix(ground, LIME, h);
    el.dataset.lime = h.toFixed(3);
  }
  /** Centre of a screen (anchors <prefix>-tl/-br) in drawing units. */
  const screenCentre = (d, p = "scr") => { const a = d.anchor(`${p}-tl`), b = d.anchor(`${p}-br`); return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; };

  // 1. Walk and talk: a person scans a room, the phone shows the object, the part lights ------------
  const ROOMS = {
    kitchen: ["range", "dishwasher", "fridge"], bathroom: ["toilet", "vanity"],
    utility: ["water-heater", "electrical-panel", "furnace", "washer-dryer"], living: ["thermostat"],
    roof: ["rooftop-unit", "condenser"],
  };
  const ROOM_STAGES = [{ g: "room", t0: 0.15, span: 0.8, dur: 0.5 }, { g: "objects", t0: 0.55, span: 1.5, dur: 0.5 }, { g: "person", t0: 1.75, span: 0.7, dur: 0.45 }];

  function roomScan(room, obj, mode) {
    const label = { sweep: "", mesh: ", mesh", phone: ", on the phone" }[mode];
    VS.clip({
      id: `walk-${room}-${obj}${mode === "sweep" ? "" : `-${mode}`}`, group: "Walk and talk", name: `Scan the ${NAME[obj]}${label}`,
      build(f) {
        const c = one(f), d = Drawing(c, `room-${room}`, { fill: 0.88, fillW: 0.9, lime: `${obj}-part` });
        const s = F.ScreenGroup(d), view = C.object(d, s, obj);
        const cone = F.Cone(d, "cam", `${obj}-q`);
        const marks = mode === "mesh" ? F.Mesh(d, `${obj}-q`) : F.Cloud(d, `${obj}-q`, { n: 70 });
        const zoomed = mode === "phone";
        const S0 = zoomed ? 3.7 : 2.9, S1 = S0 + 2.3, HL = (zoomed ? S1 + 1.2 : S1) + 0.1;
        const sc = screenCentre(d);
        return {
          duration: HL + 0.48 + 1.6,
          render(t) {
            F.drawStages(d, t, ROOM_STAGES, HL);
            view.at(t, S0, S1 - S0);
            cone.at(t, S0, S1);
            marks.at(t, S0 + 0.3, 1.5, HL + 0.6);
            if (zoomed) VS.moves.zoom(d, t, 2.7, 1.0, 11, sc, S1);
          },
        };
      },
    });
  }
  Object.entries(ROOMS).forEach(([room, objs]) => objs.forEach((o) => roomScan(room, o, "sweep")));
  Object.entries(ROOMS).forEach(([room, objs]) => roomScan(room, objs[0], "mesh"));
  Object.entries(ROOMS).forEach(([room, objs]) => roomScan(room, objs[objs.length > 1 ? 1 : 0], "phone"));
  [["utility", "furnace"], ["kitchen", "fridge"], ["utility", "electrical-panel"]].forEach(([r, o]) => roomScan(r, o, "mesh"));

  // 2. Talk to the agent ------------------------------------------------------------------------
  /** A person talks; the words travel to something on the right, which then lights. */
  function talkTo(id, name, rightName, rightLime, { content = null } = {}) {
    VS.clip({
      id, group: "Talk to the agent", name,
      build(f) {
        const c = one(f);
        const { ds: [p, r], over } = F.Compose(c, [{ name: "person-talk", x: 0.32, y: 0.5, h: 0.78 }, { name: rightName, x: 0.72, y: 0.52, h: 0.42, lime: rightLime }]);
        const waves = F.Waves(p, "mouth", { dir: -15, spread: 80, reach: 90 });
        const link = F.Link(c, over, p.point("mouth"), F.centre(r), { bend: -0.12 });
        const scr = content ? F.ScreenGroup(r) : null, ct = scr ? C[content](r, scr) : null;
        const T1 = 1.3, W0 = 2.0, W1 = 4.6, HL = 5.4;
        return {
          duration: HL + 0.48 + 1.6,
          render(t) {
            draw(p, t, 0.15, 1.0, 0.5);
            draw(r, t, 0.5, span(r, 0.6, 1.2), 0.5, rightLime ? HL : Infinity);
            waves.at(t, W0, W1);
            link.at(t, W0 + 0.3, 0.8, W0 + 0.6, 0.9, { repeat: 3, out: HL + 0.6 });
            if (ct) ct.at(t, W0 + 0.8, 0.3);
          },
        };
      },
    });
  }
  talkTo("talk-record", "Talk, and the record updates", "record-stack", "dot");
  talkTo("talk-report", "Talk, and the report writes itself", "report", "check");
  talkTo("talk-laptop", "Talk, and the team sees it", "laptop", null, { content: "rows" });
  talkTo("talk-calendar", "Talk, and the visit is booked", "calendar", "day");
  talkTo("talk-chat", "Talk, and the resident hears back", "chat", "dots");

  function talkRoom(room, obj) {
    VS.clip({
      id: `talk-${room}`, group: "Talk to the agent", name: `Talk through the ${NAME[obj]}`,
      build(f) {
        const c = one(f), d = Drawing(c, `room-${room}-talk`, { fill: 0.88, fillW: 0.9, lime: `${obj}-part` });
        const waves = F.Waves(d, "mouth", { dir: 150, spread: 80, reach: 80 });
        const HL = 5.6;
        return { duration: HL + 0.48 + 1.6, render(t) { F.drawStages(d, t, ROOM_STAGES, HL); waves.at(t, 2.8, 5.4); } };
      },
    });
  }
  talkRoom("kitchen", "fridge");
  talkRoom("living", "thermostat");

  // 3. Phone scan: the website phone, with what its screen shows -----------------------------------
  function phoneClip(id, name, setup, { duration = 6.5, recordAt = null } = {}) {
    VS.clip({
      id, group: "Phone scan", name,
      build(f) {
        const c = one(f), d = Drawing(c, "phone", { fill: 0.62, fillW: 0.62, limeOff: recordAt === null });
        const s = F.ScreenGroup(d), T0 = 1.35;
        if (recordAt === null) F.hideButton(d);
        const step = setup(d, s, T0);
        return { duration, render(t) { draw(d, t, 0.15, 0.9, 0.5, recordAt ?? Infinity); step(t); } };
      },
    });
  }
  phoneClip("phone-viewfinder", "Viewfinder, scanning", (d, s, T0) => { const v = C.viewfinder(d, s); return (t) => v.at(t, T0, 2.6); }, { duration: 6.4, recordAt: 4.3 });
  phoneClip("phone-progress", "Capture finishing", (d, s, T0) => { const v = C.progress(d, s); return (t) => v.at(t, T0, 1.8); }, { duration: 6.2, recordAt: 3.9 });
  phoneClip("phone-findings", "Findings fill in", (d, s, T0) => { const v = C.rows(d, s, { n: 6, check: 2 }); return (t) => v.at(t, T0, 0.3); });
  phoneClip("phone-chat", "Resident updates", (d, s, T0) => { const v = C.chat(d, s, { n: 6 }); return (t) => v.at(t, T0, 0.45); });
  phoneClip("phone-calendar", "Visits batched into one day", (d, s, T0) => { const v = C.calendar(d, s); return (t) => v.at(t, T0, 1.3); });
  phoneClip("phone-voice", "Talking to the agent", (d, s, T0) => { const v = C.wave(d, s); return (t) => v.at(t, T0, 5.2); });
  phoneClip("phone-report", "Report ready", (d, s, T0) => { const v = C.doc(d, s); return (t) => v.at(t, T0, 0.12); });
  phoneClip("phone-mesh", "Mesh on the screen", (d, s, T0) => { const v = C.viewfinder(d, s), m = F.Mesh(d, "scr", { nx: 6, ny: 12, layer: null }); return (t) => { v.at(t, T0, 2.4); m.at(t, T0 + 0.3, 1.6); }; });
  phoneClip("phone-points", "Points captured", (d, s, T0) => { const v = C.viewfinder(d, s), m = F.Cloud(d, "scr", { n: 120, layer: null }); return (t) => { v.at(t, T0, 2.4); m.at(t, T0 + 0.2, 1.8); }; }, { recordAt: 4.4 });
  ["dishwasher", "fridge", "range", "washer-dryer", "vanity", "toilet", "water-heater", "furnace", "electrical-panel", "thermostat", "smoke-detector", "condenser", "rooftop-unit", "toolbox"].forEach((o) => {
    phoneClip(`phone-sees-${o}`, `The ${NAME[o]} in the viewfinder`, (d, s, T0) => { const v = C.object(d, s, o); return (t) => v.at(t, T0 + 0.3, 2.4); }, { duration: 6.4, recordAt: 4.4 });
  });
  [["field-home", 0], ["manager-work", 0], ["work-order", 0.6], ["report", 0.6], ["manager-home", 0], ["inspections", 0.4]].forEach(([scr, pan]) => {
    phoneClip(`phone-app-${scr}`, `App: ${scr.replace("-", " ")}`, (d, s, T0) => { const v = C.image(d, s, "mobile", scr, { pan }); return (t) => { v.nest.style.opacity = ease(prog(t, T0, 0.4)); v.at(t, T0 + 0.6, 3); }; });
  });

  // 4. Scan a thing: a phone held up to one object -------------------------------------------------
  const SCAN = ["dishwasher", "fridge", "range", "washer-dryer", "vanity", "toilet", "water-heater", "furnace", "condenser", "rooftop-unit", "electrical-panel", "thermostat", "smoke-detector", "toolbox"];
  function scanThing(o, mode) {
    VS.clip({
      id: `scan-${o}${mode === "mesh" ? "-mesh" : ""}`, group: "Scan a thing", name: `${cap(NAME[o])}${mode === "mesh" ? ", mesh" : ""}`,
      build(f) {
        const c = one(f), d = Drawing(c, `scan-${o}`, { fill: 0.74, fillW: 0.86, lime: "obj-part" });
        const s = F.ScreenGroup(d), view = C.object(d, s, o);
        const cone = F.Cone(d, "cam", "obj-q");
        const marks = mode === "mesh" ? F.Mesh(d, "obj-q") : F.Cloud(d, "obj-q", { n: 80 });
        const S0 = 2.3, S1 = 4.6, HL = 4.7;
        const st = [{ g: "objects", t0: 0.15, span: span(d, 0.8, 1.4), dur: 0.5 }, { g: "person", t0: 1.3, span: 0.4, dur: 0.4 }];
        return { duration: HL + 0.48 + 1.6, render(t) { F.drawStages(d, t, st, HL); view.at(t, S0, S1 - S0); cone.at(t, S0, S1); marks.at(t, S0 + 0.3, 1.5, HL + 0.6); } };
      },
    });
  }
  SCAN.forEach((o) => scanThing(o, "points"));
  ["dishwasher", "fridge", "washer-dryer", "furnace", "electrical-panel", "rooftop-unit"].forEach((o) => scanThing(o, "mesh"));

  // 5. Laptop: the detailed laptop and what its screen shows ----------------------------------------
  function laptopClip(id, name, setup, { duration = 6.6, zoomIn = false } = {}) {
    VS.clip({
      id, group: "Laptop", name,
      build(f) {
        const c = one(f), d = Drawing(c, "laptop", { fill: 0.7, fillW: 0.78, limeOff: true });
        const s = F.ScreenGroup(d, "scr", { radius: 2 }), T0 = 1.9;
        const step = setup(d, s, T0), sc = screenCentre(d);
        return { duration, render(t) { draw(d, t, 0.15, span(d, 1.0, 1.6), 0.5); step(t); if (zoomIn) VS.moves.zoom(d, t, T0 + 0.2, 1.3, 1.9, sc); } };
      },
    });
  }
  laptopClip("laptop-dashboard", "Spend and work at a glance", (d, s, T0) => { const v = C.dashboard(d, s); return (t) => v.at(t, T0); });
  laptopClip("laptop-board", "A job moves to done", (d, s, T0) => { const v = C.board(d, s); return (t) => v.at(t, T0 + 0.4, 1.8); });
  laptopClip("laptop-map", "Every property, one flagged early", (d, s, T0) => { const v = C.map(d, s); return (t) => v.at(t, T0); });
  laptopClip("laptop-chat", "Residents kept informed", (d, s, T0) => { const v = C.chat(d, s, { n: 4 }); return (t) => v.at(t, T0, 0.45); });
  laptopClip("laptop-calendar", "Jobs batched into fewer visits", (d, s, T0) => { const v = C.calendar(d, s); return (t) => v.at(t, T0, 1.3); });
  laptopClip("laptop-report", "Condition report, ready", (d, s, T0) => { const v = C.doc(d, s); return (t) => v.at(t, T0, 0.1); });
  laptopClip("laptop-findings", "Findings from the capture", (d, s, T0) => { const v = C.rows(d, s, { n: 4 }); return (t) => v.at(t, T0, 0.3); });
  laptopClip("laptop-zoom-dashboard", "Into the dashboard", (d, s, T0) => { const v = C.dashboard(d, s); return (t) => v.at(t, T0 + 0.6); }, { zoomIn: true, duration: 7.0 });
  [["maintenance-board", 0], ["reports", 0], ["locations", 0]].forEach(([scr]) => {
    laptopClip(`laptop-app-${scr}`, `App: ${scr.replace("-", " ")}`, (d, s, T0) => { const v = C.image(d, s, "desktop", scr); return (t) => { v.nest.style.opacity = ease(prog(t, T0, 0.5)); }; });
  });
  laptopClip("laptop-app-board-zoom", "App: board, closer", (d, s, T0) => { const v = C.image(d, s, "desktop", "maintenance-board"); return (t) => { v.nest.style.opacity = ease(prog(t, T0, 0.5)); }; }, { zoomIn: true, duration: 7.0 });

  // 6. Connected: devices and channels linked by the record ---------------------------------------
  /** items: compose items; links: [from, to, {anchorA, anchorB, lime, t0, repeat, bend}];
      screens: [[itemIndex, kind]]; limeAt: [itemIndex, time] lights that item's lime part. */
  function connected(id, name, items, links, { screens = [], limeAt = null, duration = 7.2, group = "Connected" } = {}) {
    VS.clip({
      id, group, name,
      build(f) {
        const c = one(f);
        const { ds, over } = F.Compose(c, items);
        const sc = screens.map(([i, kind, opt]) => { const g = F.ScreenGroup(ds[i], "scr", { radius: ds[i].name === "laptop" ? 2 : 9 }); if (kind !== "viewfinder") F.hideButton(ds[i]); return { v: C[kind](ds[i], g, opt), t0: opt?.t0 ?? 2.0 }; });
        const ls = links.map(([a, b, o = {}]) => ({ l: F.Link(c, over, o.a ? ds[a].point(o.a) : F.centre(ds[a]), o.b ? ds[b].point(o.b) : F.centre(ds[b]), { bend: o.bend ?? 0.15, lime: !!o.lime }), o }));
        return {
          duration,
          render(t) {
            ds.forEach((d, i) => draw(d, t, 0.15 + i * 0.18, span(d, 0.6, 1.1), 0.45, limeAt && limeAt[0] === i ? limeAt[1] : Infinity));
            ls.forEach(({ l, o }, i) => l.at(t, (o.t0 ?? 1.6) + i * (o.stagger ?? 0.12), 0.7, (o.r0 ?? 2.3) + i * (o.rstep ?? 0.25), o.rdur ?? 0.9, { repeat: o.repeat ?? 2, out: o.out ?? Infinity }));
            sc.forEach(({ v, t0 }) => v.at(t, t0));
          },
        };
      },
    });
  }
  const P = (x, y, h, extra = {}) => ({ x, y, h, ...extra });
  connected("sync-phone-laptop", "Phone to laptop", [{ name: "phone", ...P(0.3, 0.52, 0.3) }, { name: "laptop", ...P(0.7, 0.5, 0.5) }],
    [[0, 1, { lime: true, repeat: 3, a: "screen" }]], { screens: [[1, "rows", { t0: 3.4 }]] });
  connected("capture-record-laptop", "Capture, record, team", [{ name: "phone", ...P(0.17, 0.52, 0.24) }, { name: "record-stack", ...P(0.5, 0.5, 0.32) }, { name: "laptop", ...P(0.83, 0.5, 0.42) }],
    [[0, 1, { r0: 2.2, a: "screen" }], [1, 2, { lime: true, r0: 3.3, rstep: 0 }]], { screens: [[2, "dashboard", { t0: 4.2 }]], duration: 7.6 });
  connected("person-record-laptop", "Walk and talk, then the team sees it", [{ name: "person-scan", ...P(0.18, 0.5, 0.74) }, { name: "record-stack", ...P(0.52, 0.55, 0.34) }, { name: "laptop", ...P(0.83, 0.5, 0.4) }],
    [[0, 1, { a: "cam", r0: 2.4 }], [1, 2, { lime: true, r0: 3.4, rstep: 0 }]], { screens: [[2, "rows", { t0: 4.2 }]], duration: 7.6 });
  connected("team-to-laptop", "The whole team, one record", [{ name: "phone", ...P(0.2, 0.2, 0.2) }, { name: "phone", ...P(0.2, 0.5, 0.2) }, { name: "phone", ...P(0.2, 0.8, 0.2) }, { name: "laptop", ...P(0.7, 0.5, 0.5) }],
    [[0, 3, { bend: 0.08 }], [1, 3, { bend: 0 }], [2, 3, { bend: -0.08, lime: true }]], { screens: [[3, "board", { t0: 3.2 }]] });
  connected("dispatch-to-vendor", "The job goes to the vendor", [{ name: "laptop", ...P(0.3, 0.5, 0.5) }, { name: "phone", ...P(0.72, 0.52, 0.3) }],
    [[0, 1, { lime: true, a: "screen", repeat: 2 }]], { screens: [[0, "board", { t0: 1.6 }], [1, "rows", { t0: 3.6 }]] });
  connected("resident-manager", "Resident and manager, in step", [{ name: "phone", ...P(0.28, 0.5, 0.34) }, { name: "phone", ...P(0.72, 0.5, 0.34) }],
    [[0, 1, { bend: 0.2, lime: true, repeat: 2 }], [1, 0, { bend: 0.2, r0: 4.2 }]], { screens: [[0, "chat", { t0: 1.6 }], [1, "chat", { t0: 2.6 }]] });
  connected("thermostat-alert", "A reading becomes an alert", [{ name: "thermostat", ...P(0.3, 0.5, 0.34) }, { name: "phone", ...P(0.7, 0.52, 0.32) }],
    [[0, 1, { a: "dial", lime: true, repeat: 2 }]], { screens: [[1, "rows", { t0: 3.6 }]] });
  connected("detector-alert", "The detector reports in", [{ name: "smoke-detector", ...P(0.3, 0.55, 0.22) }, { name: "phone", ...P(0.7, 0.52, 0.32) }],
    [[0, 1, { a: "sensor", lime: true, repeat: 2 }]], { screens: [[1, "chat", { t0: 3.6 }]] });
  connected("building-record-laptop", "The asset's living record", [{ name: "building", ...P(0.2, 0.5, 0.44) }, { name: "record-stack", ...P(0.52, 0.55, 0.32) }, { name: "laptop", ...P(0.83, 0.5, 0.4) }],
    [[0, 1, { r0: 2.4 }], [1, 2, { lime: true, r0: 3.4, rstep: 0 }]], { screens: [[2, "map", { t0: 4.2 }]], duration: 7.6 });
  connected("learning-loop", "Always learning", [{ name: "record-stack", ...P(0.3, 0.55, 0.34) }, { name: "server", ...P(0.7, 0.5, 0.42), lime: "led" }],
    [[0, 1, { bend: 0.35, repeat: 3 }], [1, 0, { bend: 0.35, repeat: 3, r0: 2.75 }]], { limeAt: [1, 5.4], duration: 7.6 });
  connected("own-model", "Your own model, from your captures", [{ name: "phone", ...P(0.17, 0.52, 0.24) }, { name: "server", ...P(0.5, 0.5, 0.4), lime: "led" }, { name: "laptop", ...P(0.83, 0.5, 0.38) }],
    [[0, 1, { a: "screen", repeat: 2 }], [1, 2, { r0: 3.4, rstep: 0, repeat: 2 }]], { limeAt: [1, 5.6], screens: [[2, "dashboard", { t0: 4.2 }]], duration: 7.8 });
  connected("portfolio-map", "Every building on one map", [{ name: "building", ...P(0.15, 0.22, 0.26) }, { name: "building", ...P(0.15, 0.52, 0.26) }, { name: "building", ...P(0.15, 0.82, 0.26) }, { name: "laptop", ...P(0.66, 0.5, 0.52) }],
    [[0, 3, { bend: 0.06 }], [1, 3, { bend: 0 }], [2, 3, { bend: -0.06 }]], { screens: [[3, "map", { t0: 2.8 }]], group: "Portfolio" });

  // The hub: the record in the middle, the channels it talks through around it.
  const RING = [["envelope", "seal"], ["chat", "dots"], ["sheet", "cell"], ["calendar", "day"], ["phone", "record"], ["report", "check"]];
  const ringItems = (centreLime = null) => [{ name: "record-stack", x: 0.5, y: 0.5, h: 0.28, lime: centreLime }, ...RING.map(([n], i) => {
    const a = (Math.PI * 2 * i) / RING.length - Math.PI / 2;
    return { name: n, x: 0.5 + 0.34 * Math.cos(a), y: 0.5 + 0.37 * Math.sin(a), h: n === "phone" ? 0.17 : 0.16 };
  })];
  connected("hub-in", "Everything into one record", ringItems("dot"), RING.map((_, i) => [i + 1, 0, { bend: 0.1, t0: 1.6, r0: 2.4, rstep: 0.15, repeat: 1 }]), { limeAt: [0, 4.6], duration: 7.0 });
  RING.forEach(([n, part], k) => {
    const items = ringItems();
    items[k + 1].lime = part;
    connected(`hub-out-${n}`, `The record reaches out: ${n}`, items, RING.map((_, i) => (i === k ? [0, i + 1, { bend: 0.1, t0: 1.6, r0: 2.6, repeat: 2 }] : [i + 1, 0, { bend: 0.1, t0: 1.6, r0: 9, repeat: 1 }])), { limeAt: [k + 1, 4.6], duration: 7.0 });
  });

  // 7. Agents act: quotes, bills, scheduling, resident updates, reporting --------------------------
  const ACT = "Agents act";
  connected("best-quote", "Best quote found", [{ name: "quote", ...P(0.14, 0.5, 0.3, { w: 0.17 }) }, { name: "quote", ...P(0.37, 0.5, 0.3, { w: 0.17 }), lime: "price" }, { name: "quote", ...P(0.6, 0.5, 0.3, { w: 0.17 }) }, { name: "badge", ...P(0.86, 0.52, 0.18) }],
    [[1, 3, { bend: -0.25, r0: 3.4 }]], { limeAt: [1, 2.8], group: ACT });
  connected("bill-checked", "Every bill checked", [{ name: "invoice", ...P(0.35, 0.5, 0.5), lime: "stamp" }, { name: "quote", ...P(0.7, 0.5, 0.4) }],
    [[1, 0, { bend: 0.2, r0: 2.4, repeat: 2 }]], { limeAt: [0, 4.4], group: ACT });
  connected("jobs-batched", "Jobs batched into fewer visits", [{ name: "chat", ...P(0.15, 0.2, 0.16) }, { name: "chat", ...P(0.15, 0.5, 0.16) }, { name: "chat", ...P(0.15, 0.8, 0.16) }, { name: "calendar", ...P(0.65, 0.5, 0.42), lime: "day" }],
    [[0, 3, { bend: 0.06 }], [1, 3, { bend: 0 }], [2, 3, { bend: -0.06 }]], { limeAt: [3, 4.4], group: ACT });
  connected("resident-intake", "Intake, scheduling, follow-up", [{ name: "chat", ...P(0.15, 0.5, 0.22) }, { name: "calendar", ...P(0.5, 0.5, 0.32) }, { name: "badge", ...P(0.85, 0.52, 0.2) }],
    [[0, 1, { r0: 2.2, rstep: 0 }], [1, 2, { r0: 3.3, rstep: 0, lime: true }]], { group: ACT });
  connected("capture-to-approval", "Capture, report, quote, approved", [{ name: "phone", ...P(0.11, 0.52, 0.2) }, { name: "report", ...P(0.37, 0.5, 0.26) }, { name: "quote", ...P(0.62, 0.5, 0.26) }, { name: "badge", ...P(0.87, 0.52, 0.16) }],
    [[0, 1, { r0: 2.2, rstep: 0, a: "screen" }], [1, 2, { r0: 3.2, rstep: 0 }], [2, 3, { r0: 4.2, rstep: 0, lime: true }]], { duration: 7.6, group: ACT });
  connected("owner-reporting", "Owner reporting, without the chasing", [{ name: "report", ...P(0.3, 0.5, 0.44), lime: "check" }, { name: "envelope", ...P(0.72, 0.52, 0.26) }],
    [[0, 1, { r0: 2.4, repeat: 2 }]], { limeAt: [0, 4.4], group: ACT });
  connected("early-warning", "Issues flagged before they grow", [{ name: "building", ...P(0.32, 0.5, 0.5) }, { name: "phone", ...P(0.75, 0.52, 0.3) }],
    [[0, 1, { lime: true, repeat: 2 }]], { screens: [[1, "rows", { t0: 3.6 }]], group: ACT });
  connected("ask-plain-words", "Ask in plain words", [{ name: "chat", ...P(0.2, 0.5, 0.22) }, { name: "record-stack", ...P(0.52, 0.52, 0.3) }, { name: "chat", ...P(0.84, 0.5, 0.22), lime: "dots" }],
    [[0, 1, { r0: 2.2, rstep: 0 }], [1, 2, { r0: 3.2, rstep: 0 }]], { limeAt: [2, 4.4], group: ACT });
  connected("brief-before-job", "A brief before every job", [{ name: "record-stack", ...P(0.25, 0.55, 0.3) }, { name: "report", ...P(0.52, 0.5, 0.32) }, { name: "phone", ...P(0.8, 0.52, 0.26) }],
    [[0, 1, { r0: 2.2, rstep: 0 }], [1, 2, { r0: 3.2, rstep: 0, lime: true }]], { screens: [[2, "doc", { t0: 4.2 }]], duration: 7.4, group: ACT });

  // 8. Living record: captures build the unit's record layer by layer ----------------------------
  VS.clip({
    id: "record-builds", group: "Living record", name: "The record builds, layer by layer",
    build(f) {
      const c = one(f), d = Drawing(c, "record-stack", { fill: 0.5, fillW: 0.6, lime: "dot" });
      const layers = [0, 1, 2, 3].map((k) => d.svg.querySelector(`#layer-${k}`));
      VS.moves.shown(d);
      const top = [...d.items].filter((it) => !it.el.closest("[id^=layer-]"));
      const DROP = d.rest.height * 0.6, HL = 3.6;
      return {
        duration: HL + 0.48 + 1.6,
        render(t) {
          layers.forEach((g, k) => { const p = ease(prog(t, 0.3 + k * 0.45, 0.6)); g.setAttribute("transform", `translate(0 ${-(1 - p) * DROP})`); g.style.opacity = prog(t, 0.3 + k * 0.45, 0.3); });
          top.forEach((it) => { it.el.style.opacity = ease(prog(t, 2.2, 0.5)); });
          lime(d, t, HL);
        },
      };
    },
  });
  connected("captures-into-record", "Every capture joins the record", [{ name: "phone", ...P(0.27, 0.52, 0.32) }, { name: "record-stack", ...P(0.7, 0.55, 0.34), lime: "dot" }],
    [[0, 1, { a: "screen", repeat: 3 }]], { limeAt: [1, 5.0], screens: [[0, "viewfinder", { t0: 1.4 }]], group: "Living record" });
  connected("unit-record", "One living record per unit", [{ name: "unit-plan", ...P(0.3, 0.5, 0.42) }, { name: "record-stack", ...P(0.74, 0.55, 0.34), lime: "dot" }],
    [[0, 1, { repeat: 2 }]], { limeAt: [1, 4.6], group: "Living record" });
  connected("floors-records", "A record for every floor", [{ name: "building-floors", ...P(0.3, 0.5, 0.56) }, { name: "record-stack", ...P(0.75, 0.3, 0.2) }, { name: "record-stack", ...P(0.75, 0.7, 0.2), lime: "dot" }],
    [[0, 1, { bend: 0.1 }], [0, 2, { bend: -0.1 }]], { limeAt: [2, 4.6], group: "Living record" });

  connected("portfolio-warning", "One building flagged early", [{ name: "building", ...P(0.2, 0.5, 0.34) }, { name: "building", ...P(0.5, 0.5, 0.34) }, { name: "building", ...P(0.8, 0.5, 0.34), lime: "unit" }],
    [], { limeAt: [2, 3.4], group: "Portfolio" });
  connected("portfolio-report", "Portfolio updates, ready", [{ name: "building", ...P(0.18, 0.3, 0.26) }, { name: "building", ...P(0.18, 0.72, 0.26) }, { name: "report", ...P(0.55, 0.5, 0.42), lime: "check" }, { name: "envelope", ...P(0.86, 0.52, 0.2) }],
    [[0, 2, { bend: 0.08 }], [1, 2, { bend: -0.08 }], [2, 3, { r0: 4.0, rstep: 0 }]], { limeAt: [2, 3.4], group: "Portfolio" });

  // 9. The new drawings, drawn on (the person, props, rooms) ------------------------------------
  const PROP_PART = { "record-stack": "dot", report: "check", calendar: "day", chat: "dots", envelope: "seal", sheet: "cell", quote: "price", invoice: "stamp", server: "led", badge: null, "person-scan": null, "person-talk": null, "person-stand": null };
  const PROP_NAME = { "record-stack": "Living record", report: "Report", calendar: "Calendar", chat: "Message", envelope: "Email", sheet: "Sheet", quote: "Quote", invoice: "Bill", server: "Your own model", badge: "Approved", "person-scan": "Person scanning", "person-talk": "Person talking", "person-stand": "Person" };
  Object.entries(PROP_PART).forEach(([n, part]) => VS.clip({
    id: `draw-${n}`, group: "Draw", name: PROP_NAME[n],
    build(f) {
      const c = one(f), tall = n.startsWith("person");
      const d = Drawing(c, n, { fill: tall ? 0.8 : 0.5, fillW: tall ? 0.5 : 0.62, lime: part, limeOff: !part });
      const sp = span(d), hl = 0.2 + sp + 0.6 + 0.25;
      return { duration: hl + 0.48 + 1.5, render(t) { draw(d, t, 0.2, sp, 0.6, part ? hl : Infinity); } };
    },
  }));
  Object.entries(ROOMS).forEach(([room, objs]) => VS.clip({
    id: `draw-room-${room}`, group: "Draw", name: `Room: ${room}`,
    build(f) {
      const c = one(f), d = Drawing(c, `room-${room}`, { fill: 0.88, fillW: 0.9, lime: `${objs[0]}-part` });
      return { duration: 3.4 + 0.48 + 1.5, render(t) { F.drawStages(d, t, ROOM_STAGES, 3.4); } };
    },
  }));

  // 10. Tiles of the new drawings: each draws, then the lime walks tile to tile -------------------
  function tiles(id, name, names, parts) {
    VS.clip({
      id, group: "Tiles", name,
      build(f) {
        const boxes = VS.layout.grid(f, names.length > 4 ? 3 : names.length, names.length > 4 ? 2 : 1);
        const ds = names.map((n, i) => Drawing(Card(f, boxes[i]), n, { fill: 0.56, fillW: 0.7, lime: parts[i], limeOff: !parts[i] }));
        const T = 2.2, STEP = 0.9;
        return {
          duration: T + STEP * names.length + 0.8,
          render(t) { ds.forEach((d, i) => draw(d, t, 0.15 + i * 0.12, 0.9, 0.45, parts[i] ? T + i * STEP : Infinity, parts[i] ? T + (i + 1) * STEP - 0.1 : Infinity)); },
        };
      },
    });
  }
  tiles("tiles-channels", "Channels, one at a time", ["envelope", "chat", "sheet", "calendar", "report", "quote"], ["seal", "dots", "cell", "day", "check", "price"]);
  tiles("tiles-people", "Scan, talk, stand", ["person-scan", "person-talk", "person-stand"], [null, null, null]);
  tiles("tiles-agents", "Quote, bill, record", ["quote", "invoice", "record-stack"], ["price", "stamp", "dot"]);
})();
