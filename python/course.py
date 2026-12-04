"""The marathon course: a winding route along the roads of the tiled town (town.json).

    start (-54, 16) -> (24, 16) -> (24, -16) -> (88, -16) -> (88, 80) -> (24, 80)
                    -> (24, 112) -> (136, 112) -> (136, 48)       (set in route.json)

The town is the Starter Pack town tiled 2 x 2 (tools/make_town.py), so its roads form a
grid. The route turns left and right eight times, like a maze, and never crosses itself.
Every segment is axis-aligned and turns by 90 degrees, so every obstacle box stays
axis-aligned in world space. That keeps collision simple: the runner is an axis-aligned
box too, whatever direction it runs.

Pure data and numbers (no OpenGL), so tests and the game share it.
Each section has its own collision margin (the difficulty knob, see docs/PLAN.md).
"""
import json
import math
import os

import numpy as np



def load_route(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "route.json")):
    """The route is set in advance in route.json: points (x, z) joined by axis-aligned pieces."""
    with open(path, encoding="utf-8") as f:
        points = tuple((float(x), float(z)) for x, z in json.load(f)["waypoints"])
    for a, b in zip(points[:-1], points[1:]):
        if a[0] != b[0] and a[1] != b[1]:
            raise ValueError(f"route piece {a} -> {b} is not axis-aligned")
    return points


WAYPOINTS = load_route()                                          # (x, z) of the turning points
LANE_HALF = 3.0                     # obstacles span the lane z' in [-3, 3] (lateral offset)
RUNNER_HALF_WIDTH = 0.35            # half width of the runner's collision box
LATERAL_LIMIT = LANE_HALF - 0.35    # the runner's centre stays this close to the lane centre
MARGINS = (0.10, 0.20, 0.40)        # metres added to every side of an obstacle box, per section
RUN_SPEED = 5.0                     # m/s, automatic forward speed


class Segment:
    """One straight piece of the route. `right` is the runner's right-hand side."""

    def __init__(self, a, b, s0):
        a, b = np.array([a[0], 0.0, a[1]]), np.array([b[0], 0.0, b[1]])
        self.start = a
        self.length = float(np.linalg.norm(b - a))
        self.dir = (b - a) / self.length
        self.right = np.array([-self.dir[2], 0.0, self.dir[0]])
        self.s0 = s0                # distance along the route where this segment starts

    def point(self, forward, lateral=0.0):
        return self.start + self.dir * forward + self.right * lateral


def _build_segments():
    segs, s = [], 0.0
    for a, b in zip(WAYPOINTS[:-1], WAYPOINTS[1:]):
        seg = Segment(a, b, s)
        segs.append(seg)
        s += seg.length
    return segs


SEGMENTS = _build_segments()
LENGTH = SEGMENTS[-1].s0 + SEGMENTS[-1].length
SECTION_LENGTH = LENGTH / 3
CORNERS = [seg.s0 for seg in SEGMENTS[1:]]          # distances where the route turns


def turn_at(k):
    """+1 if the route turns right at the end of segment k, -1 if left (None after the last one)."""
    if k >= len(SEGMENTS) - 1:
        return None
    return 1 if float(np.dot(SEGMENTS[k + 1].dir, SEGMENTS[k].right)) > 0 else -1


def locate(s):
    """(segment index, forward offset inside it) for a distance s along the route."""
    for k, seg in enumerate(SEGMENTS):
        if s < seg.s0 + seg.length or k == len(SEGMENTS) - 1:
            return k, s - seg.s0


