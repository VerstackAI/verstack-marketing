# Verstack marketing rules

These rules apply to every release email image, LinkedIn post, release video and explainer graphic. The app's own rules live in `VerstackAI/verstack-mvp/apps/design-system/RULES.md` (desktop) and `apps/design-system/mobile/RULES.md` (mobile); this system follows them wherever it shows the app.

## Everything

1. Cards on the dark ground (`ground-900`), with 16 px of ground showing around and between them. Every clip comes in two modes: light (mist cards, ink lines) and dark (`card-dark` cards with a faint edge, mist lines). Stills use light cards.
2. One lime element on screen at a time: the lime part of a drawing, the trace dot, the running dot on a link, or a ring around one real app element. Nothing else is lime. A lime part is a small piece (a display, a burner, a dispenser) and covers at most 20% of its drawing.
3. No index numbers or section keys ("1.0", "1.1", "01"), no numbered badges, no square nodes, no grids or plus marks, no file-name title bars, no corner meta lines, no monospace type.
4. The scan gradient is rare: one faint sweep (14% opacity) across a card. Never held on screen, never on every card, never as the cut between beats.
5. App UI is the real app. Every phone screen, board and card comes from `product-ui/`, captured from the running apps with `product-ui/capture.py`. Never redraw, restyle or retouch app UI, and never invent screens. The one exception is a schematic screen in a motion clip (bars, rows, a chart, a calendar grid; shapes only, no words), used when the device is the subject rather than the app; it never imitates a real app screen.
6. Name app UI with its canonical name from the app's `COMPONENT_INDEX.md` (Card, Workflow Status Badge, Pill Switch, Nav Dock, List Row and so on).
7. Status is honest: Live, Rolling out or In pilot, in words. A screen from the design canvas is a design until the feature ships; check before posting it.
8. Sample data only (Maple Court, King West Residences, Unit 4B). Never a customer's.
9. Planned hardware stays private until announced.
10. Drawings follow the isometric phone on verstack.ai: line weight proportional to the drawing's size (0.3% of its longer side, the same in clips, stills and drawing files), outer contour heavier than the lines inside it, and flat tones on the faces (top lightest, faces turned left light grey, faces turned right darker, curved sides between, a dark accent for glass and displays). Each mode has its own tone values (`tone-*` tokens). Never a uniform hairline, never an untoned outline drawing. Appliances have softly rounded corners; buildings and plans stay square.
11. The phone is the website's phone (`illustrations/sources/phone-site.svg`). Never draw another. The only other phone is the small hand-held phone in people scenes and held up to an object (`phone_prop` in `illustrations/scenes_motion.py`).
12. Things are solid and layered like real objects: nearer parts hide farther ones. Every part with thickness is drawn as a solid (a ladder rail is a bar, not a flat strip), drawn far to near, and anything that sits on a floor (the walk trail and its dot) goes in the drawing's floor layer so walls and furniture in front of it hide it. Nothing shows through a solid. `illustrations/build.py` checks the order: every box, slab and cylinder is recorded in 3D, and a part drawn after one it lies behind fails the build (ORDER FAULT). Hidden parts stay hidden (a closed lid hides the seat hinges).

## Motion clips

13. Clips are imagery only. No headlines, labels, callouts, captions, numbers or keys in a clip. The words go on in the video edit or in the post.
14. Every drawing, phone, screen and part is centred both ways in its card. Nothing is pushed aside to make room for anything.
15. Cards are on screen from the first frame, so clips cut together cleanly. The imagery moves; the frame does not.
16. In dark mode the lime part's outline, and every line drawn on the part, turn dark as it lights, so its details stay visible.
17. Every clip is code in `design-system/src/clips.js` or `src/clips2.js`, built from the components in `src/components.js` and the effects in `src/fx.js`, and must pass `python3 design-system/scripts/verify.py`. No hand-made clip pages.
17a. People are one figure: the library's person (flat tones, sloped shoulders, short sleeves, dark trousers, hair, no face), scanning, talking or standing. Head and body always face the same way, worked out in 3D: a person facing the camera faces it squarely (symmetric head, both ears, feet turned out a little); a person scanning faces into the scene (hair, one ear and a sliver of cheek from behind). The neck goes into the collar; sleeves are T-shirt sleeves cut straight across the arm; each arm and its hand are one connected shape, and no outline crosses the shoulder where an arm grows out of it. Never a real person or a likeness, never more detail on one person than another. Every drawn part is one shape with one outline (merge overlapping pieces with `blob` or `prism` in `iso.py`); never stack simple shapes that each keep their own border.
17b. Voice and links are ink only: voice waves, pulses and link lines. Scans are lime and follow the object's geometry: a scan line runs through the object's real 3D solids by height (a chevron across a box's two front faces, an arc round a cylinder, hidden where nearer parts cover it) with a fading trail, and a gradient beam fans from the phone to the line. Never a flat bar across the screen. No dashed lines, dots or mesh. The scan fades before the object's lime part lights, so the frame keeps one lime element. Otherwise the one lime element stays the object's part, or the running dot while it moves.
17c. Clip names and families use the sales deck's words (Walk and talk, Talk to the agent, Agents act, Living record, Connected, Portfolio), so a clip can be found by the slide it supports. The words stay out of the clip itself.

## Still layouts (posts and email)

18. Drawings and app screens sit on the light cards. Headlines sit on the dark.
19. Nothing under 28 px at full size. If a line only works small, cut it.
20. Headlines fill their space: sized to the column, two to four balanced lines. Under the headline goes a real app part or one supporting line, never an empty band.
21. Two callouts at most. A callout is bold pop-up text: name 40 px weight 600, one 28 px line under it, a plain leader line, no node.

## Do not use

- Drop shadows, glows, photos or stock imagery.
- A second accent colour, or lime as text on light.
- Text of any kind inside a motion clip.
- Imagery placed off centre in its card.
- A uniform hairline, or a phone drawn any other way than the website's.
- Two lime elements on screen at once, or a lime part bigger than a fifth of its drawing (a whole oven door, a whole face).
- App UI drawn by hand, recoloured, or cropped so a component reads as something else.
- "AI-powered", deposit, chargeback or deposit recovery.

## Review checklist

- `python3 design-system/scripts/verify.py` passes in both modes (clips), including the 20% lime check.
- One lime element at a time.
- Imagery centred in every card.
- No text in a clip; every word 28 px or larger in a still.
- App UI from `product-ui/`, named canonically, and live or clearly marked.
- At most one gradient sweep.
- Changelog updated.
