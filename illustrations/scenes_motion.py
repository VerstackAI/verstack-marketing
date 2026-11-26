"""Motion scenes: a person, a hand-held phone, rooms and props, built from the library.

Data flow: build.py calls scenes(lib) with the object drawing functions; each scene draws into
one iso.Drawing (so nearer things hide farther ones), wraps its parts in groups for staged
draw-on, and records anchors the motion code uses:
  scr-tl/tr/bl/br   the hand-held phone's screen corners (content is mapped onto it)
  cam               the phone's back camera, where a scan beam starts
  <obj>-part        the part of an object that turns lime
  <obj>-q-tl/tr/bl  a face of an object (older clips; scans now use the obj-<name> group)
Rooms are cutaway: a floor and the two back walls, objects against the walls, the person last.
"""
import math

from shapely.geometry import Polygon
from shapely.ops import unary_union

from iso import hull, rounded_rect

SKIN, HAIR, CLOTH, TROUSERS = "top", "accent", "bg", "accent"


def _ell(cx, cy, rx, ry, n=40):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


# --- the hand-held phone --------------------------------------------------------------------
def phone_prop(d, cx, cy, cz, facing="+y", w=0.9, h=1.85, t=0.13):
    """An upright phone centred at (cx, cy, cz): a rounded body with its screen's corners
    concentric with the body's. facing +y: the screen toward the viewer (marked data-screen, its
    corners anchors scr-*); -y: its back toward the viewer, camera lenses showing."""
    x0, z0 = cx - w / 2, cz - h / 2
    R = 0.18 * w
    body = [(x, cy - t / 2, z) for x, z in rounded_rect(x0, z0, x0 + w, z0 + h, R, n=8)]
    y1 = cy + t / 2
    if facing == "+y":
        d.prism(body, (0, t, 0), cap="accent")
        m = 0.075 * w
        u0, u1, v0, v1 = x0 + m, x0 + w - m, z0 + 1.4 * m, z0 + h - 1.4 * m
        d.panel_on("y", y1, u0, v0, u1, v1, R - m, fill="top", stroke="muted", extra=' data-screen="1"', n=8)
        d.layer("screen")
        d.screen("scr", (u0, y1, v1), (u1, y1, v1), (u0, y1, v0))
        d.anchor("cam", (cx - 0.25 * w, cy - t / 2, z0 + h * 0.86))
    else:
        d.prism(body, (0, t, 0), cap="side")
        d.panel_on("y", y1, x0 + 0.1 * w, z0 + h - 0.6 * w, x0 + 0.52 * w, z0 + h - 0.1 * w, 0.12 * w, fill="left")
        for dz in (0.2, 0.42):
            d.circle_on("y", (x0 + 0.24 * w, y1, z0 + h - dz * w), 0.08 * w, fill="accent")
        d.anchor("cam", (x0 + 0.24 * w, y1, z0 + h - 0.3 * w))


# --- a person in the library's style ----------------------------------------------------------
# Each part is one shape with one outline (a whole sleeve, the trousers, head with neck and ears),
# drawn far to near: shoes under the trouser hems, the far arm behind the body, the near arm over
# it, the hands last. Heights: shoes to 0.8, hips 8.4, shirt hem 8.9, shoulders 14.1, head 17.3.
def _ring(d, x, y, rx, ry, z, n=32):
    return [d._proj((x + rx * math.cos(2 * math.pi * i / n), y + ry * math.sin(2 * math.pi * i / n), z)) for i in range(n)]


def _outlined(d, shape, fill, keep_out=None):
    """Fill a shape, then outline it, leaving out the part of the outline inside keep_out (where
    an arm grows out of the shoulder, so no seam crosses it)."""
    polys = [shape] if shape.geom_type == "Polygon" else list(shape.geoms)
    for g in polys:
        d.poly2(list(g.exterior.coords)[:-1], fill, None)
    line = shape.boundary if keep_out is None else shape.boundary.difference(keep_out)
    parts = [line] if line.geom_type == "LineString" else list(getattr(line, "geoms", []))
    for ln in parts:
        if ln.length > 0.5:
            d.poly2(list(ln.coords), None, "stroke", d.sw * d.sil, close=False)


