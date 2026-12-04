"""Walls slide from side to side."""
import unittest

import numpy as np

import course
from autopilot import Autopilot, play
from world import World

DT = 1 / 60
WALLS = [ob for ob in course.OBSTACLES if ob.kind == "wall"]


class Sliding(unittest.TestCase):
    def test_only_walls_move_and_faster_in_each_section(self):
        for ob in course.OBSTACLES:
            self.assertEqual(ob.speed > 0, ob.kind == "wall")
        self.assertEqual([ob.speed for ob in WALLS], [course.WALL_SPEEDS[ob.section] for ob in WALLS])
        self.assertEqual(list(course.WALL_SPEEDS), sorted(course.WALL_SPEEDS))

    def test_the_wall_stays_in_the_lane_and_moves_at_a_constant_speed(self):
        for ob in WALLS:
            ts = np.arange(0.0, 3 * 4 * ob.travel / ob.speed, 0.01)
            x = np.array([ob.lateral_at(t) for t in ts])
            self.assertTrue(np.all(np.abs(x) <= ob.travel + 1e-9))
            self.assertAlmostEqual(abs(x).max(), ob.travel, places=1)       # it reaches both sides
            v = np.abs(np.diff(x)) / 0.01
            self.assertTrue(np.all(v <= ob.speed + 1e-6))
            self.assertGreater(np.median(v), ob.speed - 1e-6)

    def test_arriving_on_time_the_wall_is_on_its_home_side_at_1_2_m(self):
        for ob in WALLS:
            self.assertAlmostEqual(ob.lateral_at(ob.s / course.RUN_SPEED), ob.home_side * course.ON_TIME_AT, places=6)

    def test_the_box_follows_the_world_clock(self):
        ob = WALLS[0]
        w = World(obstacles=[ob], npcs=[])
        w.start()
        before = ob.center.copy()
        for _ in range(60):
            w.update(DT)
        self.assertAlmostEqual(w.clock, w.t)
        after = ob.center
        seg = course.SEGMENTS[ob.seg]
        moved = float(np.dot(after - before, seg.right))
        self.assertAlmostEqual(abs(moved), ob.speed * 1.0, delta=0.05) if abs(ob.lateral_at(0)) < ob.travel else None
        self.assertAlmostEqual(float(np.dot(after - seg.start, seg.right)), ob.lateral_at(w.t), places=6)
        self.assertAlmostEqual(ob.hi[1], 2.0)                                # the height does not change

    def test_starting_further_on_keeps_the_timing(self):
        ob = WALLS[3]
        w = World(start_s=ob.s - 10.0, obstacles=[ob], npcs=[])
        w.start()
        for _ in range(int(2.0 / DT)):                                       # 10 m at 5 m/s
            w.update(DT)
        self.assertAlmostEqual(ob.lateral_at(w.clock), ob.home_side * course.ON_TIME_AT, delta=0.02)

    def test_standing_still_where_the_wall_slides_to_collides(self):
        for ob in WALLS:
            w = World(start_s=ob.s - 10.0, obstacles=[ob], npcs=[])
            seg = w.segment
            lat = ob.home_side * course.ON_TIME_AT
            w.pos = seg.point(float(np.dot(w.pos - seg.start, seg.dir)), lat)
            w.start()
            play(w, Autopilot(mistakes=("wall",)), 6.0, until=lambda w: w.dist > ob.s + 4.0)
            self.assertEqual(w.hits, 1, ob.s)

    def test_a_late_runner_finds_the_wall_somewhere_else_and_the_pilot_still_passes(self):
        for late in (0.0, 0.4, 0.9, 1.3):                                    # seconds lost, e.g. after a stumble
            for ob in WALLS:
                w = World(start_s=ob.s - 10.0, obstacles=[ob], npcs=[])
                w.clock0 -= late                                             # the wall's phase as if the runner was late
                w.start()
                play(w, Autopilot(), 6.0, until=lambda w: w.dist > ob.s + 4.0)
                self.assertEqual(w.hits, 0, (late, ob.s))

    def test_the_pilot_keeps_its_side_while_the_wall_crosses_the_middle(self):
        ob = WALLS[2]
        w = World(start_s=ob.s - 12.0, obstacles=[ob], npcs=[])
        w.clock0 += 0.9
        w.start()
        pilot = Autopilot()
        sides = []
        for _ in range(int(2.4 / DT)):
            w.update(DT, **pilot.keys(w))
            sides.append(np.sign(pilot.side_of.get(id(ob), 0)))
        changes = sum(1 for a, b in zip(sides[:-1], sides[1:]) if a and b and a != b)
        self.assertEqual(changes, 0)


if __name__ == "__main__":
    unittest.main()
