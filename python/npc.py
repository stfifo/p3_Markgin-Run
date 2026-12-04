"""NPC runners that cross the lane (they raise the difficulty in sections 2 and 3).

An NPC waits beside the lane. When the player is a fixed running time away from the crossing
point, it runs across the lane at its own speed. It is a moving obstacle: a box 0.7 m wide and
1.7 m tall (jump and slide do not help) tested with the same AABB + section margin as the
fixed obstacles. The way to pass is to be on the side the NPC has already left when you
arrive: the NPC starts on the side where the player is after the previous wall.

No OpenGL; world.py updates the NPCs and tests them like obstacles.
"""
import numpy as np

import course

EDGE = 4.6                      # m from the lane centre where the NPC waits and where it leaves
HEIGHT = 1.7
WIDTH = 0.7
ARRIVE = 0.6                    # m: when the player reaches the crossing point the NPC is this far past the lane centre
# (distance s of the crossing, speed in m/s): 1 NPC in section 2 at ~2 m/s, 2 NPCs in section 3 at ~3 m/s
SPECS = ((303.0, 2.0), (401.0, 3.0), (443.0, 3.0))


class NpcRunner:
    kind = "npc"

    def __init__(self, s, speed, side):
        self.s, self.speed, self.side = s, speed, side           # side: +1 right of the lane, -1 left
        self.section = course.section_of(s)
        self.seg_index, self.forward = course.locate(s)
        self.lat = side * EDGE                                   # offset from the lane centre
        self.lead = course.RUN_SPEED * ((EDGE + ARRIVE) / speed)   # metres before s where it starts to run
        self.active = False                                      # running across now
        self.done = False

    @property
    def segment(self):
        return course.SEGMENTS[self.seg_index]

    @property
    def position(self):
        return self.segment.point(self.forward, self.lat)

    @property
    def direction(self):
        """World direction it runs in (across the lane)."""
        return -self.side * self.segment.right

    @property
    def lo(self):
        return course.oriented_box(self.segment, self.forward, self.lat, WIDTH, WIDTH / 2, 0.0, HEIGHT)[0]

    @property
    def hi(self):
        return course.oriented_box(self.segment, self.forward, self.lat, WIDTH, WIDTH / 2, 0.0, HEIGHT)[1]

    @property
    def solid(self):
        return self.active and not self.done

    def update(self, dt, dist):
        if self.done:
            return
        if not self.active and dist >= self.s - self.lead:
            self.active = True
        if self.active:
            self.lat -= self.side * self.speed * dt
            if self.lat * self.side <= -EDGE:                    # reached the other side
                self.done = True


def build_npcs():
    """Fresh NPC runners. Each starts on the side where the player is after the previous wall."""
    npcs = []
    for s, speed in SPECS:
        walls = [ob for ob in course.OBSTACLES if ob.kind == "wall" and ob.s < s]
        prev = walls[-1]
        seg = course.SEGMENTS[prev.seg]
        wall_side = 1.0 if float(np.dot(prev.center - seg.start, seg.right)) > 0 else -1.0
        npcs.append(NpcRunner(s, speed, -wall_side))
    return npcs