def _arm(d, shoulder, elbow, wrist, tip, torso=None):
    """A bare arm and its hand as one skin shape (upper arm, forearm, hand from wrist to
    fingertips), then a short sleeve over the top of the upper arm. The joint sits inside the
    torso's shoulder, so the shoulder's own round shape shows. For an arm in front of the body
    (torso given) no outline crosses the shoulder where the arm grows out of it."""
    skin = unary_union([Polygon(d.capsule2(shoulder, elbow, 0.4, 0.36)), Polygon(d.capsule2(elbow, wrist, 0.36, 0.3)), Polygon(d.capsule2(wrist, tip, 0.3, 0.25))]).buffer(0)
    cuff = tuple(shoulder[i] + 0.45 * (elbow[i] - shoulder[i]) for i in range(3))
    sleeve = Polygon(d.capsule2(shoulder, cuff, 0.49, 0.45)).buffer(0)
    keep_out = None
    if torso is not None:
        X, Y = d._proj(shoulder)
        R = 0.75 * d.s * math.sqrt(1.5)
        zone = Polygon([(X - R, Y - 2 * R), (X + R, Y - 2 * R), (X + R, Y + 0.2 * R), (X - R, Y + 0.2 * R)])
        keep_out = torso.intersection(zone).buffer(0.5)
    _outlined(d, skin, SKIN, keep_out)
    _outlined(d, sleeve, CLOTH, keep_out)


def _shoe(d, fx, fy, fwd):
    """A shoe at (fx, fy), toe along fwd (+1: +y, -1: -y): the sole's outline on the floor with
    the ankle and a lower toe cap above it, as one convex shape (the toe slopes down)."""
    heel, toe = (fx, fy - 0.3 * fwd), (fx, fy + 1.3 * fwd)
    pts = []
    for (cx, cy), rx, ry, z in ((heel, 0.47, 0.5, 0), (toe, 0.46, 0.42, 0), (heel, 0.46, 0.46, 0.82), (toe, 0.36, 0.3, 0.42)):
        pts += [d._proj((cx + rx * math.cos(a), cy + ry * math.sin(a), z)) for a in [i * math.pi / 16 for i in range(32)]]
    d.blob([hull(pts)], "side")


def _trousers(d, x, y, feet):
    hips = hull(_ring(d, x, y, 1.58, 0.9, 8.3) + _ring(d, x, y, 1.58, 0.9, 9.3))
    legs = [d.capsule2((x + sx * 0.8, y, 8.4), (fx, fy, 0.95), 0.76, 0.55) for sx, (fx, fy) in zip((-1, 1), feet)]
    d.blob([hips] + legs, TROUSERS)


def _torso(d, x, y):
    # sloped shoulders: a narrower ring at the top of the shoulders over the chest and the hem
    shape = Polygon(hull(_ring(d, x, y, 1.15, 0.7, 14.15) + _ring(d, x, y, 1.6, 0.86, 13.85) + _ring(d, x, y, 1.82, 0.96, 13.2)
                         + _ring(d, x, y, 1.62, 0.9, 8.9))).buffer(0)
    d.poly2(list(shape.exterior.coords)[:-1], CLOTH, "stroke", d.sw * d.sil)
    return shape


def _head(d, x, y, f):
    """Head, neck and the ear toward the viewer as one skin shape, then the hair, both worked
    out on a 3D head turned to face f (a unit vector in plan), so the head turns with the body
    at the isometric angle: from the front the face shows three-quarters, from behind the hair
    with a sliver of cheek and one ear. Hair is the part of the head above a hairline that runs
    from the forehead over the ears to the nape, a touch larger than the head for volume."""
    fx, fy = f
    sx, sy = fy, -fx                      # the head's side direction
    cx, cy, cz = x + 0.12 * fx, y + 0.12 * fy, 16.05
    r, rz = 0.98, 1.12
    view = (1 / math.sqrt(3),) * 3        # toward the viewer of the isometric projection
    U, V = 48, 24

    def surf(th, ph, k=1.0):
        n = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))
        return (cx + k * r * n[0], cy + k * r * n[1], cz + k * rz * n[2]), n

    head_pts = [d._proj(surf(2 * math.pi * i / U, math.pi * j / V)[0]) for i in range(U) for j in range(V + 1)]
    head = hull(head_pts)
    skin = [head, d.capsule2((x, y, 13.9), (cx - 0.25 * fx, cy - 0.25 * fy, 15.3), 0.38)]
    for side in (1, -1):
        if side * (sx * view[0] + sy * view[1]) > 0:  # only the ear on the viewer's side shows
            skin.append(d.disc2((cx + side * 0.98 * sx - 0.08 * fx, cy + side * 0.98 * sy - 0.08 * fy, 15.95), 0.24))
    d.blob(skin, SKIN)

    def hairline(a):  # height (as the normal's z) above which it is hair, by how far it faces front
        return max(-0.5, min(0.45, -0.05 + 0.8 * a))

    def edge(th):
        """How far down a meridian (polar angle) the visible hair reaches: to the hairline or to
        where the head turns away from the viewer, whichever comes first."""
        c = math.cos(th) * fx + math.sin(th) * fy
        lo, hi = 0.0, math.pi
        for _ in range(30):  # the hairline: cos(phi) = hairline(sin(phi) * c), by bisection
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if math.cos(mid) > hairline(math.sin(mid) * c) else (lo, mid)
        k = math.cos(th) + math.sin(th)
        return min(lo, math.atan2(1.0, -rz * k / r))

    # WHY strips along meridians with exact ends: the hair's edge then follows the hairline and
    # the head's outline smoothly, with no steps.
    M, P = 144, 10
    strips = []
    for i in range(M):
        t0, t1 = 2 * math.pi * i / M, 2 * math.pi * (i + 1) / M
        e0, e1 = edge(t0), edge(t1)
        side0 = [d._proj(surf(t0, e0 * j / P, 1.05)[0]) for j in range(P + 1)]
        side1 = [d._proj(surf(t1, e1 * j / P, 1.05)[0]) for j in range(P, -1, -1)]
        strips.append(side0 + side1)
    # WHY: neighbouring strips meet edge to edge; closing (grow, then shrink) seals hairline
    # cracks between them so the hair is one clean outline
    hair = unary_union([Polygon(q).buffer(0) for q in strips]).buffer(1.2).buffer(-1.2)
    if hair.geom_type != "Polygon":
        hair = max(hair.geoms, key=lambda g: g.area)
    d.poly2(list(hair.exterior.coords)[:-1], HAIR, "stroke", d.sw * d.sil)


