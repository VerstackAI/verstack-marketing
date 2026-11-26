"""Small isometric line-drawing engine for Verstack illustrations.

Draws isometric solids as SVG, toned like the phone on verstack.ai: top faces lightest,
faces turned left a light grey, faces turned right a darker grey, curved sides between,
and a dark accent for glass and displays. Faces are opaque so nearer solids hide farther
lines (painter's order: add far things first). One optional lime highlight per drawing.
Flat tones only, no gradients. Tone values come from brand/tokens.json (tone-*).

Every element carries its role (data-f for the fill, data-s for the stroke) so the motion
code can recolour a drawing for light or dark mode.
"""
import contextlib
import json
import math
import pathlib
import re

from shapely.geometry import Polygon
from shapely.ops import unary_union

C30 = math.cos(math.radians(30))
S30 = math.sin(math.radians(30))

# WHY: a drawing file shown on its own (a still, a tile) scales its lines with it, at the
# clips' rule: the heaviest line is 0.3% of the drawing's largest side, the others in
# proportion. Clips read these widths only as relative weights, so they are unchanged.
LINE_SHARE = 0.003
STROKE_WIDTH = re.compile(r'stroke-width="([\d.]+)"')

THEMES = {
    # strokes and the lime part; tones are added from the tokens below
    "dark": {"stroke": "#f8fafc", "muted": "#8b8f8d", "hi_top": "#a5fc22", "hi_l": "#7ff553", "hi_r": "#8ff741", "hi_stroke": "#141416"},
    "light": {"stroke": "#30303a", "muted": "#9a9aa3", "hi_top": "#a5fc22", "hi_l": "#7ff553", "hi_r": "#8ff741", "hi_stroke": "#30303a"},
}
_TOK = {t["name"]: t["value"] for t in json.loads((pathlib.Path(__file__).resolve().parent.parent / "brand" / "tokens.json").read_text())["color"]["tokens"]}
for _theme in THEMES:
    for _role in ("top", "left", "right", "side", "accent"):
        THEMES[_theme][_role] = _TOK[f"tone-{_role}"][_theme]
    THEMES[_theme]["bg"] = THEMES[_theme]["top"]
TONES = {"bg", "top", "left", "right", "side", "accent", "hi_top", "hi_l", "hi_r"}
STROKES = {"stroke", "muted", "hi_stroke"}
# What a lime face shows before it lights: the tone of the face it sits on.
HI_GROUND = {"hi_l": "left", "hi_r": "right", "hi_top": "top"}


def proj(x, y, z, s):
    """Project a 3D point to 2D isometric screen space (y down)."""
    return ((x - y) * C30 * s, (x + y) * S30 * s - z * s)


