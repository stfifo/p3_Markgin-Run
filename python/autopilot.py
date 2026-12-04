"""An input generator that plays the course: used by the tests, the fps measurement
and the autopilot run (CG_AUTO=1). It looks at the next obstacle and presses the keys
a player would: jump for a hurdle, slide under a bar, step aside for a wall.

`jitter` shifts the timing by that many metres so the tests can check that the
obstacles are passable with a little human error. `mistakes` is a set of obstacle
kinds for which it does the wrong thing on purpose (a demo of the collisions)."""
import numpy as np

import course
from world import MAX_HP

JUMP_LEAD = 0.464       # s: jump this long before the obstacle (the clear window of a full jump is centred there)
SLIDE_LEAD = 0.30       # s: slide starts this long before the obstacle
SLIDE_TAIL = 1.2        # m: and is held until this far behind it
STEER_DISTANCE = 14.0   # m: start moving aside this early for a wall
SIDE_TARGET = 1.6       # m from the lane centre
NPC_DISTANCE = 12.0      # m: look this far ahead for an NPC runner
SLIDE_BRAKE = 10.0      # m/s^2 used to predict where the sideways glide stops


def wall_side(ob):
    """+1 if the wall is on the runner's right, -1 on the left."""
    seg = course.SEGMENTS[ob.seg]
    return 1.0 if float(np.dot(ob.center - seg.start, seg.right)) > 0 else -1.0


class Autopilot:
    def __init__(self, jitter=0.0, mistakes=(), drink=True, fail_at=()):
        self.jitter = jitter
        self.drink = drink                 # take the cup at a water station when HP is not full
        self.mistakes = set(mistakes)
        self.fail_at = set(fail_at)         # indices (in course.OBSTACLES) of single obstacles it fails on purpose

    def next_obstacle(self, world):
        for ob in world.obstacles:
            if ob.s - world.dist > -3.0:
                return ob
        return None

    def keys(self, world):
        keys = dict(left=False, right=False, jump=False, down=False)
        ob = self.next_obstacle(world)
        if self.drink and world.hp < MAX_HP:
            st = next((s for i, s in enumerate(world.stations) if i not in world.taken and 0 < s.s - world.dist < 12.0), None)
            if st and (ob is None or ob.s > st.s):        # a station comes first: take the cup
                keys["right"] = world.lat < st.cup_lateral - 0.15
                return keys
        npc = next((n for n in world.npcs if not n.done and -2.0 < n.s - world.dist < NPC_DISTANCE), None)
        if npc and "npc" not in self.mistakes and (ob is None or npc.s < ob.s or ob.kind != "wall"):
            self._steer(world, npc.side * SIDE_TARGET, keys)     # stand where the NPC has already left
        if ob is None or ob.kind in self.mistakes or world.obstacles.index(ob) in self.fail_at:
            return keys
        r = world.runner
        v = max(r.forward_speed, 0.1)
        d = ob.s - world.dist + self.jitter
        if ob.kind == "hurdle":
            keys["jump"] = -3.0 < d <= v * JUMP_LEAD
        elif ob.kind == "bar":
            keys["down"] = -SLIDE_TAIL < d <= v * SLIDE_LEAD      # held until the bar is behind
        elif ob.kind == "wall" and d < STEER_DISTANCE and not (npc and npc.s < ob.s):
            self._steer(world, -wall_side(ob) * SIDE_TARGET, keys)
        return keys

    @staticmethod
    def _steer(world, target, keys):
        """Hold left or right so that the runner stops at `target` (lateral offset)."""
        stop = world.lat + world.runner.lat_v * abs(world.runner.lat_v) / (2 * SLIDE_BRAKE)   # where it stops if released now
        if stop < target - 0.1:
            keys["right"], keys["left"] = True, False
        elif stop > target + 0.1:
            keys["left"], keys["right"] = True, False


def play(world, pilot, seconds, dt=1 / 60, until=None):
    """Step the world with the pilot's keys; stops early when until(world) is true."""
    for _ in range(int(seconds / dt)):
        if world.status != world.RUN or (until and until(world)):
            break
        world.update(dt, **pilot.keys(world))