def person(d, x, y, pose="scan"):
    """A person, feet at (x, y). scan: faces into the scene (up-right) holding a phone up, its
    screen toward the viewer. talk: faces the viewer, phone held in front of the mouth. stand:
    faces the viewer, arms down. Order, far to near: far arm, shoes, trousers, head and neck (the
    shirt covers the neck's foot), shirt, near arm."""
    if pose == "scan":
        ph = (x + 1.75, y - 2.8, 13.0)
        hz = ph[2] - 0.95  # hands grip the phone's bottom corners, below the screen
        phone_prop(d, *ph)
        _arm(d, (x - 1.45, y - 0.05, 13.3), (x - 0.5, y - 1.6, 12.0), (ph[0] - 0.8, ph[1] + 0.2, hz - 0.1), (ph[0] - 0.42, ph[1] + 0.12, hz + 0.05))
        feet = [(x - 0.8, y + 0.1), (x + 0.8, y - 0.25)]
        for fx, fy in feet:
            _shoe(d, fx, fy, -1)
        _trousers(d, x, y, feet)
        _head(d, x, y, (0, -1))
        torso = _torso(d, x, y)
        _arm(d, (x + 1.45, y - 0.05, 13.3), (x + 2.05, y - 1.45, 12.15), (ph[0] + 0.8, ph[1] + 0.2, hz - 0.1), (ph[0] + 0.42, ph[1] + 0.12, hz + 0.05), torso)
    else:
        _arm(d, (x - 1.45, y + 0.05, 13.3), (x - 1.8, y + 0.15, 10.9), (x - 1.9, y + 0.3, 8.6), (x - 1.93, y + 0.36, 7.85))
        feet = [(x - 0.8, y - 0.1), (x + 0.8, y + 0.2)]
        for fx, fy in feet:
            _shoe(d, fx, fy, 1)
        _trousers(d, x, y, feet)
        _head(d, x, y, (0, 1))
        torso = _torso(d, x, y)
        if pose == "talk":
            # the hand holds the phone from behind (palm toward the face); its wrist shows below
            _arm(d, (x + 1.45, y + 0.05, 13.3), (x + 1.3, y + 0.95, 12.3), (x + 0.82, y + 1.12, 14.25), (x + 0.62, y + 1.2, 14.95), torso)
            phone_prop(d, x + 0.55, y + 1.3, 15.55, facing="-y", w=0.8, h=1.65)
            d.anchor("mouth", (x + 0.1, y + 0.95, 15.6))
        else:
            _arm(d, (x + 1.45, y + 0.05, 13.3), (x + 1.8, y + 0.15, 10.9), (x + 1.9, y + 0.3, 8.6), (x + 1.93, y + 0.36, 7.85), torso)
    d.anchor("head", (x, y, 17.3))


