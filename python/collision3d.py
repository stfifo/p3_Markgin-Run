"""Collision between the runner and the obstacles: axis-aligned boxes (AABB) with a margin.

The runner is a box 0.7 m wide and as tall as the current pose (1.6 m standing,
0.7 m sliding), lifted by the jump height. An obstacle box is made larger by
`margin` on every side (x, y and z) before the overlap test. The margin is the
difficulty knob: 0.00 / 0.15 / 0.30 m in the three sections of the course.
The same expanded box is what the collision visualisation draws (viz.py).

Overlap is strict: boxes that only touch do not collide.
"""
import numpy as np

import course

HALF = course.RUNNER_HALF_WIDTH


def player_box(pos, y, height):
    """World AABB (lo, hi) of the runner: pos = (x, _, z) of the feet centre, y = feet height."""
    return (np.array([pos[0] - HALF, y, pos[2] - HALF]),
            np.array([pos[0] + HALF, y + height, pos[2] + HALF]))


def expanded(lo, hi, margin):
    return lo - margin, hi + margin


def overlaps(alo, ahi, blo, bhi):
    return bool(np.all(alo < bhi) and np.all(ahi > blo))


def find_hit(plo, phi, obstacles, margins=course.MARGINS):
    """The first obstacle whose expanded box overlaps the runner box, as
    (obstacle, expanded_lo, expanded_hi), or None."""
    for ob in obstacles:
        lo, hi = expanded(ob.lo, ob.hi, margins[ob.section])
        if overlaps(plo, phi, lo, hi):
            return ob, lo, hi
    return None
