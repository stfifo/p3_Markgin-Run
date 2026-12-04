"""Cars and packs of dogs crossing the lane: passable on the side they leave, a hit otherwise."""
import unittest

import numpy as np

import course
import npc
from autopilot import Autopilot, play
from world import World

DT = 1 / 60


def crossers(kind):
    return [c for c in npc.build_crossers() if c.kind == kind]


def trial(spec, pilot, lateral):
    w = World(start_s=spec.s - 15.0, obstacles=[], npcs=[spec], stations=[])
    w.lat = lateral
    w.pos = w.segment.point(float(np.dot(w.pos - w.segment.start, w.segment.dir)), lateral)
    w.start()
    play(w, pilot, 10.0, until=lambda w: w.dist > spec.s + 5.0)
    return w


class Layout(unittest.TestCase):
    def test_what_is_in_each_section(self):
        count = {}
        for c in npc.build_crossers():
            count[(c.section, c.kind)] = count.get((c.section, c.kind), 0) + 1
        self.assertEqual(count, {(0, "dogs"): 1, (0, "npc"): 1,
                                 (1, "car"): 1, (1, "dogs"): 1, (1, "npc"): 2,
                                 (2, "car"): 1, (2, "dogs"): 2, (2, "npc"): 4})

    def test_in_order_and_not_on_fixed_obstacles(self):
        cs = npc.build_crossers()
        self.assertEqual([c.s for c in cs], sorted(c.s for c in cs))
        for c in cs:
            self.assertTrue(all(abs(c.s - ob.s) >= 6.0 for ob in course.OBSTACLES), c.s)
            self.assertTrue(all(abs(c.s - k) >= 9.0 for k in course.CORNERS), c.s)
            self.assertTrue(all(abs(c.s - st.s) >= 9.0 for st in course.STATIONS), c.s)

    def test_sizes_and_speeds(self):
        car, dogs = crossers("car")[0], crossers("dogs")[0]
        self.assertGreaterEqual(car.speed, 10.0)                  # cars are fast
        self.assertGreater(car.speed, dogs.speed)
        self.assertGreater(car.span, dogs.span)
        self.assertGreater(car.height, 1.6)                       # jump (1.5 m) and slide cannot clear a car
        self.assertEqual(len(npc.DogPack.DOGS), 6)

    def test_starts_beside_the_lane_and_ends_on_the_other_side(self):
        for c in (crossers("car")[0], crossers("dogs")[0]):
            self.assertGreater(abs(c.lat) - c.span / 2, course.LANE_HALF)     # the whole box is outside the lane
            self.assertFalse(c.solid)
            c.update(DT, c.s - c.lead + 0.01)
            self.assertTrue(c.solid)
            for _ in range(int(2 * c.edge / c.speed / DT) + 5):
                c.update(DT, c.s)
            self.assertTrue(c.done)


class Passing(unittest.TestCase):
    def test_start_side_is_safe_anywhere_on_it(self):
        for kind in ("car", "dogs"):
            for spec in crossers(kind):
                for lat in (1.0, 1.6, 2.2, 2.6):
                    w = trial(spec, Autopilot(mistakes=("npc",)), spec.side * lat)
                    self.assertEqual(w.hits, 0, (kind, spec.s, lat))

    def test_standing_in_the_way_collides(self):
        for kind in ("car", "dogs"):
            for spec in crossers(kind):
                w = trial(spec, Autopilot(mistakes=("npc",)), -spec.side * 1.6)
                self.assertEqual(w.hits, 1, (kind, spec.s))
                self.assertEqual([e for e in w.events if e["type"] == "hit"][0]["kind"], kind)

    def test_just_past_the_middle_of_the_lane_collides(self):
        for spec in crossers("car") + crossers("dogs"):
            w = trial(spec, Autopilot(mistakes=("npc",)), -spec.side * 0.8)
            self.assertEqual(w.hits, 1, (spec.kind, spec.s))

    def test_jump_and_slide_do_not_help(self):
        class Acrobat(Autopilot):
            def keys(self, world):
                k = super().keys(world)
                n = world.npcs[0]
                k["jump"] = -5.0 < n.s - world.dist < 0.5
                return k
        for spec in crossers("car") + crossers("dogs"):
            w = trial(spec, Acrobat(mistakes=("npc",)), -spec.side * 1.6)
            self.assertEqual(w.hits, 1, (spec.kind, spec.s))

    def test_whole_course_with_timing_errors_has_no_hit(self):
        for jitter in (-0.2, 0.0, 0.2):
            w = World()
            w.start()
            play(w, Autopilot(jitter=jitter), 200)
            self.assertEqual((w.status, w.hits), (World.FINISHED, 0), jitter)


if __name__ == "__main__":
    unittest.main()