# --- rooms ---------------------------------------------------------------------------------------
def room(d, W, D, H, tiles=3.0):
    """Floor slab with a tile grid, and the two back walls (cutaway at height H)."""
    d.group("room")
    d.box(-0.4, -0.4, -0.5, W + 0.4, D + 0.4, 0.5)
    k = tiles
    while k < W:
        d.line3((k, 0, 0), (k, D, 0), stroke="muted", sw=1)
        k += tiles
    k = tiles
    while k < D:
        d.line3((0, k, 0), (W, k, 0), stroke="muted", sw=1)
        k += tiles
    d.box(-0.4, -0.4, 0, W + 0.4, 0.4, H)
    d.box(-0.4, 0.0, 0, 0.4, D, H)
    d.end()


def window(d, x0, x1, z0, z1):
    """A window on the back wall (its face at y = 0)."""
    d.rect_on("y", 0, x0, z0, x1, z1, fill="side")
    d.rect_on("y", 0, x0 + 0.25, z0 + 0.25, x1 - 0.25, z1 - 0.25, fill="top", stroke="muted")
    xm = (x0 + x1) / 2
    d.line3((xm, 0, z0 + 0.25), (xm, 0, z1 - 0.25), stroke="muted")
    d.box(x0 - 0.3, 0, z0 - 0.3, x1 - x0 + 0.6, 0.5, 0.3)


def cabinet(d, x, w, depth=6.0, h=8.6, top=True):
    """Base cabinet with a door split and a countertop."""
    d.box(x, 0.2, 0, w, depth, h)
    d.rect_on("y", depth + 0.2, x + 0.25, 0.6, x + w - 0.25, h - 0.9, stroke="muted")
    if w > 3.2:
        d.line3((x + w / 2, depth + 0.2, 0.6), (x + w / 2, depth + 0.2, h - 0.9), stroke="muted")
    d.rect_on("y", depth + 0.2, x + 0.25, h - 0.75, x + w - 0.25, h - 0.15, stroke="muted")
    if top:
        d.box(x - 0.05, 0.1, h, w + 0.1, depth + 0.45, 0.35)


def upper(d, x, w, z=11.6, h=4.2, depth=3.4):
    d.box(x, 0.2, z, w, depth, h)
    d.rect_on("y", depth + 0.2, x + 0.25, z + 0.25, x + w - 0.25, z + h - 0.25, stroke="muted")
    if w > 3.2:
        d.line3((x + w / 2, depth + 0.2, z + 0.25), (x + w / 2, depth + 0.2, z + h - 0.25), stroke="muted")


def target(d, name, part_anchor, x0, x1, yf, z0, z1):
    """Name an object in a scene: its lime part and a face on it (scans use its obj-<name> group)."""
    d.scan_targets.add(f"obj-{name}")
    if part_anchor in d.anchors:
        d.anchors[f"{name}-part"] = d.anchors[part_anchor]
    d.anchor(f"{name}-q-tl", (x0, yf, z1))
    d.anchor(f"{name}-q-tr", (x1, yf, z1))
    d.anchor(f"{name}-q-bl", (x0, yf, z0))


# --- props for the agent and connection clips --------------------------------------------------
def record_stack(d):
    """The living record: one record per unit, built up layer by layer."""
    for k in range(4):
        z = k * 0.8
        d.group(f"layer-{k}")
        d.slab(rounded_rect(0, 0, 8, 6, 0.7), z, z + 0.5)
        d.end()
    zt = 3 * 0.8 + 0.5
    d.panel_on("z", zt, 0.8, 0.8, 4.4, 5.2, 0.3, stroke="muted")
    d.line3((2.6, 0.8, zt), (2.6, 5.2, zt), stroke="muted", sw=1)
    d.line3((0.8, 3.0, zt), (2.6, 3.0, zt), stroke="muted", sw=1)
    for k, y in enumerate((1.2, 2.2, 3.2, 4.2)):
        d.panel_on("z", zt, 5.0, y, 7.2 - (k % 2) * 0.8, y + 0.5, 0.2, fill="side")
    d.circle_on("z", (6.6, 4.9, zt), 0.32, fill="accent")
    d.anchor("top", (4, 3, zt))
    d.anchor("dot", (6.6, 4.9, zt))


