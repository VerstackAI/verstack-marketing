# Changelog

## 2026-11-26, people face the camera squarely

- A person facing the camera now faces it squarely, head and body together: symmetric head with both ears, shoulders level, feet turned out a little. Before, the body faced along the floor's axis and the three-quarter head read as turned. The scanning person still faces into the scene.
- Sleeves are T-shirt sleeves cut straight across the arm (they were round-ended and puffed).
- The hand-held phone can face any direction.

## 2026-11-26, draw order checked, people turned to the isometric angle

- New draw-order check in the illustration build: every solid is recorded in 3D, and a part drawn after one it lies behind fails the build. It found and fixed 23 faults: electrical panel conduits and furnace vent drawn before the body they sit on, the water heater's gas pipe over its valve, the laptop hinge and lid before the base, the living-room sofa cushions over the sofa arm, a unit-plan counter post, and one part in the private drawing.
- Toilet: the oversized seat hinges are now small blocks on the bowl's back rim, hidden by the closed lid as on a real toilet.
- People: the head is built in 3D and turns with the body (three-quarters from the front; hair, one ear and a sliver of cheek from behind), with a smooth hairline. The neck goes into the collar. Shoulders slope; short sleeves; each arm and hand is one connected shape, with no outline across the shoulder.
- Talk clips mirrored: the person faces down-left, so the record, laptop or calendar they talk to now sits on their left.

## 2026-11-26, scans follow the geometry

- The scan line now follows each object's 3D shape instead of a flat bar: the build slices the object's real solids by height, so the line runs as a chevron across a box's two front faces and an arc round a cylinder, and nearer parts hide it. A beam fans from the phone to the current line; a fading trail leaves the whole object tinted.
- `iso.py` records every box, slab, cylinder and upright prism drawn inside an `obj-<name>` group (`d.solid` for hand-drawn solids) and exports 64 slices per scan target in `anchors.json`; `design-system/build.py` ships them in `assets.js`.

## 2026-11-26, one shape per part, gradient scans

- People redrawn: each part is one shape with one outline (a whole sleeve, the trousers, head with neck and ears), shoes drawn under the trouser hems, hair with a hairline, a gap between the legs, elbows at chest height.
- The hand-held phone has a rounded body, and its screen's corners follow the body's. Screen content is clipped to each screen's real shape (the website phone, the hand-held phone, the laptop).
- The message bubble and its tail are one shape.
- Water heater redrawn: drip pan, rounded top, rating label and control valve on the slanted sides, relief valve with its discharge pipe, draft hood.
- Scans are a lime gradient now: a beam from the phone to the object's whole outline and a band sweeping over its exact shape. The cone, sweep line, points and mesh are gone. Clips renamed: `-mesh` to `-rise`, `phone-mesh` to `phone-sweep`, `phone-points` to `phone-captured`.
- New drawing tools in `illustrations/iso.py`: `blob` (merge outlines into one shape), `capsule2`, `disc2` and `prism` (any flat face pushed into a solid, one outline). The build needs `shapely`.

## 2026-11-26, people, scans, devices: 148 new clips

- New drawings in the same style: a person (scanning with a phone held up, talking into a phone, standing), a hand-held phone, five cutaway rooms (kitchen, bathroom, utility, living room, roof), fourteen objects with a phone held up to them, and ten props for the deck's story (living record, report, calendar, message, email, sheet, quote, bill, your own model, approved).
- Redrawn because they read as primitive: toilet (tank against the wall, seat, closed lid, hinges), paint (tray with ridges and a paint well, roller, can with label and handle, brush), laptop (keys, trackpad, speakers, hinge, thin bezel, white screen), toolbox (rolling chest), thermostat (round dial on a wall plate), smoke detector (vents, sensor dome).
- New effects in `src/fx.js`: scan cone with a sweep, captured points, mesh, voice waves, pulses, content mapped exactly onto phone and laptop screens (viewfinder, the object seen through the camera, waveform, findings, chat, calendar, dashboard, board, map, report, real app captures), compositions of several drawings, and links with a running dot.
- 148 new clips in families named from the sales decks: Walk and talk (21), Talk to the agent (7), Phone scan (29), Scan a thing (20), Laptop (12), Connected (19), Agents act (9), Living record (4), Portfolio (3), new draw-ons (18) and tiles (3). 198 clips in all.
- Rules: people are one figure; scans, voice and links are ink only; schematic screens only when the device is the subject; clip names use the deck's words.
- The catalog builds each clip only when it scrolls near the screen.

## 2026-11-19, one line width everywhere

