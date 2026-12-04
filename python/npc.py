"""Moving obstacles that cross the lane: NPC runners, cars and packs of dogs.

A crosser waits beside the lane. When the player is a fixed running time away from the crossing
point, it crosses the lane at its own speed. It is a moving obstacle: a box tested with the same
AABB + section margin as the fixed obstacles (the runner is 0.7 m wide and 1.7 m tall, the car
3.85 m wide and 1.9 m tall, the dog pack 2.4 m wide and 0.9 m tall; jump and slide do not help).
The way to pass is to be on the side the crosser has already left when you arrive: it starts
on the side where the player is after the previous wall.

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


class Crosser:
    """Something that crosses the lane from one side to the other: a runner, a car or a pack of dogs.

    It waits beside the lane and starts when the player is `lead` metres before the crossing
    point `s`, timed so that when the player arrives the crosser's trailing edge has just left
    the side it started from. So the side it started from is the safe place; the middle and the
    far side collide. It is a box (`depth` along the lane, `span` across it, `height` tall)
    tested with the same AABB + section margin as the fixed obstacles."""
    kind = "npc"
    depth, span, height = 0.7, 0.7, 1.7
    edge = EDGE                                              # |lateral offset| where it waits
    extra = 0.0                                              # m of room added after its trailing edge has left the start side
    wide = False                                             # True: the box is deep, so the player is already in its way before the crossing point

    def __init__(self, s, speed, side):
        self.s, self.speed, self.side = s, speed, side           # side: +1 right of the lane, -1 left
        self.section = course.section_of(s)
        self.seg_index, self.forward = course.locate(s)
        self.arrive = self.span / 2 + self.extra                 # centre offset past the lane centre when the player arrives
        self.lat = side * self.edge                              # offset from the lane centre
        # the player's box meets the crosser's box `entry` metres before s (half its depth + the player's half
        # width + the largest margin + some room); the trailing edge must have left the start side by then
        self.entry = (self.depth / 2 + course.RUNNER_HALF_WIDTH + max(course.MARGINS) + 0.2) if self.wide else 0.0
        self.lead = self.entry + course.RUN_SPEED * ((self.edge + self.arrive) / speed)   # metres before s where it starts to run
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

    def _box(self):
        return course.oriented_box(self.segment, self.forward, self.lat, self.depth, self.span / 2, 0.0, self.height)

    @property
    def lo(self):
        return self._box()[0]

    @property
    def hi(self):
        return self._box()[1]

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
            if self.lat * self.side <= -self.edge:               # reached the other side
                self.done = True


class NpcRunner(Crosser):
    kind = "npc"
    depth, span, height = WIDTH, WIDTH, HEIGHT
    extra = ARRIVE - WIDTH / 2


class Car(Crosser):
    """A car drives across the lane, fast (about 11 m/s). 1.9 m tall: jump and slide do not help."""
    kind = "car"
    wide = True
    depth, span, height = 2.1, 3.85, 1.9
    edge = course.LANE_HALF + span / 2 + 0.6
    extra = 0.2

    def __init__(self, s, speed, side, model="car-kit/taxi.glb"):
        super().__init__(s, speed, side)
        self.model = model


class DogPack(Crosser):
    """Six dogs rush across the lane together: one box for the whole pack."""
    kind = "dogs"
    wide = True
    depth, span, height = 3.0, 2.4, 0.9
    edge = course.LANE_HALF + span / 2 + 0.6
    extra = 0.2
    # where each dog runs inside the pack: (forward offset along the lane, offset across), metres
    DOGS = ((-1.2, 0.4), (-0.7, -0.8), (-0.2, 0.7), (0.3, -0.3), (0.8, 0.9), (1.2, -0.6))


# crossing points are in the middle of the gaps between two fixed obstacles (s = 23 + 14k),
# away from corners and water stations, and after the first wall (it decides the safe side)
# (s, speed in m/s)
SPECS = ((121.0, 2.0), (303.0, 2.0), (345.0, 2.5), (401.0, 3.0), (443.0, 3.0), (457.0, 3.0), (513.0, 3.0))   # runners: 1 / 2 / 4 per section
CAR_SPECS = ((191.0, 11.0, "car-kit/taxi.glb"), (387.0, 11.0, "car-kit/delivery.glb"))   # section 2 x1, section 3 x1
PACK_SPECS = ((149.0, 3.5), (233.0, 3.5), (429.0, 4.0), (499.0, 4.0))      # section 1 x1, section 2 x1, section 3 x2


def _start_side(s):
    """A crosser starts on the side where the player should be: the side the nearest wall is not on when
    the player arrives on time (the wall's home side is where it is then, see Obstacle). A crosser that
    comes right before a wall (within 10 m) uses that wall, any other uses the wall before it, so the
    player never has to cross the lane between a crosser and the wall next to it."""
    walls = [ob for ob in course.OBSTACLES if ob.kind == "wall"]
    ahead = [ob for ob in walls if ob.s > s]
    if ahead and ahead[0].s - s <= 10.0:
        return -ahead[0].home_side
    return -[ob for ob in walls if ob.s < s][-1].home_side


def build_npcs():
    """Fresh NPC runners only."""
    return [NpcRunner(s, speed, _start_side(s)) for s, speed in SPECS]


def build_crossers():
    """Fresh runners, cars and dog packs, in the order they appear on the course."""
    out = build_npcs()
    out += [Car(s, speed, _start_side(s), model) for s, speed, model in CAR_SPECS]
    out += [DogPack(s, speed, _start_side(s)) for s, speed in PACK_SPECS]
    return sorted(out, key=lambda c: c.s)