def report(d):
    """A report: two sheets, header, photo, findings lines and a check badge."""
    d.slab([(0.7, -0.5), (7.7, -0.5), (7.7, 8.9), (0.7, 8.9)], 0, 0.12)
    d.slab([(0, 0), (7, 0), (7, 9.4), (0, 9.4)], 0.12, 0.26)
    z = 0.26
    d.panel_on("z", z, 0.6, 0.6, 4.2, 1.3, 0.15, fill="accent")
    d.panel_on("z", z, 0.6, 1.9, 3.4, 4.7, 0.2, fill="side", stroke="muted")
    d.poly3([(0.8, 4.4, z), (1.7, 3.1, z), (2.3, 3.8, z), (2.8, 3.2, z), (3.2, 4.4, z)], close=False, stroke="muted", sw=1)
    for k, w in enumerate((2.6, 2.0, 2.4, 1.6)):
        d.panel_on("z", z, 3.9, 2.0 + k * 0.7, 3.9 + w, 2.35 + k * 0.7, 0.12, fill="side", stroke=None)
    for k, w in enumerate((5.6, 4.8, 5.2, 3.6)):
        d.panel_on("z", z, 0.6, 5.3 + k * 0.7, 0.6 + w, 5.65 + k * 0.7, 0.12, fill="side", stroke=None)
    d.circle_on("z", (5.6, 8.1, z), 0.75, fill="top")
    d.poly3([(5.6 - 0.3, 8.1 + 0.15, z), (5.6 + 0.12, 8.1 + 0.25, z), (5.6 - 0.12, 8.1 - 0.62, z)], close=False, sw=1.6)
    d.anchor("check", (5.6, 8.1, z))
    d.anchor("photo", (2.0, 3.3, z))


def calendar(d):
    """A calendar tile: binder rings, header band, a month of day cells."""
    d.slab(rounded_rect(0, 0, 8.4, 7.4, 0.5), 0, 0.4)
    z = 0.4
    d.panel_on("z", z, 0.4, 0.4, 8.0, 1.5, 0.25, fill="side")
    for x in (2.2, 6.2):
        d.capsule((x, 0.95, z), (x, 0.95, z + 0.9), 0.16, fill="accent")
    for r in range(4):
        for c in range(7):
            x, y = 0.55 + c * 1.05, 1.95 + r * 1.3
            d.panel_on("z", z, x, y, x + 0.85, y + 1.05, 0.15, stroke="muted", sw=1)
            d.anchor(f"day-{r}-{c}", (x + 0.42, y + 0.52, z))
    d.anchor("day", (0.55 + 4 * 1.05 + 0.42, 1.95 + 2 * 1.3 + 0.52, z))


def chat(d):
    """A message bubble with three dots."""
    # one shape: the bubble and its tail, outlined together
    foot = unary_union([Polygon(rounded_rect(0, 0, 8, 5.2, 1.3, n=10)), Polygon([(1.5, 4.9), (3.2, 4.9), (0.9, 6.9)])])
    d.prism([(u, v, 0) for u, v in list(foot.exterior.coords)[:-1]], (0, 0, 0.45), cap="top")
    for x in (2.6, 4.0, 5.4):
        d.circle_on("z", (x, 2.6, 0.45), 0.42, fill="accent")
    d.anchor("dots", (4.0, 2.6, 0.45))


def envelope(d):
    """An envelope with its flap and a seal."""
    d.slab([(0, 0), (8, 0), (8, 5.4), (0, 5.4)], 0, 0.3)
    z = 0.3
    d.poly3([(0, 5.4, z), (3.2, 2.9, z)], close=False, stroke="muted", sw=1)
    d.poly3([(8, 5.4, z), (4.8, 2.9, z)], close=False, stroke="muted", sw=1)
    d.poly3([(0, 0, z), (4, 3.0, z), (8, 0, z)], fill="side")
    d.circle_on("z", (4, 3.0, z), 0.45, fill="accent")
    d.anchor("seal", (4, 3.0, z))


def sheet(d):
    """A spreadsheet tile: header row, grid."""
    d.slab(rounded_rect(0, 0, 8.4, 7.0, 0.4), 0, 0.35)
    z = 0.35
    d.panel_on("z", z, 0.4, 0.4, 8.0, 1.4, 0.15, fill="side")
    for k in range(1, 5):
        x = 0.4 + k * 1.52
        d.line3((x, 0.4, z), (x, 6.6, z), stroke="muted", sw=1)
    for k in range(1, 6):
        y = 1.4 + k * 1.04
        d.line3((0.4, y, z), (8.0, y, z), stroke="muted", sw=1)
    d.rect_on("z", z, 0.4, 0.4, 8.0, 6.6, stroke="muted")
    d.panel_on("z", z, 3.5, 3.6, 4.9, 4.4, 0.1, fill="accent")
    d.anchor("cell", (4.2, 4.0, z))