- The drawing files now scale their lines with the drawing, at the clips' rule: the heaviest line is 0.3% of the drawing's longer side, the others in proportion. Before, the files used a fixed 1.25 to 2 px line, so a drawing shown small (a tile, a thumbnail) looked much thicker and darker than its clip.
- Clips are unchanged (they only read the files' widths as relative weights; frames compared pixel for pixel). The five still samples with drawings are re-rendered.

## 2026-11-19, clean phone screens

- The six phone screens are re-captured without the design canvas's home indicator (the grey bar under the menu) and the shell's drop shadow. Everything outside the phone's rounded corners is now transparent, so no grey shows at the corners on any card.
- `capture.py` does this on every run and has a `--mobile-only` option. App content and anchor boxes are unchanged.
- The four phone clips (both modes) and the product phone still are re-rendered; all 100 clips pass.

## 2026-11-19, layering

- The walk trail and its dot now sit in the unit plan's floor layer, so walls and furniture in front of them hide them. The rug and door swing moved below that layer.
- The ladder is rebuilt as solids: rails are bars with thickness, steps run into the rails, parts drawn far to near so the right rail hides the step ends and the back legs sit behind.
- New rule: nothing shows through a solid. 18 affected clips re-rendered; all pass.

## 2026-11-19, toned drawings, smaller lime parts

- Drawings are now toned like the phone on verstack.ai: flat fills by the way each face turns (top lightest, left light grey, right darker, curved sides between) and a dark accent for glass and displays. New `tone-*` tokens with light and dark values; every element carries its role so clips recolour it for the mode.
- Lime parts are now small: a display, a burner ring, a dispenser, a filter slot, a trackpad. `verify.py` fails any lime part over 20% of its drawing; the largest in the library is 9.7%.
- Still samples and all 100 clips re-rendered.

## 2026-11-19, light and dark modes, website line weights

- Every clip now has a light and a dark mode (`VS.mount(..., { theme })`, `player.html?theme=dark`, a Mode switch in the catalog). Dark mode: `card-dark` (#141416) cards with a faint edge on the dark ground, mist lines; the lime part's outline and the lines drawn on it turn dark as it lights. 100 MP4s: `motion/out/light/` and `motion/out/dark/`.
- Line weights now follow the isometric phone on verstack.ai: proportional to the drawing's size, with each solid's outer contour about 1.6 times the lines inside it. The uniform 1.25 px hairline is retired.
- Appliance boxes have softly rounded vertical corners (no crease line). Buildings, plans, ladder and paint stay square.
- The phone drawing is now the website's own isometric phone (`illustrations/sources/phone-site.svg`), with the capture record button as its lime part.
- Lime parts are now the smallest shape under the anchor (the door panel, the oven window, the washer glass, the smoke detector sensor), not the whole face.
- `verify.py` checks both modes: 100 of 100 pass.

## 2026-11-19, motion library as code

- The design system is now code: tokens (`src/tokens.css`, `src/tokens.js`, generated from `brand/tokens.json`), components (`src/components.js`), moves (`src/engine.js`) and the clip library (`src/clips.js`), with a live catalog (`index.html`) and a player (`player.html`).
- Clips are imagery only. Headlines, supporting lines, callouts, the lockup and app parts were taken out of every clip; the imagery is centred in its card. Words go on in the edit or the post.
- Motion library grown from 9 clips to 50 in seven families: Draw, Explode, Zoom, Trace, Swap, Tiles and App. The drawing moves from the first clips (draw, highlight, explode, trace, tiles) are all kept.
- New moves: Assemble, Zoom (drawing camera with fixed 1.25 px hairlines), camera-follow Trace, Swap, lime walking across tiles, desktop screen zoom that never shows past the capture's edge, a screen push with a still status bar.
- Every object drawing has a lime part chosen by anchor (dishwasher door, fridge freezer drawer, water heater rating plate and so on).
- `scripts/verify.py` checks every clip: no text, imagery centred, one lime element at a time. All 50 pass.
- `motion/render.py` renders from the player, at any size (`--size 1080x1080`) and in parallel (`--jobs`). Old per-clip pages and `motion/gen.py` removed.
- Reports screen ring now lands on the first report row (the old "1 blocker" box was empty).
- Added the `frame` token group (seam, card radius, fill, ring, sweep); removed the retired node-size token.

## 2026-11-19, app UI

- Added app UI to marketing graphics. `product-ui/capture.py` captures real screens and parts from the web app in mock mode and the mobile design canvas, with `product-ui/anchors.json` for rings and callouts.
- Added Phone Shot, Board Shot, App Part, Ring and Screen Push.
- Added four app clips: app-decide, app-field-home, app-board, app-report.
- Added two still layouts: Product Phone (1080 x 1350) and Product Desktop (1920 x 1080).
- Draw-highlight and explode now carry a real App Part under the headline; the lockup moved onto the Light Card. No empty Type Column.
- Added RULES.md, COMPONENT_INDEX.md, DESIGN_SYSTEM.md and AGENT_CONTEXT.md in the same shape as the app's design systems.

## 2026-11-18

- Sparse and bold: removed index numbers, section keys, square nodes, the drafting grid and IBM Plex Mono. Nothing under 28 px. Headlines fitted to their column. Two callouts at most.
- Gradient sweep limited to one per video at 14%.
- Light Cards on the dark ground for every frame.
- Library grown to 21 drawings; five drawing clips added.

## 2026-11-17

- Rebuilt around isometric line drawings; scan-tile graphics retired.

## 2026-11-16

- First version: brand files, release templates, release email.
