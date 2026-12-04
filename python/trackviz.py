"""The route made visible on the road, like the track in Temple Run.

  - a translucent coloured band over the lane (blue, yellow, red for the three sections),
  - bright rails along both lane edges,
  - white chevrons (>) every 6 m that point the way to run,
  - a gold bent arrow 4.5 to 9 m before every corner that shows which way it turns,
  - a trail of the places the runner has just been.

No OpenGL: track_shapes() and Trail.triangles() return flat triangles in world space, grouped
by style, and the game draws each group with Renderer.draw_shapes.
"""
import numpy as np

import course

SECTION_COLOR = ((0.25, 0.60, 0.95), (0.95, 0.78, 0.15), (0.95, 0.30, 0.25))     # blue, yellow, red (as the old guide line)
BAND_ALPHA, RAIL_ALPHA = 0.30, 0.90
BEHIND, AHEAD = 12.0, 75.0          # m of route drawn behind and in front of the runner
CHEVRON_EVERY = 6.0
RAIL_WIDTH = 0.30
Y_BAND, Y_RAIL, Y_CHEVRON, Y_ARROW, Y_TRAIL = 0.04, 0.06, 0.08, 0.10, 0.12      # layers just above the road
HALF = course.LANE_HALF


def _quad(seg, f0, f1, l0, l1, y):
    """Two triangles for the rectangle f0..f1 (along the segment) by l0..l1 (across it)."""
    a, b = seg.point(f0, l0), seg.point(f1, l0)
    c, d = seg.point(f1, l1), seg.point(f0, l1)
    for p in (a, b, c, a, c, d):
        yield np.array([p[0], y, p[2]])


def _tri(seg, p0, p1, p2, y):
    for f, l in (p0, p1, p2):
        p = seg.point(f, l)
        yield np.array([p[0], y, p[2]])


def _band_range(k, seg):
    """The part of a segment that its band covers: the corner square is given to the segment before it."""
    start = HALF if k > 0 else 0.0
    end = seg.length + (HALF if k < len(course.SEGMENTS) - 1 else 0.0)
    return start, end


def _rail_range(k, seg):
    last = k == len(course.SEGMENTS) - 1
    return (HALF if k > 0 else 0.0), seg.length - (0.0 if last else HALF)


def track_shapes(dist):
    """Everything to draw for a runner at route distance `dist`:
    {"band0".."band2": tris, "rail0".."rail2": tris, "chevron": tris, "arrow": tris}."""
    s0, s1 = dist - BEHIND, dist + AHEAD
    out = {}

    def add(key, verts):
        out.setdefault(key, []).extend(verts)

    for k, seg in enumerate(course.SEGMENTS):
        lo, hi = _band_range(k, seg)
        lo, hi = max(lo, s0 - seg.s0), min(hi, s1 - seg.s0)
        if hi <= lo:
            continue
        borders = [lo] + [b - seg.s0 for b in (course.SECTION_LENGTH, 2 * course.SECTION_LENGTH) if lo < b - seg.s0 < hi] + [hi]
        for a, b in zip(borders[:-1], borders[1:]):
            sec = course.section_of(seg.s0 + (a + b) / 2)
            add(f"band{sec}", _quad(seg, a, b, -HALF, HALF, Y_BAND))
        rlo, rhi = _rail_range(k, seg)
        rlo, rhi = max(rlo, s0 - seg.s0), min(rhi, s1 - seg.s0)
        if rhi > rlo:
            sec = course.section_of(seg.s0 + (rlo + rhi) / 2)
            for side in (-1, 1):
                add(f"rail{sec}", _quad(seg, rlo, rhi, side * (HALF - 0.05 - RAIL_WIDTH), side * (HALF - 0.05), Y_RAIL))
        # chevrons on a fixed grid along the route
        first = int(np.ceil(max(s0, seg.s0 + HALF + 0.5) / CHEVRON_EVERY))
        s = first * CHEVRON_EVERY
        while s <= min(s1, seg.s0 + seg.length - HALF - 0.5):
            f = s - seg.s0
            for side in (-1, 1):                       # two arms of a ">" meeting at the tip
                add("chevron", _quad_arm(seg, f, side))
            s += CHEVRON_EVERY
        turn = course.turn_at(k)
        if turn is not None and s0 < seg.s0 + seg.length < s1 + 9.0:
            add("arrow", _turn_arrow(seg, turn))
    return {key: np.array(v) for key, v in out.items()}


def _quad_arm(seg, f, side):
    """One arm of a chevron: from the back corner (lateral side * 0.9) to the tip (lateral 0), 0.3 m thick."""
    t = 0.30
    a, b = (f - 0.5, side * 0.9), (f + 0.5, 0.0)
    pts = [a, b, (b[0] - t, b[1]), (a[0] - t, a[1])]
    verts = []
    for i in (0, 1, 2, 0, 2, 3):
        p = seg.point(*pts[i])
        verts.append(np.array([p[0], Y_CHEVRON, p[2]]))
    return verts


def _turn_arrow(seg, turn):
    """A bent arrow before the corner: straight on for a while, then toward the side it turns to."""
    f0, f1, w = seg.length - 9.0, seg.length - 4.5, 0.2
    reach = 2.2
    verts = []
    verts += _quad(seg, f0, f1 + w, -w, w, Y_ARROW)                                   # the shaft going forward
    lat0, lat1 = sorted((0.0, turn * reach))
    verts += _quad(seg, f1 - w, f1 + w, lat0 - w * (turn < 0), lat1 + w * (turn > 0), Y_ARROW)    # the leg to the side
    tip = turn * (reach + 0.9)
    verts += _tri(seg, (f1 - 0.6, turn * reach), (f1 + 0.6, turn * reach), (f1, tip), Y_ARROW)    # the head
    return verts


class Trail:
    """The places the runner has been: a thin strip behind it."""
    STEP = 0.5                   # m between two points
    KEEP = 90                    # points kept (about 45 m)
    WIDTH = 0.09                 # half width of the strip

    def __init__(self):
        self.points = []

    def clear(self):
        self.points = []

    def add(self, pos):
        p = np.array([pos[0], pos[2]], float)
        if not self.points or np.linalg.norm(p - self.points[-1]) >= self.STEP:
            self.points.append(p)
            del self.points[:-self.KEEP]

    def triangles(self, head=None):
        """Strip triangles through the points (and up to `head`, the runner's position), oldest first,
        as (old half, new half) so the tail can be drawn fainter."""
        pts = list(self.points)
        if head is not None and pts:
            pts.append(np.array([head[0], head[2]], float))
        if len(pts) < 2:
            return np.zeros((0, 3)), np.zeros((0, 3))
        pts = np.array(pts)
        a, b = pts[:-1], pts[1:]
        d = b - a
        n = np.linalg.norm(d, axis=1)
        keep = n >= 1e-6
        a, b, d, n = a[keep], b[keep], d[keep], n[keep]
        side = np.stack([-d[:, 1], d[:, 0]], axis=1) / n[:, None] * self.WIDTH
        corners = np.stack([a - side, b - side, b + side, a + side], axis=1)            # (quads, 4, 2)
        tri = corners[:, [0, 1, 2, 0, 2, 3]]                                            # (quads, 6, 2)
        verts = np.zeros(tri.shape[:2] + (3,))
        verts[..., 0], verts[..., 1], verts[..., 2] = tri[..., 0], Y_TRAIL, tri[..., 1]
        half = len(verts) // 2
        return verts[:half].reshape(-1, 3), verts[half:].reshape(-1, 3)