def section_of(s):
    """0, 1 or 2 for the part of the route at distance s."""
    return int(min(2, max(0, s // SECTION_LENGTH)))


def margin_at(s):
    return MARGINS[section_of(s)]


def oriented_box(seg, forward, lateral, depth, across_half, y0, y1):
    """World AABB of a box on a segment: `depth` along the run, `across_half` to each side
    of the lateral offset `lateral`. Segments turn by 90 degrees, so it is axis-aligned."""
    c = seg.point(forward, lateral)
    half = np.abs(seg.dir) * depth / 2 + np.abs(seg.right) * across_half
    return np.array([c[0] - half[0], y0, c[2] - half[2]]), np.array([c[0] + half[0], y1, c[2] + half[2]])


# kind -> (y_lo, y_hi, depth along the run, half width across or None = whole lane, color)
KINDS = {
    "hurdle": (0.0, 0.4, 0.3, None, "#e8742a"),
    "bar":    (1.1, 1.6, 0.3, None, "#8e44ad"),
    "wall":   (0.0, 2.0, 0.5, 1.25, "#5d6d7e"),
}
PATTERN = ("hurdle", "bar", "wall", "hurdle", "wall", "bar")
FIRST_S = 16.0
SPACING = 14.0
CORNER_CLEARANCE = 9.0              # no obstacle this close to a turn
END_CLEARANCE = 12.0                # nor this close to the finish line


WALL_SPEEDS = (1.0, 1.4, 1.8)       # m/s: walls slide from side to side, faster in each section
ON_TIME_AT = 1.2                    # m: where a wall is when the runner arrives on time (see Obstacle)


class Obstacle:
    """One obstacle: its kind, section and the exact box (lo, hi) that is drawn and tested.

    A wall slides sideways: its centre goes back and forth between the two sides of the lane at
    a constant speed (a triangle wave, lateral_at(t)). The wave is timed so that a runner who
    arrives on time (5 m/s from the start, `s / RUN_SPEED` seconds) meets the wall at 1.2 m on its
    `home` side, moving on; the safe place is then the other side. A runner who is late meets the
    wall somewhere else. World.update() calls set_time(clock) every frame, so lo/hi are the box
    at that time. Hurdles and bars stay put."""

    def __init__(self, kind, s, lateral):
        y0, y1, depth, half, color = KINDS[kind]
        self.kind, self.s, self.color = kind, s, color
        self.section = section_of(s)
        self.seg, self.forward = locate(s)
        if half is None:
            lateral, half = 0.0, LANE_HALF
        self._shape = (depth, half, y0, y1)
        self.home = lateral                                  # lateral offset of the centre at race time 0
        self.speed = WALL_SPEEDS[self.section] if kind == "wall" else 0.0
        self.travel = abs(lateral)                           # the centre moves between -travel and +travel
        self.phase = 0.0
        if self.speed:                                       # time shift: at the nominal arrival the centre is at 1.2 m on the home side
            u0 = 0.5 + (1 + ON_TIME_AT / self.travel) / 4    # tri(u0) = ON_TIME_AT / travel
            self.phase = u0 * 4 * self.travel / self.speed - s / RUN_SPEED
        self.set_time(0.0)

    def lateral_at(self, t):
        """Lateral offset of the box centre (+ = the runner's right) at race time t."""
        if not self.speed:
            return self.home
        u = (t + self.phase) * self.speed / (4 * self.travel)     # cycles: a full back-and-forth is 4 * travel long
        return math.copysign(self.travel, self.home) * (4 * abs(u % 1.0 - 0.5) - 1)

    def set_time(self, t):
        depth, half, y0, y1 = self._shape
        self.lateral = self.lateral_at(t)
        self.lo, self.hi = oriented_box(SEGMENTS[self.seg], self.forward, self.lateral, depth, half, y0, y1)

    @property
    def home_side(self):
        """+1 if the wall starts on the runner's right, -1 on the left (0 for the full-lane obstacles)."""
        return math.copysign(1.0, self.home) if self.home else 0.0

    @property
    def center(self):
        return (self.lo + self.hi) / 2


def build_obstacles():
    obstacles, side, i = [], 1, 0
    s = FIRST_S
    while s < LENGTH - END_CLEARANCE:
        if all(abs(s - c) >= CORNER_CLEARANCE for c in CORNERS):
            kind = PATTERN[i % len(PATTERN)]
            lateral = 0.0
            if kind == "wall":                    # walls alternate between the two sides of the lane
                lateral = side * (LANE_HALF - KINDS["wall"][3])
                side = -side
            obstacles.append(Obstacle(kind, s, lateral))
            i += 1
        s += SPACING
    return obstacles


OBSTACLES = build_obstacles()


class Station:
    """A water station at the end of a section: a worker stands beside the lane and holds
    out a cup of water at the lane edge. Running through the cup heals (world.py)."""

    def __init__(self, s):
        self.s = s
        self.seg = locate(s)[0]
        seg = SEGMENTS[self.seg]
        forward = locate(s)[1]
        self.npc_pos = seg.point(forward, LANE_HALF + 1.0)           # beside the lane, on the runner's right
        self.npc_dir = -seg.dir                                        # faces the runners coming
        self.cup_lateral = LANE_HALF - 0.55
        self.lo, self.hi = oriented_box(seg, forward, self.cup_lateral, 0.5, 0.25, 0.8, 1.3)

    @property
    def center(self):
        return (self.lo + self.hi) / 2


def build_stations():
    """One station at the end of section 1 and one at the end of section 2: the free spot
    near the section border (at least 4 m from every obstacle and 8 m from every turn)."""
    out = []
    for k in (1, 2):
        border = SECTION_LENGTH * k
        free = [s for s in np.arange(border - 30.0, border - 2.0, 0.5)
                if all(abs(s - o.s) >= 4.0 for o in OBSTACLES) and all(abs(s - c) >= 8.0 for c in CORNERS)]
        out.append(Station(max(free)))                                 # as close to the end as possible
    return out


STATIONS = build_stations()
