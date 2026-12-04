"""Learning visualisation of a collision (R5).

While the runner runs freely nothing is drawn. When a collision happens, for 2 seconds the
box is drawn on the RUNNER (the obstacle stays as it is):
  - the runner's box that was tested is drawn SOLID in red (exactly its lo/hi),
  - the same box grown by the section margin is drawn DASHED in red,
  - a label says the obstacle kind, the section and the margin.
Growing the obstacle by the margin or growing the runner by the margin gives the same
overlap test (overlap(runner, obstacle + m) == overlap(runner + m, obstacle)), so the
dashed box is the margin made visible on the runner.
`shapes()` returns plain vertex lists, so tests can check the boxes without OpenGL.
"""
import numpy as np
from OpenGL.GL import GL_LINES, GL_TRIANGLES

SHOW_TIME = 2.0
RED = (1.0, 0.15, 0.15)
YELLOW = (1.0, 0.85, 0.1)
DASH = 0.25                 # m
GAP = 0.15                  # m
SOLID_ALPHA = 0.5           # the solid box is half see-through, so the runner stays visible
SOLID_GROW = 0.004          # m, only for drawing: keeps the solid box from z-fighting with the obstacle

_EDGES = ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7))
_FACES = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))


def corners(lo, hi):
    return [np.array([x, y, z]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def solid_triangles(lo, hi, grow=0.0):
    c = corners(np.asarray(lo) - grow, np.asarray(hi) + grow)
    out = []
    for a, b, d, e in _FACES:
        out += [c[a], c[b], c[d], c[a], c[d], c[e]]
    return out


def dashed_lines(lo, hi):
    c = corners(lo, hi)
    out = []
    for a, b in _EDGES:
        length = float(np.linalg.norm(c[b] - c[a]))
        u = (c[b] - c[a]) / length
        s = 0.0
        while s < length:
            out += [c[a] + u * s, c[a] + u * min(length, s + DASH)]
            s += DASH + GAP
    return out


class CollisionViz:
    def __init__(self):
        self.active = None              # the shown collision: dict or None
        self.show_all = False           # A key: all obstacle boxes (debugging)
        self.draw_calls = 0             # calls of renderer.draw_shapes / draw_boxes (for the test)

    def on_hit(self, event):
        self.active = {"left": SHOW_TIME, "shown": 0.0, "kind": event["kind"], "section": event["section"],
                       "margin": event["margin"], "actual": event["runner"],
                       "expanded": (event["runner"][0] - event["margin"], event["runner"][1] + event["margin"])}

    def update(self, dt):
        if self.active:
            self.active["left"] -= dt
            self.active["shown"] += dt
            if self.active["left"] <= 0:
                self.active = None

    def label(self):
        a = self.active
        if not a:
            return None
        names = {"hurdle": "허들", "bar": "낮은 바", "wall": "벽", "npc": "러너", "car": "자동차", "dogs": "강아지 떼"}
        return f"{names[a['kind']]}  구간 {a['section'] + 1}  margin +{a['margin']:.2f} m"

    def grown(self, player_box=None):
        """(runner box, runner box grown by the margin): the box at the collision, or, while it is
        shown, the runner's current box so that it stays on the runner's body."""
        a = self.active
        if player_box is None:
            return a["actual"], a["expanded"]
        m = a["margin"]
        return player_box, (player_box[0] - m, player_box[1] + m)

    def label_anchor(self, player_box=None):
        lo, hi = self.grown(player_box)[1]
        return np.array([(lo[0] + hi[0]) / 2, hi[1], (lo[2] + hi[2]) / 2])

    def shapes(self, player_box=None):
        """(solid triangles, dashed lines) of the collision being shown, or None.
        With player_box the boxes follow the runner for the whole time they are shown."""
        if not self.active:
            return None
        actual, expanded = self.grown(player_box)
        return solid_triangles(*actual, grow=SOLID_GROW), dashed_lines(*expanded)

    def draw(self, renderer, view, proj, obstacle_boxes=(), player_box=None, margin=0.0):
        shapes = self.shapes(player_box)
        if shapes:
            solid, dashed = shapes
            renderer.draw_shapes(solid, GL_TRIANGLES, view, proj, RED, depth=True, alpha=SOLID_ALPHA)
            renderer.draw_shapes(dashed, GL_LINES, view, proj, RED, depth=False)
            self.draw_calls += 2
        if self.show_all:                                   # A key: the runner's box and all obstacle boxes
            boxes = list(obstacle_boxes) + ([player_box] if player_box else [])
            if boxes:
                renderer.draw_boxes(boxes, view, proj, color=(0.2, 0.9, 1.0))
                self.draw_calls += 1
            if player_box and margin > 0:                   # the box that is really tested: the runner's box grown by the section margin
                renderer.draw_shapes(dashed_lines(player_box[0] - margin, player_box[1] + margin), GL_LINES, view, proj, YELLOW, depth=False)
                self.draw_calls += 1