def quote(d):
    """A quote card: trade line, items, and the price block."""
    d.slab(rounded_rect(0, 0, 6.2, 8.2, 0.5), 0, 0.3)
    z = 0.3
    d.circle_on("z", (1.1, 1.1, z), 0.55, fill="side")
    d.panel_on("z", z, 2.0, 0.8, 5.4, 1.4, 0.15, fill="side", stroke=None)
    for k, w in enumerate((4.6, 3.8, 4.2)):
        d.panel_on("z", z, 0.6, 2.5 + k * 0.9, 0.6 + w, 2.9 + k * 0.9, 0.12, fill="side", stroke=None)
    d.line3((0.6, 5.6, z), (5.6, 5.6, z), stroke="muted", sw=1)
    d.panel_on("z", z, 3.0, 6.2, 5.6, 7.4, 0.2, fill="accent")
    d.anchor("price", (4.3, 6.8, z))


def invoice(d):
    """A bill: lines, a total box and the checked stamp."""
    d.slab([(0, 0), (7, 0), (7, 9.4), (0, 9.4)], 0, 0.14)
    z = 0.14
    d.panel_on("z", z, 0.6, 0.6, 3.2, 1.3, 0.15, fill="accent")
    for k in range(5):
        y = 2.0 + k * 0.85
        d.panel_on("z", z, 0.6, y, 4.4, y + 0.35, 0.12, fill="side", stroke=None)
        d.panel_on("z", z, 5.2, y, 6.4, y + 0.35, 0.12, fill="side", stroke=None)
    d.line3((0.6, 6.5, z), (6.4, 6.5, z), stroke="muted")
    d.panel_on("z", z, 4.2, 6.9, 6.4, 7.7, 0.15, stroke="muted")
    d.circle_on("z", (2.0, 7.9, z), 1.0, stroke="stroke")
    d.circle_on("z", (2.0, 7.9, z), 0.78, fill="top", stroke="muted", sw=1)
    d.poly3([(2.0 - 0.32, 7.9 + 0.15, z), (2.0 + 0.13, 7.9 + 0.27, z), (2.0 - 0.13, 7.9 - 0.68, z)], close=False, sw=1.6)
    d.anchor("stamp", (2.0, 7.9, z))


def server(d):
    """Your own model: a small stack of compute units with status lights and vents."""
    for k in range(3):
        z = k * 2.0
        d.box(0, 0, z, 7.0, 6.0, 1.7)
        for v in range(10):
            x = 2.6 + v * 0.38
            d.line3((x, 6.0, z + 0.4), (x, 6.0, z + 1.3), stroke="muted", sw=1)
        d.circle_on("y", (0.8, 6.0, z + 0.85), 0.2, fill="accent")
        d.circle_on("y", (1.5, 6.0, z + 0.85), 0.2, fill="top")
        d.anchor(f"led-{k}", (0.8, 6.0, z + 0.85))
    zt = 2 * 2.0 + 1.7
    d.panel_on("z", zt, 2.2, 1.7, 4.8, 4.3, 0.2, fill="accent")
    for k in range(5):
        u = 2.45 + k * 0.52
        d.line3((u, 1.3, zt), (u, 1.7, zt), stroke="muted", sw=1)
        d.line3((u, 4.3, zt), (u, 4.7, zt), stroke="muted", sw=1)
        d.line3((1.8, 1.95 + k * 0.52, zt), (2.2, 1.95 + k * 0.52, zt), stroke="muted", sw=1)
        d.line3((4.8, 1.95 + k * 0.52, zt), (5.2, 1.95 + k * 0.52, zt), stroke="muted", sw=1)
    d.anchor("led", (0.8, 6.0, 4.85))
    d.anchor("chip", (3.5, 3.0, zt))


def badge(d):
    """A check badge."""
    d.cylinder_z(0, 0, 2.4, 0, 0.55)
    d.circle_on("z", (0, 0, 0.55), 1.95, stroke="muted", sw=1)
    d.poly3([(-0.78, 0.38, 0.55), (0.33, 0.67, 0.55), (-0.31, -1.69, 0.55)], close=False, sw=2.2)
    d.anchor("check", (0, 0, 0.55))