def hull(points):
    """Convex hull (monotone chain) of 2D points, counter-clockwise."""
    pts = sorted(set((round(p[0], 3), round(p[1], 3)) for p in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def rounded_rect(x0, y0, x1, y1, r, n=8):
    """Footprint points of a rounded rectangle in the x-y plane."""
    pts = []
    corners = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
    for cx, cy, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


class Drawing:
    """Collects SVG elements in draw order and tracks the bounding box."""

    def __init__(self, theme="dark", scale=40, sw=1.25, round=0.0, sil=1.6):
        self.t = THEMES[theme]
        self.s = scale
        self.sw = sw
        # Website phone weights: the outer contour is heavier than the lines inside it
        # (0.5 against 0.3 on verstack.ai). sil is that ratio; round softens box corners.
        self.round = round
        self.sil = sil
        self.els = []
        self.xs, self.ys = [], []
        self.anchors = {}
        self.off = (0.0, 0.0, 0.0)
        # Solids drawn inside an obj-<name> group, in 3D, so a scan can slice the real geometry
        # (see scan_slices); and the open groups, innermost last.
        self.solids = []
        self.prim = 0  # which drawing call a solid came from (a lying cylinder records several)
        self.gstack = []
        self.scan_targets = set()

    # --- low level -------------------------------------------------------
    def _proj(self, p):
        ox, oy, oz = self.off
        return proj(p[0] + ox, p[1] + oy, p[2] + oz, self.s)

    @contextlib.contextmanager
    def at(self, ox, oy, oz=0.0):
        """Place everything drawn inside the block at an offset: scenes reuse object drawings."""
        old = self.off
        self.off = (old[0] + ox, old[1] + oy, old[2] + oz)
        try:
            yield
        finally:
            self.off = old

    def _pt(self, p):
        X, Y = self._proj(p)
        self.xs.append(X)
        self.ys.append(Y)
        return X, Y

    def _attrs(self, fill, stroke, sw, dash=None):
        roles = ""
        if fill in TONES:
            roles += f' data-f="{fill}"'
        if fill in HI_GROUND:
            roles += f' data-ground="{HI_GROUND[fill]}"'
        if stroke in STROKES:
            roles += f' data-s="{stroke}"'
        fill = self.t.get(fill, fill) if fill else "none"
        stroke = self.t.get(stroke, stroke) if stroke else "none"
        a = f'fill="{fill}" stroke="{stroke}" stroke-width="{sw or self.sw}" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"{roles}'
        if dash:
            a += f' stroke-dasharray="{dash}"'
        return a

    def poly3(self, pts, fill="bg", stroke="stroke", sw=None, close=True, dash=None, extra=""):
        p2 = [self._pt(p) for p in pts]
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in p2)
        tag = "polygon" if close else "polyline"
        if not close:
            fill = None
        self.els.append(f'<{tag} points="{d}" {self._attrs(fill, stroke, sw, dash)}{extra}/>')

    def poly2(self, p2, fill="bg", stroke="stroke", sw=None, close=True):
        for x, y in p2:
            self.xs.append(x)
            self.ys.append(y)
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in p2)
        tag = "polygon" if close else "polyline"
        self.els.append(f'<{tag} points="{d}" {self._attrs(fill if close else None, stroke, sw)}/>')
        # (fill None on a closed shape draws an outline only)

    def line3(self, a, b, stroke="stroke", sw=None, dash=None):
        (x1, y1), (x2, y2) = self._pt(a), self._pt(b)
        self.els.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" {self._attrs(None, stroke, sw, dash)}/>')

    def anchor(self, name, p):
        self.anchors[name] = self._proj(p)

    def group(self, gid):
        """Open an SVG group (for motion: floors, parts). Close with end()."""
        self.els.append(f'<g id="{gid}">')
        self.gstack.append(gid)

    def end(self):
        self.els.append("</g>")
        if self.gstack:
            self.gstack.pop()

    # --- 3D record for scans -------------------------------------------------
    def solid(self, plan, z0, z1, convex=True):
        """Record a vertical solid: a footprint (x, y points) from height z0 to z1, in the
        innermost obj-<name> group. Drawing primitives call this; call it directly for a solid
        drawn by hand (a hull of outlines). Lying cylinders are recorded as stacked slabs."""
        group = next((g for g in reversed(self.gstack) if g.startswith("obj-")), None)
        if z1 - z0 < 0.02:
            return
        ox, oy, oz = self.off
        self.solids.append((group, [(x + ox, y + oy) for x, y in plan], z0 + oz, z1 + oz, convex, self.prim))

    def _lying(self, axis, c_other, cz, r, a0, a1, k=8):
        self.prim += 1
        for j in range(k):
            za, zb = cz - r + 2 * r * j / k, cz - r + 2 * r * (j + 1) / k
            zm = (za + zb) / 2
            w = r * math.sqrt(max(0.0, 1 - ((zm - cz) / r) ** 2))
            if axis == "x":
                self.solid([(a0, c_other - w), (a1, c_other - w), (a1, c_other + w), (a0, c_other + w)], za, zb)
            else:
                self.solid([(c_other - w, a0), (c_other + w, a0), (c_other + w, a1), (c_other - w, a1)], za, zb)

    def _sil3(self, q):
        _, plan, z0, z1, convex, _ = q
        a = [proj(x, y, z0, self.s) for x, y in plan]
        b = [proj(x, y, z1, self.s) for x, y in plan]
        if convex:
            return Polygon(hull(a + b)).buffer(0)
        m = len(plan)
        return unary_union([Polygon(w).buffer(0) for w in [a, b] + [[a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]] for i in range(m)]])

    def order_faults(self):
        """Pairs of solids drawn in the wrong order: a later solid that lies wholly behind an
        earlier one (farther along x or y, or below it) and overlaps it on screen paints over
        what should hide it. Returns [(earlier, later, overlap px)] as solid records."""
        S = self.solids
        box = [(min(x for x, _ in q[1]), max(x for x, _ in q[1]), min(y for _, y in q[1]), max(y for _, y in q[1]), q[2], q[3]) for q in S]
        sil = [self._sil3(q) for q in S]
        e = 1e-6

        def behind(a, b):  # a wholly on the far side of b along some axis
            A, B = box[a], box[b]
            return A[1] <= B[0] + e or A[3] <= B[2] + e or A[5] <= B[4] + e

        out = []
        for j in range(len(S)):
            for i in range(j):
                if S[i][5] == S[j][5] or not behind(j, i) or behind(i, j):
                    continue
                ov = sil[i].intersection(sil[j]).area
                if ov > max(4.0, 0.004 * min(sil[i].area, sil[j].area)):
                    out.append((S[i], S[j], ov))
        return out

    def scan_slices(self, group, n=64):
        """A scan's lit band, sliced by height: n screen-space outlines, bottom first. Slice k is
        where a horizontal plane between two heights meets each solid's visible surface (a
        chevron on a box's two front faces, an arc on a cylinder), less what nearer solids of
        the same object hide."""
        S = [q for q in self.solids if q[0] == group]
        if not S:
            return []
        zmin, zmax = min(q[2] for q in S), max(q[3] for q in S)

        def sil(q, za, zb):
            _, plan, _, _, convex, _ = q
            a = [proj(x, y, za, self.s) for x, y in plan]
            b = [proj(x, y, zb, self.s) for x, y in plan]
            if convex:
                return Polygon(hull(a + b)).buffer(0)
            m = len(plan)
            walls = [[a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]] for i in range(m)]
            return unary_union([Polygon(w).buffer(0) for w in [a, b] + walls])

        nearer = [Polygon()] * (len(S) + 1)
        for i in range(len(S) - 1, -1, -1):
            nearer[i] = nearer[i + 1].union(sil(S[i], S[i][2], S[i][3]))
        out = []
        for k in range(n):
            a, b = zmin + (zmax - zmin) * k / n, zmin + (zmax - zmin) * (k + 1) / n
            parts = []
            for i, q in enumerate(S):
                za, zb = max(a, q[2]), min(b, q[3])
                if zb - za < 1e-6:
                    continue
                piece = sil(q, za, zb)
                if zb < q[3] - 1e-6:
                    piece = piece.difference(sil(q, zb, q[3]))
                piece = piece.difference(nearer[i + 1])
                if not piece.is_empty:
                    parts.append(piece)
            u = unary_union(parts) if parts else Polygon()
            polys = [u] if u.geom_type == "Polygon" else [g for g in getattr(u, "geoms", []) if g.geom_type == "Polygon"]
            dd = ""
            for g in polys:
                if g.is_empty or g.area < 0.5:
                    continue
                for ring in [g.exterior] + list(g.interiors):
                    c = list(ring.coords)[:-1]
                    dd += "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in c) + "Z"
            out.append(dd)
        return out

    def layer(self, name):
        """An empty, named group at this point in the drawing order. Motion code puts things
        here (the walk trail on the floor) so everything drawn after it hides them."""
        self.els.append(f'<g id="layer-{name}" data-layer="{name}"></g>')

    def quad(self, pts, fill="bg", stroke="stroke"):
        """Any flat four-sided face given as 3D points (slanted parts)."""
        self.poly3(pts, fill, stroke)

    # --- solids ----------------------------------------------------------
    def outline(self, pts3, stroke="stroke"):
        """The heavy outer contour of a solid: the hull of its projected points, no fill."""
        sil = hull([self._proj(p) for p in pts3])
        self.poly2(sil, None, stroke, self.sw * self.sil)

    def box(self, x, y, z, w, d, h, fill="bg", hi=False, stroke=None):
        """Axis-aligned box; draws the two front faces and the top, then its outer contour.
        With Drawing(round=r) a box at least 1 unit across gets rounded vertical edges."""
        x1, y1, z1 = x + w, y + d, z + h
        self.prim += 1
        self.solid([(x, y), (x1, y), (x1, y1), (x, y1)], z, z1)
        st = stroke or ("hi_stroke" if hi else "stroke")
        r = min(self.round, 0.18 * min(w, d))
        toned = fill == "bg"
        if r > 0.05 and min(w, d) >= 1.0 and not hi:
            foot = rounded_rect(x, y, x1, y1, r)
            sil = hull([self._proj(p) for p in [(a, b, z) for a, b in foot] + [(a, b, z1) for a, b in foot]])
            self.poly2(sil, "side" if toned else fill, None)
            if toned:
                # the flat parts of the two faces; the rounded corners keep the side tone
                self.poly3([(x + r, y1, z), (x1 - r, y1, z), (x1 - r, y1, z1), (x + r, y1, z1)], "left", None)
                self.poly3([(x1, y + r, z), (x1, y1 - r, z), (x1, y1 - r, z1), (x1, y + r, z1)], "right", None)
            self.poly3([(a, b, z1) for a, b in foot], "top" if toned else fill, st)
            self.poly2(sil, None, st, self.sw * self.sil)
            return
        f_l, f_r, f_t = ("hi_l", "hi_r", "hi_top") if hi else (("left", "right", "top") if toned else (fill, fill, fill))
        # face looking down-left (y = y1)
        self.poly3([(x, y1, z), (x1, y1, z), (x1, y1, z1), (x, y1, z1)], f_l, st)
        # face looking down-right (x = x1)
        self.poly3([(x1, y, z), (x1, y1, z), (x1, y1, z1), (x1, y, z1)], f_r, st)
        self.poly3([(x, y, z1), (x1, y, z1), (x1, y1, z1), (x, y1, z1)], f_t, st)
        if self.sil > 1:
            self.outline([(a, b, c) for a in (x, x1) for b in (y, y1) for c in (z, z1)], st)

    def slab(self, foot, z0, z1, fill="bg", hi=False, stroke=None):
        """Convex prism from a footprint: silhouette, then the top outline."""
        st = stroke or ("hi_stroke" if hi else "stroke")
        self.prim += 1
        self.solid(foot, z0, z1)
        bottom = [(x, y, z0) for x, y in foot]
        top = [(x, y, z1) for x, y in foot]
        sil = hull([self._proj(p) for p in bottom + top])
        self.poly2(sil, "hi_l" if hi else ("side" if fill == "bg" else fill), st, self.sw * self.sil)
        self.poly3(top, "hi_top" if hi else ("top" if fill == "bg" else fill), st)

    def cylinder_z(self, cx, cy, r, z0, z1, fill="bg", stroke="stroke", n=72, top=True):
        """Upright cylinder."""
        self.prim += 1
        self.solid([(cx + r * math.cos(2 * math.pi * i / 32), cy + r * math.sin(2 * math.pi * i / 32)) for i in range(32)], z0, z1)
        circ = lambda z: [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z) for i in range(n)]
        sil = hull([self._proj(p) for p in circ(z0) + circ(z1)])
        self.poly2(sil, "side" if fill == "bg" else fill, stroke, self.sw * self.sil)
        if top:
            self.poly3(circ(z1), "top" if fill == "bg" else fill, stroke)

    def cylinder_x(self, cy, cz, r, x0, x1, fill="bg", stroke="stroke", n=72):
        """Cylinder lying along x (e.g. a battery cell)."""
        self._lying("x", cy, cz, r, x0, x1)
        circ = lambda x: [(x, cy + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        sil = hull([self._proj(p) for p in circ(x0) + circ(x1)])
        self.poly2(sil, "side" if fill == "bg" else fill, stroke, self.sw * self.sil)
        self.poly3(circ(x1), "right" if fill == "bg" else fill, stroke)

    def circle_on(self, plane, c, r, fill=None, stroke="stroke", sw=None, n=64):
        """Circle lying in a plane: 'z' (horizontal), 'x' or 'y' (vertical faces)."""
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            u, v = r * math.cos(a), r * math.sin(a)
            if plane == "z":
                pts.append((c[0] + u, c[1] + v, c[2]))
            elif plane == "x":
                pts.append((c[0], c[1] + u, c[2] + v))
            else:
                pts.append((c[0] + u, c[1], c[2] + v))
        self.poly3(pts, fill, stroke, sw)

    def rect_on(self, plane, at, u0, v0, u1, v1, fill=None, stroke="stroke", sw=None):
        """Rectangle on a face. plane 'x': u=y, v=z. plane 'y': u=x, v=z. plane 'z': u=x, v=y."""
        if plane == "x":
            pts = [(at, u0, v0), (at, u1, v0), (at, u1, v1), (at, u0, v1)]
        elif plane == "y":
            pts = [(u0, at, v0), (u1, at, v0), (u1, at, v1), (u0, at, v1)]
        else:
            pts = [(u0, v0, at), (u1, v0, at), (u1, v1, at), (u0, v1, at)]
        self.poly3(pts, fill, stroke, sw)

    def cylinder_y(self, cx, cz, r, y0, y1, fill="bg", stroke="stroke", n=72):
        """Cylinder lying along y, its round face toward the viewer (a dial on a wall)."""
        self._lying("y", cx, cz, r, y0, y1)
        circ = lambda y: [(cx + r * math.cos(2 * math.pi * i / n), y, cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        sil = hull([self._proj(p) for p in circ(y0) + circ(y1)])
        self.poly2(sil, "side" if fill == "bg" else fill, stroke, self.sw * self.sil)
        self.poly3(circ(y1), "left" if fill == "bg" else fill, stroke)

    def _disc2(self, c, r, n=48):
        """A sphere of radius r projects to a circle (the projection is a scaled orthographic one)."""
        X, Y = self._proj(c)
        R = r * self.s * math.sqrt(1.5)
        return [(X + R * math.cos(2 * math.pi * i / n), Y + R * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def sphere(self, c, r, fill="top", stroke="stroke"):
        """A ball (a head, a hand): its outline is a circle on screen."""
        self.poly2(self._disc2(c, r), fill, stroke, self.sw * self.sil)

    def capsule(self, a, b, r, fill="side", stroke="stroke"):
        """A rounded limb between two 3D points: the hull of the two end balls."""
        self.poly2(hull(self._disc2(a, r) + self._disc2(b, r)), fill, stroke, self.sw * self.sil)

    def panel_on(self, plane, at, u0, v0, u1, v1, r, fill=None, stroke="stroke", sw=None, extra="", n=5):
        """Rounded rectangle on a face (a key, a screen, a badge). Planes as rect_on."""
        pts = []
        for x, y in rounded_rect(u0, v0, u1, v1, min(r, 0.49 * (u1 - u0), 0.49 * (v1 - v0)), n=n):
            pts.append((at, x, y) if plane == "x" else (x, at, y) if plane == "y" else (x, y, at))
        self.poly3(pts, fill, stroke, sw, extra=extra)

    # --- one shape from several (no seams between stacked parts) ------------------------
    def blob(self, polys2d, fill, stroke="stroke", sw=None, clip=None):
        """Draw the union of several screen-space outlines as one shape with one outline (an arm
        from two segments, a head and neck, a pair of trousers). clip: keep only the part inside
        this screen-space outline (hair inside the head)."""
        u = unary_union([Polygon(p).buffer(0) for p in polys2d if len(p) >= 3])
        if clip is not None:
            u = u.intersection(Polygon(clip).buffer(0))
        for g in ([u] if u.geom_type == "Polygon" else [g for g in getattr(u, "geoms", []) if g.geom_type == "Polygon"]):
            if g.is_empty:
                continue
            self.poly2(list(g.exterior.coords)[:-1], fill, stroke, sw or self.sw * self.sil)

    def capsule2(self, a, b, r0, r1=None):
        """Screen outline of a limb segment from a to b, radius r0 tapering to r1."""
        return hull(self._disc2(a, r0) + self._disc2(b, r1 if r1 is not None else r0))

    def disc2(self, c, r):
        return self._disc2(c, r)

    def prism(self, face, vec, cap="top", side="side", stroke="stroke", extra=""):
        """A flat face of any shape (convex or not, in any plane) pushed along vec into a solid:
        its silhouette (the union of both faces and every side wall) in one outline, then the
        cap face (the one at face + vec, toward the viewer)."""
        top = [tuple(p[i] + vec[i] for i in range(3)) for p in face]
        if abs(vec[0]) < 1e-9 and abs(vec[1]) < 1e-9 and len({round(p[2], 6) for p in face}) == 1:
            z0 = face[0][2]
            self.prim += 1
            self.solid([(p[0], p[1]) for p in face], min(z0, z0 + vec[2]), max(z0, z0 + vec[2]), convex=False)
        walls = [[self._proj(face[i]), self._proj(face[(i + 1) % len(face)]), self._proj(top[(i + 1) % len(face)]), self._proj(top[i])] for i in range(len(face))]
        self.blob([[self._proj(p) for p in face], [self._proj(p) for p in top]] + walls, side, stroke)
        self.poly3(top, cap, stroke, extra=extra)

    def screen(self, prefix, tl, tr, bl):
        """Record a screen's corners (3D) as anchors <prefix>-tl/-tr/-bl/-br, so motion code can
        map content onto it exactly (the projection is affine)."""
        br = tuple(tr[i] + bl[i] - tl[i] for i in range(3))
        for k, p in (("tl", tl), ("tr", tr), ("bl", bl), ("br", br)):
            self.anchor(f"{prefix}-{k}", p)

    # --- output ----------------------------------------------------------
    def svg(self, pad=24, width=None):
        x0, y0 = min(self.xs) - pad, min(self.ys) - pad
        w, h = max(self.xs) - x0 + pad, max(self.ys) - y0 + pad
        attrs = f'viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}"'
        if width:
            attrs += f' width="{width}" height="{width * h / w:.0f}"'
        body = "\n".join(self.els)
        drawing_size = max(max(self.xs) - min(self.xs), max(self.ys) - min(self.ys))
        heaviest = max(float(m) for m in STROKE_WIDTH.findall(body))
        k = LINE_SHARE * drawing_size / heaviest
        body = STROKE_WIDTH.sub(lambda m: f'stroke-width="{float(m.group(1)) * k:.3f}"', body)
        body = body.replace(' vector-effect="non-scaling-stroke"', "")
        return f'<svg xmlns="http://www.w3.org/2000/svg" {attrs}>\n{body}\n</svg>\n', (x0, y0, w, h)
