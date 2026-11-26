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
    concentric with the body's. facing: the way its screen faces in plan, "+y", "-y" or a unit
    vector. When the screen faces the viewer it is marked data-screen (corners anchors scr-*);
    otherwise its back shows, with the camera lenses."""
    nx, ny = {"+y": (0.0, 1.0), "-y": (0.0, -1.0)}.get(facing, facing)
    ux, uy = ny, -nx                      # across the phone
    P = lambda a, b, c: (cx + a * ux + c * nx, cy + a * uy + c * ny, cz + b)  # across, up, out
    R = 0.18 * w
    outline = rounded_rect(-w / 2, -h / 2, w / 2, h / 2, R, n=8)
    if nx + ny > 0:                       # screen side toward the viewer
        d.prism([P(a, b, -t / 2) for a, b in outline], (t * nx, t * ny, 0), cap="accent")
        m = 0.075 * w
        a0, a1, b0, b1 = -w / 2 + m, w / 2 - m, -h / 2 + 1.4 * m, h / 2 - 1.4 * m
        d.poly3([P(a, b, t / 2) for a, b in rounded_rect(a0, b0, a1, b1, R - m, n=8)], "top", "muted", extra=' data-screen="1"')
        d.layer("screen")
        d.screen("scr", P(a0, b1, t / 2), P(a1, b1, t / 2), P(a0, b0, t / 2))
        d.anchor("cam", P(-0.25 * w, 0.36 * h, -t / 2))
    else:                                 # its back toward the viewer
        d.prism([P(a, b, t / 2) for a, b in outline], (-t * nx, -t * ny, 0), cap="side")
        back = -t / 2
        d.poly3([P(a, b, back) for a, b in rounded_rect(-w / 2 + 0.1 * w, h / 2 - 0.6 * w, -w / 2 + 0.52 * w, h / 2 - 0.1 * w, 0.12 * w, n=6)], "left")
        for dz in (0.2, 0.42):
            ca, cb = -w / 2 + 0.24 * w, h / 2 - dz * w
            d.poly3([P(ca + 0.08 * w * math.cos(k * math.pi / 12), cb + 0.08 * w * math.sin(k * math.pi / 12), back) for k in range(24)], "accent")
        d.anchor("cam", P(-w / 2 + 0.24 * w, h / 2 - 0.3 * w, back))


# --- a person in the library's style ----------------------------------------------------------
# The person is built in their own frame: u to their right, v forward, z up, so the same body
# can face into the scene (scan) or straight at the camera (talk, stand). Each part is one shape
# with one outline, drawn far to near. Heights: shoes 0.8, hips 8.4, hem 8.9, shoulders 14.1,
# head 17.2.
class _Frame:
    def __init__(self, x, y, f):
        self.x, self.y, self.f = x, y, f
        self.s = (f[1], -f[0])            # the person's right

    def __call__(self, u, v, z):
        return (self.x + u * self.s[0] + v * self.f[0], self.y + u * self.s[1] + v * self.f[1], z)


def _ring(d, L, rx, ry, z, v0=0.0, n=32):
    return [d._proj(L(rx * math.cos(2 * math.pi * i / n), v0 + ry * math.sin(2 * math.pi * i / n), z)) for i in range(n)]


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
    """A bare arm and its hand as one skin shape (upper arm, forearm, hand to the fingertips),
    then a T-shirt sleeve: a little wider than the arm and cut straight across it. The joint sits
    inside the torso's shoulder. For an arm in front of the body (torso given) no outline crosses
    the shoulder where the arm grows out of it."""
    skin = unary_union([Polygon(d.capsule2(shoulder, elbow, 0.4, 0.36)), Polygon(d.capsule2(elbow, wrist, 0.36, 0.3)),
                        Polygon(d.capsule2(wrist, tip, 0.3, 0.25))]).buffer(0)
    s2, e2 = d._proj(shoulder), d._proj(elbow)
    dx, dy = e2[0] - s2[0], e2[1] - s2[1]
    ln = math.hypot(dx, dy) or 1.0
    dx, dy = dx / ln, dy / ln
    c2 = (s2[0] + 0.42 * (e2[0] - s2[0]), s2[1] + 0.42 * (e2[1] - s2[1]))
    big = 10 * d.s
    shoulder_side = Polygon([(c2[0] - dy * big, c2[1] + dx * big), (c2[0] + dy * big, c2[1] - dx * big),
                             (c2[0] + dy * big - dx * big, c2[1] - dx * big - dy * big), (c2[0] - dy * big - dx * big, c2[1] + dx * big - dy * big)])
    mid = tuple(shoulder[i] + 0.7 * (elbow[i] - shoulder[i]) for i in range(3))
    sleeve = Polygon(d.capsule2(shoulder, mid, 0.47, 0.44)).buffer(0).intersection(shoulder_side)
    keep_out = None
    if torso is not None:
        X, Y = d._proj(shoulder)
        R = 0.75 * d.s * math.sqrt(1.5)
        zone = Polygon([(X - R, Y - 2 * R), (X + R, Y - 2 * R), (X + R, Y + 0.2 * R), (X - R, Y + 0.2 * R)])
        keep_out = torso.intersection(zone).buffer(0.5)
    _outlined(d, skin, SKIN, keep_out)
    _outlined(d, sleeve, CLOTH, keep_out)


def _shoe(d, L, u, v, turn=0.0):
    """A shoe at (u, v) in the person's frame, toe forward and turned out by `turn` radians
    (positive: toward their right): the sole's outline with the ankle and a lower toe cap above
    it, as one convex shape (the toe slopes down)."""
    tu, tv = math.sin(turn), math.cos(turn)
    pts = []
    for k, rx, ry, z in ((-0.3, 0.47, 0.5, 0), (1.3, 0.46, 0.42, 0), (-0.3, 0.46, 0.46, 0.82), (1.3, 0.36, 0.3, 0.42)):
        cu, cv = u + k * tu, v + k * tv
        pts += [d._proj(L(cu + rx * math.cos(a) * tv + ry * math.sin(a) * tu, cv - rx * math.cos(a) * tu + ry * math.sin(a) * tv, z)) for a in [i * math.pi / 16 for i in range(32)]]
    d.blob([hull(pts)], "side")


def _trousers(d, L, feet):
    hips = hull(_ring(d, L, 1.58, 0.9, 8.3) + _ring(d, L, 1.58, 0.9, 9.3))
    legs = [d.capsule2(L(su * 0.8, 0, 8.4), L(u, v, 0.95), 0.76, 0.55) for su, (u, v) in zip((-1, 1), feet)]
    d.blob([hips] + legs, TROUSERS)


def _torso(d, L):
    # sloped shoulders: a narrower ring at the top of the shoulders over the chest and the hem
    shape = Polygon(hull(_ring(d, L, 1.15, 0.7, 14.15) + _ring(d, L, 1.6, 0.86, 13.85) + _ring(d, L, 1.82, 0.96, 13.2)
                         + _ring(d, L, 1.62, 0.9, 8.9))).buffer(0)
    d.poly2(list(shape.exterior.coords)[:-1], CLOTH, "stroke", d.sw * d.sil)
    return shape


def _head(d, L):
    """Head, neck and the ears that face the viewer as one skin shape, then the hair, worked out
    on a 3D head facing the way the person faces, so head and body always agree: facing the
    camera the face is square on with both ears, from behind the hair shows with one ear and a
    sliver of cheek. Hair is the part of the head above a hairline running from the forehead over
    the ears to the nape, a touch larger than the head for volume."""
    fx, fy = L.f
    sx, sy = L.s
    cx, cy, cz = L(0, 0.12, 16.05)
    r, rz = 0.98, 1.12
    view = (1 / math.sqrt(3),) * 3        # toward the viewer of the isometric projection

    def surf(th, ph, k=1.0):
        n = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))
        return (cx + k * r * n[0], cy + k * r * n[1], cz + k * rz * n[2]), n

    head = hull([d._proj(surf(2 * math.pi * i / 48, math.pi * j / 24)[0]) for i in range(48) for j in range(25)])
    skin = [head, d.capsule2(L(0, 0, 13.9), L(0, -0.13, 15.3), 0.38)]
    for side in (1, -1):
        if side * (sx * view[0] + sy * view[1]) > -0.05:  # ears turned away from the viewer stay hidden
            skin.append(d.disc2((cx + side * 0.97 * sx - 0.1 * fx, cy + side * 0.97 * sy - 0.1 * fy, 15.9), 0.2))
    d.blob(skin, SKIN)

    def hairline(a):  # height (as the normal's z) above which it is hair, by how far it faces front
        return max(-0.5, min(0.45, -0.05 + 0.8 * a))

    def edge(th):
        """How far down a meridian the visible hair reaches: to the hairline or to where the head
        turns away from the viewer, whichever comes first."""
        c = math.cos(th) * fx + math.sin(th) * fy
        lo, hi = 0.0, math.pi
        for _ in range(30):  # the hairline: cos(phi) = hairline(sin(phi) * c), by bisection
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if math.cos(mid) > hairline(math.sin(mid) * c) else (lo, mid)
        k = math.cos(th) + math.sin(th)
        return min(lo, math.atan2(1.0, -rz * k / r))

    # WHY strips along meridians with exact ends: the hair's edge follows the hairline and the
    # head's outline smoothly, with no steps; closing seals the cracks between strips.
    M, P = 144, 10
    strips = []
    for i in range(M):
        t0, t1 = 2 * math.pi * i / M, 2 * math.pi * (i + 1) / M
        e0, e1 = edge(t0), edge(t1)
        strips.append([d._proj(surf(t0, e0 * j / P, 1.05)[0]) for j in range(P + 1)] + [d._proj(surf(t1, e1 * j / P, 1.05)[0]) for j in range(P, -1, -1)])
    hair = unary_union([Polygon(q).buffer(0) for q in strips]).buffer(1.2).buffer(-1.2)
    if hair.geom_type != "Polygon":
        hair = max(hair.geoms, key=lambda g: g.area)
    d.poly2(list(hair.exterior.coords)[:-1], HAIR, "stroke", d.sw * d.sil)


TO_CAMERA = (1 / math.sqrt(2), 1 / math.sqrt(2))


def person(d, x, y, pose="scan"):
    """A person, feet at (x, y). scan: faces into the scene (up-right) holding a phone up, its
    screen toward the viewer. talk: faces the camera, phone held at the mouth. stand: faces the
    camera, arms down. Order, far to near: far arm, shoes, trousers, head and neck (the shirt
    covers the neck's foot), shirt, near arm, then anything held in front."""
    if pose == "scan":
        L = _Frame(x, y, (0.0, -1.0))
        ph = L(-1.75, 2.8, 13.0)
        hz = ph[2] - 0.95  # hands grip the phone's bottom corners, below the screen
        phone_prop(d, *ph)
        _arm(d, L(1.45, 0.05, 13.3), L(0.5, 1.6, 12.0), L(-0.95, 2.6, hz - 0.1), L(-1.33, 2.68, hz + 0.05))
        feet = [(0.8, -0.1), (-0.8, 0.25)]
        for u, v in feet:
            _shoe(d, L, u, v)
        _trousers(d, L, [(-0.8, 0.25), (0.8, -0.1)])
        _head(d, L)
        torso = _torso(d, L)
        _arm(d, L(-1.45, 0.05, 13.3), L(-2.05, 1.45, 12.15), L(-2.55, 2.6, hz - 0.1), L(-2.17, 2.68, hz + 0.05), torso)
    else:
        L = _Frame(x, y, TO_CAMERA)
        feet = [(-0.78, 0.0), (0.78, 0.15)]
        for u, v in feet:
            _shoe(d, L, u, v, 0.32 if u > 0 else -0.32)  # feet turned out a little, a natural stance
        _trousers(d, L, feet)
        _head(d, L)
        torso = _torso(d, L)
        _arm(d, L(-1.45, 0.05, 13.3), L(-1.8, 0.15, 10.9), L(-1.9, 0.3, 8.6), L(-1.93, 0.36, 7.85), torso)
        if pose == "talk":
            # the hand holds the phone from behind (palm toward the face); its wrist shows below
            _arm(d, L(1.45, 0.05, 13.3), L(1.55, 0.85, 12.1), L(0.78, 1.15, 14.25), L(0.55, 1.22, 14.9), torso)
            phone_prop(d, *L(0.45, 1.32, 15.3), facing=(-TO_CAMERA[0], -TO_CAMERA[1]), w=0.8, h=1.65)
            d.anchor("mouth", L(0, 0.95, 15.5))
        else:
            _arm(d, L(1.45, 0.05, 13.3), L(1.8, 0.15, 10.9), L(1.9, 0.3, 8.6), L(1.93, 0.36, 7.85), torso)
    d.anchor("head", L(0, 0, 17.3))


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
