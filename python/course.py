"""The marathon course: a straight lane along +X, three sections, 18 obstacles.

Pure data and numbers (no OpenGL), so tests and the game share it.
Each section has its own collision margin (the difficulty knob, see docs/PLAN.md).
"""
import numpy as np

START_X = -220.0
FINISH_X = 230.0
LANE_HALF = 3.0                     # the lane is z in [-3, 3]
SECTION_LENGTH = (FINISH_X - START_X) / 3
MARGINS = (0.00, 0.15, 0.30)        # metres added to every side of an obstacle box, per section
RUN_SPEED = 5.0                     # m/s, automatic forward speed

# kind -> (y_lo, y_hi, depth along x, half width along z or None = whole lane, color)
KINDS = {
    "hurdle": (0.0, 0.4, 0.3, None, "#e8742a"),
    "bar":    (1.1, 1.6, 0.3, None, "#8e44ad"),
    "wall":   (0.0, 2.0, 0.5, 1.25, "#5d6d7e"),
}
# six obstacles per section; walls alternate between the left and right side of the lane
PATTERN = ("hurdle", "bar", "wall", "hurdle", "wall", "bar")
FIRST_X = START_X + 20.0
SPACING = 25.0


class Obstacle:
    """One obstacle: its kind, section and the exact box (lo, hi) that is drawn and tested."""

    def __init__(self, kind, x, z_center, section):
        y0, y1, depth, half, color = KINDS[kind]
        self.kind = kind
        self.section = section
        self.color = color
        zc = 0.0 if half is None else z_center
        zh = LANE_HALF if half is None else half
        self.lo = np.array([x - depth / 2, y0, zc - zh])
        self.hi = np.array([x + depth / 2, y1, zc + zh])

    @property
    def x(self):
        return float((self.lo[0] + self.hi[0]) / 2)


def section_of(x):
    """0, 1 or 2 for the part of the course around x."""
    return int(min(2, max(0, (x - START_X) // SECTION_LENGTH)))


def margin_at(x):
    return MARGINS[section_of(x)]


def build_obstacles():
    obstacles, side = [], 1
    for i in range(3 * len(PATTERN)):
        kind = PATTERN[i % len(PATTERN)]
        x = FIRST_X + SPACING * i
        z = 0.0
        if kind == "wall":
            z = side * (LANE_HALF - KINDS["wall"][3])      # flush with the lane edge
            side = -side
        obstacles.append(Obstacle(kind, x, z, section_of(x)))
    return obstacles


OBSTACLES = build_obstacles()
