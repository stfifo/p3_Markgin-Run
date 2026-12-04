"""Game rules without OpenGL: runner on the route, collisions, HP, finish.

The game (marathon.py), the autopilot and the tests all step this class, so
what the tests measure is what the player gets. Everything that happens is
appended to `events` (a list of dicts with the time `t` and a `type`).

    READY --start()--> RUN --reach the end--> FINISHED
                        |
                        +--HP reaches 0--> OVER
"""
import numpy as np

import collision3d
import course
from npc import build_crossers
from runner import STAND_HEIGHT, Runner

MAX_HP = 20                 # 10 hearts, 2 HP each (like Minecraft)
HIT_DAMAGE = 2
INVULNERABLE_TIME = 1.0     # s without damage after a hit
HEAL = 4                    # HP from one cup of water (2 hearts)
STREAK_STEP = 5             # a reward at every 5th obstacle passed without touching it
PASSED_BY = 3.0             # m past an obstacle before it counts as passed


class World:
    READY, RUN, FINISHED, OVER = "READY", "RUN", "FINISHED", "OVER"

    def __init__(self, start_s=0.0, set_clip=None, obstacles=course.OBSTACLES, margins=course.MARGINS,
                 stations=course.STATIONS, npcs=None):
        self.runner = Runner(set_clip=set_clip)
        self.obstacles, self.margins = obstacles, margins
        self.stations = stations
        self.npcs = build_crossers() if npcs is None else npcs  # runners, cars and dog packs that cross the lane
        self.taken = set()                            # indices of the cups already taken
        self.status = self.READY
        self.t = 0.0                                  # race time (s)
        self.k, forward = course.locate(start_s)      # index of the segment the runner is on
        self.dist = start_s                           # distance along the route (m)
        self.lat = 0.0                                # offset from the lane centre (m, + = right)
        self.pos = course.SEGMENTS[self.k].point(forward)
        self.hp = MAX_HP
        self.invulnerable = 0.0
        self.hits = 0
        self.ignored_hits = 0                         # overlaps during the invulnerable time
        self.events = []
        self.on_hit = []                              # observers: f(event)
        self.on_state = []                            # observers: f(status)
        self.on_heal = []                             # observers: f(event)
        self.on_reward = []                           # observers: f(event) with event kind "streak" or "section"
        self.clock0 = start_s / course.RUN_SPEED      # the walls' clock: a runner who starts further on arrives on time too
        for ob in self.obstacles:
            if ob.speed:
                ob.set_time(self.clock0)
        self.items = sorted(list(self.obstacles) + list(self.npcs), key=lambda o: o.s)   # everything to get past, in order
        self.next_item = sum(1 for o in self.items if o.s + PASSED_BY < start_s)          # items before the start do not count
        self.touched = set()                          # ids of the items the runner overlapped (a hit or not)
        self.streak = 0                               # items passed in a row without touching one
        self.best_streak = 0
        self.passed = 0
        self.last_section = course.section_of(start_s)

    # -- helpers -----------------------------------------------------------
    @property
    def segment(self):
        return course.SEGMENTS[self.k]

    @property
    def section(self):
        return course.section_of(self.dist)

    @property
    def margin(self):
        return self.margins[self.section]

    @property
    def clock(self):
        """Time as the sliding walls see it: race time plus the time it takes to run to where the race started."""
        return self.clock0 + self.t

    def log(self, type, **data):
        self.events.append({"t": self.t, "type": type, **data})
        return self.events[-1]

    def _set_status(self, status):
        self.status = status
        self.log("state", state=status)
        for f in self.on_state:
            f(status)

    def start(self):
        if self.status == self.READY:
            self.runner.start()
            self._set_status(self.RUN)

    # -- one frame ---------------------------------------------------------
    def update(self, dt, left=False, right=False, jump=False, down=False):
        if self.status != self.RUN:
            return
        self.t += dt
        for ob in self.obstacles:
            if ob.speed:
                ob.set_time(self.clock)               # sliding walls
        self.invulnerable = max(0.0, self.invulnerable - dt)
        forward, sideways = self.runner.update(dt, left=left, right=right, jump=jump, down=down)
        seg = self.segment
        self.pos = self.pos + seg.dir * forward + seg.right * sideways
        f = float(np.dot(self.pos - seg.start, seg.dir))
        lat = float(np.dot(self.pos - seg.start, seg.right))
        self.lat = max(-course.LATERAL_LIMIT, min(course.LATERAL_LIMIT, lat))
        if self.lat != lat:
            self.runner.hit_side_wall()               # pressed against the lane edge
        self.pos = seg.point(f, self.lat)
        self.dist = max(self.dist, seg.s0 + f)
        for n in self.npcs:
            n.update(dt, self.dist)
        self.check_collision()
        self.check_water()
        self.check_rewards()
        if self.status == self.RUN and f >= seg.length:
            if self.k < len(course.SEGMENTS) - 1:
                self.k += 1                           # round the corner (the world position stays)
            else:
                self.runner.finish()
                self.log("finish", time=self.t, hp=self.hp)
                self._set_status(self.FINISHED)

    def player_box(self):
        return collision3d.player_box(self.pos, self.runner.y, self.runner.height)

    def check_collision(self):
        near = [ob for ob in self.obstacles if abs(ob.s - self.dist) < 4.0]
        near += [n for n in self.npcs if n.solid and abs(n.s - self.dist) < 4.0]
        plo, phi = self.player_box()
        found = collision3d.find_hit(plo, phi, near, self.margins)
        if found:
            self.touched.add(id(found[0]))
            self.streak = 0                           # touching an obstacle ends the streak, hit or not
            self.register_hit(*found)

    def check_rewards(self):
        """A reward for every STREAK_STEP obstacles passed cleanly in a row, and for entering a new section."""
        while self.next_item < len(self.items) and self.items[self.next_item].s + PASSED_BY < self.dist:
            item = self.items[self.next_item]
            self.next_item += 1
            if id(item) in self.touched:
                continue
            self.passed += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            if self.streak % STREAK_STEP == 0:
                self._reward("streak", count=self.streak)
        if self.section > self.last_section:
            self.last_section = self.section
            self._reward("section", section=self.section)

    def _reward(self, kind, **data):
        e = self.log("reward", reward=kind, pos=self.pos.copy(), **data)
        for f in self.on_reward:
            f(e)

    def check_water(self):
        plo, phi = self.player_box()
        for i, st in enumerate(self.stations):
            if i not in self.taken and abs(st.s - self.dist) < 4.0 and collision3d.overlaps(plo, phi, st.lo, st.hi):
                self.taken.add(i)
                before, self.hp = self.hp, min(MAX_HP, self.hp + HEAL)
                e = self.log("heal", station=i, hp_before=before, hp=self.hp, pos=self.pos.copy())
                for f in self.on_heal:
                    f(e)

    def register_hit(self, ob, lo, hi):
        """An overlap with an obstacle. It costs HP once per INVULNERABLE_TIME."""
        if self.invulnerable > 0 or self.status != self.RUN:
            self.ignored_hits += 1
            return None
        plo, phi = self.player_box()
        speed_before = self.runner.forward_speed
        self.hits += 1
        self.hp = max(0, self.hp - HIT_DAMAGE)
        self.invulnerable = INVULNERABLE_TIME
        self.runner.stumble()
        event = self.log("hit", kind=ob.kind, section=ob.section, margin=self.margins[ob.section],
                         hp=self.hp, speed_before=speed_before, speed_after=self.runner.forward_speed,
                         obstacle=(ob.lo.copy(), ob.hi.copy()), expanded=(lo.copy(), hi.copy()),
                         runner=(plo, phi), pos=self.pos.copy())
        for f in self.on_hit:
            f(event)
        if self.hp <= 0:
            self.runner.defeat()
            self._set_status(self.OVER)
        return event