# --- scenes --------------------------------------------------------------------------------------
def scenes(lib):
    """All motion scenes, given the library's object drawing functions (name -> fn)."""
    out = {}

    def place(d, name, x, y, z=0.0, part=None, fn=None):
        """Draw library object `name` at (x, y, z); return its measured box (x0, y0, x1, y1, z1)."""
        before = len(d.els)
        d.group(f"obj-{name}")
        with d.at(x, y, z):
            (fn or lib[name])(d)
        d.end()
        return before

    def kitchen(d, pose):
        room(d, 30, 22, 16)
        d.group("objects")
        window(d, 7.6, 11.2, 10.4, 15.0)
        place(d, "fridge", 0.6, 0.2)
        target(d, "fridge", "dispenser", 0.6, 6.6, 6.8, 0.6, 13.6)
        cabinet(d, 7.0, 4.4)
        place(d, "range", 11.6, 0.2)
        target(d, "range", "hob", 11.6, 17.6, 5.8, 0.5, 8.4)
        d.box(12.1, 0.2, 12.4, 5.0, 3.6, 1.0)
        d.box(13.6, 0.2, 13.4, 2.0, 1.6, 2.6)
        cabinet(d, 17.8, 4.0)
        place(d, "dishwasher", 22.0, 0.0)
        target(d, "dishwasher", "display", 22.0, 28.0, 6.2, 0.6, 8.3)
        cabinet(d, 28.2, 1.8)
        upper(d, 17.8, 4.0)
        upper(d, 22.0, 6.0)
        d.end()
        d.layer("cone")
        d.group("person")
        person(d, 12.0, 20.0, pose)
        d.end()

    def bathroom(d, pose):
        room(d, 26, 20, 16)
        d.group("objects")
        d.panel_on("y", 0, 1.6, 9.0, 6.0, 14.6, 0.4, fill="side")
        d.panel_on("y", 0, 1.9, 9.3, 5.7, 14.3, 0.3, fill="top", stroke="muted")
        place(d, "vanity", 0.8, 0.0)
        target(d, "vanity", "basin", 0.8, 7.2, 4.4, 0.3, 7.6)
        place(d, "toilet", 9.4, 0.2)
        target(d, "toilet", "seat", 9.6, 13.8, 6.9, 0.2, 7.5)
        d.box(16.0, 0.2, 0, 9.6, 6.4, 5.0)
        d.panel_on("z", 5.0, 16.5, 0.7, 25.1, 6.1, 0.9, fill="side", stroke="muted")
        d.capsule((17.4, 0.4, 7.6), (17.4, 1.8, 7.6), 0.18, fill="side")
        d.end()
        d.layer("cone")
        d.group("person")
        person(d, 6.5, 17.5, pose)
        d.end()

    def utility(d, pose):
        room(d, 30, 20, 17)
        d.group("objects")
        place(d, "electrical-panel", 0.8, 0.0, 3.5)
        target(d, "electrical-panel", "main", 0.8, 6.0, 1.0, 3.5, 13.9)
        place(d, "water-heater", 10.0, 3.0)
        target(d, "water-heater", "plate", 7.5, 12.5, 5.5, 0.4, 10.6)
        place(d, "furnace", 14.0, 0.2)
        target(d, "furnace", "filter", 14.0, 19.6, 6.2, 0.4, 13.8)
        place(d, "washer-dryer", 22.0, 0.2)
        target(d, "washer-dryer", "washer", 22.0, 28.0, 6.5, 0.4, 12.6)
        d.end()
        d.layer("cone")
        d.group("person")
        person(d, 10.5, 18.0, pose)
        d.end()

    def living(d, pose):
        room(d, 28, 22, 16)
        d.group("objects")
        window(d, 2.0, 9.0, 6.0, 14.0)
        place(d, "thermostat", 13.0, -0.1, 9.0)
        target(d, "thermostat", "dial", 13.0, 18.2, 0.85, 9.0, 14.2)
        d.box(20.0, 0.2, 0, 7.4, 2.4, 3.2)
        d.rect_on("y", 2.6, 20.3, 0.5, 27.1, 2.9, stroke="muted")
        d.line3((23.7, 2.6, 0.5), (23.7, 2.6, 2.9), stroke="muted")
        d.box(20.4, 0.0, 5.6, 6.6, 0.35, 4.0, fill="accent")
        d.panel_on("z", 0.02, 6.0, 7.0, 18.0, 15.0, 0.4, stroke="muted")
        d.box(0.2, 6.0, 0, 4.4, 10.0, 2.4)
        d.box(0.2, 6.0, 2.4, 1.5, 10.0, 3.2)
        d.box(0.2, 5.0, 0, 4.6, 1.2, 4.0)
        for k in range(2):
            d.box(1.8, 6.4 + k * 4.8, 2.4, 2.6, 4.6, 0.6)
        d.box(0.2, 16.0, 0, 4.6, 1.2, 4.0)  # near arm last: it hides the cushions
        d.box(6.4, 8.6, 0, 5.0, 4.0, 2.6)
        d.box(6.2, 8.4, 2.6, 5.4, 4.4, 0.3)
        d.end()
        d.layer("cone")
        d.group("person")
        person(d, 17.0, 19.5, pose)
        d.end()

    def roof(d, pose):
        d.group("room")
        d.box(-0.4, -0.4, -0.8, 34.8, 26.8, 0.8)
        d.box(-0.4, -0.4, 0, 34.8, 0.6, 1.6)
        d.box(-0.4, 0.2, 0, 0.6, 26.0, 1.6)
        d.end()
        d.group("objects")
        place(d, "rooftop-unit", 2.0, 2.0)
        target(d, "rooftop-unit", "hood", 2.0, 13.9, 9.0, 0.3, 5.6)
        place(d, "condenser", 18.0, 2.0)
        target(d, "condenser", "fan-ring", 18.0, 26.0, 10.0, 0.4, 6.8)
        d.box(28.0, 2.0, 0, 4.0, 4.0, 2.0)
        d.box(27.8, 1.8, 2.0, 4.4, 4.4, 0.3)
        for x in (30.0, 31.5):
            d.cylinder_z(x, 10.0, 0.35, 0, 3.0)
        d.end()
        d.layer("cone")
        d.group("person")
        person(d, 24.0, 22.5, pose)
        d.end()

    rooms = {"kitchen": kitchen, "bathroom": bathroom, "utility": utility, "living": living, "roof": roof}
    for rname, fn in rooms.items():
        out[f"room-{rname}"] = ((lambda f: lambda d: f(d, "scan"))(fn), 22)
    out["room-kitchen-talk"] = (lambda d: kitchen(d, "talk"), 22)
    out["room-living-talk"] = (lambda d: living(d, "talk"), 22)

    def solo(pose):
        def fn(d):
            d.group("room")
            d.slab(_ell(0, 0, 5.2, 5.2, 64), -0.6, 0)
            d.end()
            d.layer("cone")
            d.group("person")
            person(d, 0, 0, pose)
            d.end()
        return fn

    for pose in ("scan", "talk", "stand"):
        out[f"person-{pose}"] = (solo(pose), 40)

    # An object with a phone held up in front of it: the phone scans the object.
    SCAN = {
        "dishwasher": ("display", (0, 6.0), 6.2, 8.4), "fridge": ("dispenser", (0, 6.0), 6.6, 13.8),
        "range": ("hob", (0, 6.0), 5.6, 8.6), "washer-dryer": ("washer", (0, 6.0), 6.3, 12.6),
        "vanity": ("basin", (0, 6.4), 4.4, 7.6), "toilet": ("seat", (0.2, 4.6), 6.9, 7.4),
        "water-heater": ("plate", (-2.5, 2.5), 2.5, 10.8), "furnace": ("filter", (0, 5.6), 6.0, 14.0),
        "condenser": ("fan-ring", (0, 8.0), 8.0, 6.8), "rooftop-unit": ("hood", (0, 11.9), 7.0, 5.7),
        "electrical-panel": ("main", (0, 5.2), 1.0, 10.3), "thermostat": ("dial", (0, 5.2), 0.95, 5.2),
        "smoke-detector": ("sensor", (-2.6, 2.6), 2.6, 1.9), "toolbox": ("handle", (0, 7.0), 4.4, 9.0),
    }
    for name, (part, (x0, x1), yf, zt) in SCAN.items():
        def fn(d, name=name, part=part, x0=x0, x1=x1, yf=yf, zt=zt):
            d.group("objects")
            d.group("obj-obj")
            lib[name](d)
            d.end()
            target(d, "obj", part, x0, x1, yf, 0.2, zt)
            if name == "smoke-detector":  # a ceiling detector is scanned from below: its top face
                for k, p in (("tl", (-1.9, -1.9, 1.55)), ("tr", (1.9, -1.9, 1.55)), ("bl", (-1.9, 1.9, 1.55))):
                    d.anchor(f"obj-q-{k}", p)
            d.end()
            d.layer("cone")
            d.group("person")
            w = max(1.9, 0.34 * max(x1 - x0, zt))
            phone_prop(d, x0 + 0.05 * (x1 - x0), yf + 1.1 * w + 1.2, max(zt * 0.5, 1.4 * w), w=w, h=2.05 * w, t=0.15 * w)
            d.end()
        out[f"scan-{name}"] = (fn, 30)

    props = {"record-stack": record_stack, "report": report, "calendar": calendar, "chat": chat,
             "envelope": envelope, "sheet": sheet, "quote": quote, "invoice": invoice,
             "server": server, "badge": badge}
    for name, fn in props.items():
        out[name] = (fn, 40)
    return out
