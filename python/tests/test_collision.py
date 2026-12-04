"""R1 (right action passes, wrong action collides) and R3 (margin grows per section).

Run from python/:  uv run python -m unittest discover tests
"""
import unittest

import numpy as np

import collision3d
import course
from autopilot import Autopilot, play, wall_side
from runner import SLIDE_HEIGHT, STAND_HEIGHT
from world import World

JITTERS = [-0.2, -0.1, 0.0, 0.1, 0.2]


def trial(ob, pilot, lateral=None):
    """Run one obstacle alone, starting 10 m before it. Returns the world."""
    w = World(start_s=ob.s - 10.0, obstacles=[ob], npcs=[])
    if lateral is not None:                      # start already beside the obstacle
        seg = w.segment
        w.lat = lateral
        w.pos = seg.point(float(np.dot(w.pos - seg.start, seg.dir)), lateral)
    w.start()
    play(w, pilot, 6.0, until=lambda w: w.dist > ob.s + 4.0)
    return w


def of_kind(kind):
    return [ob for ob in course.OBSTACLES if ob.kind == kind]


class RightAndWrongActions(unittest.TestCase):
    def check(self, kind, right, wrong, lateral=lambda ob: None):
        obs = of_kind(kind)
        passed = [trial(ob, Autopilot(j), lateral(ob) if kind == "wall" and not right else None).hits == 0
                  for ob in obs for j in JITTERS] if right else None
        return obs, passed

    def test_hurdle(self):
        obs = of_kind("hurdle")
        good = [trial(ob, Autopilot(j)).hits for ob in obs for j in JITTERS]
        self.assertEqual(good, [0] * len(good))                       # a jump always passes
        bad = [trial(ob, Autopilot(0, mistakes=("hurdle",))).hits for ob in obs]
        self.assertTrue(all(h == 1 for h in bad), bad)                # running into it always collides

    def test_bar(self):
        obs = of_kind("bar")
        good = [trial(ob, Autopilot(j)).hits for ob in obs for j in JITTERS]
        self.assertEqual(good, [0] * len(good))                       # a slide always passes
        bad = [trial(ob, Autopilot(0, mistakes=("bar",))).hits for ob in obs]
        self.assertTrue(all(h == 1 for h in bad), bad)

    def test_wall(self):
        obs = of_kind("wall")
        good = [trial(ob, Autopilot(j)).hits for ob in obs for j in JITTERS]
        self.assertEqual(good, [0] * len(good))                       # stepping aside always passes
        # standing in front of the wall, a jump or a slide does not help
        bad = [trial(ob, Autopilot(0, mistakes=("wall",)), lateral=wall_side(ob) * course.ON_TIME_AT).hits for ob in obs]
        self.assertTrue(all(h == 1 for h in bad), bad)

    def test_bar_is_not_passed_by_jumping_and_hurdle_not_by_sliding(self):
        class Wrong(Autopilot):
            def keys(self, world):
                k = super().keys(world)
                k["jump"], k["down"] = k["down"], k["jump"]           # the other action
                return k
        for kind in ("hurdle", "bar"):
            for ob in of_kind(kind):
                self.assertEqual(trial(ob, Wrong()).hits, 1, (kind, ob.s))


class SectionMargin(unittest.TestCase):
    def test_margins_are_010_020_040(self):
        by_section = {}
        for ob in course.OBSTACLES:
            by_section.setdefault(ob.section, ob)
        self.assertEqual([course.margin_at(s) for s in (0, course.SECTION_LENGTH + 1, course.LENGTH - 1)],
                         [0.10, 0.20, 0.40])

    def test_same_position_passes_in_section_1_and_collides_in_section_3(self):
        hurdles = of_kind("hurdle")
        first, last = hurdles[0], hurdles[-1]
        self.assertEqual((first.section, last.section), (0, 2))
        for ob in (first, last):
            seg = course.SEGMENTS[ob.seg]
            # feet 0.15 m above the hurdle top, runner exactly above the obstacle
            pos = ob.center.copy()
            lo, hi = collision3d.player_box(pos, ob.hi[1] + 0.15, STAND_HEIGHT)
            hit = collision3d.find_hit(lo, hi, [ob])
            self.assertEqual(hit is not None, ob.section == 2, ob.section)

    def test_expanded_box_grows_by_the_margin_on_every_side(self):
        for ob in course.OBSTACLES:
            lo, hi = collision3d.expanded(ob.lo, ob.hi, course.MARGINS[ob.section])
            self.assertTrue(np.allclose(ob.lo - lo, course.MARGINS[ob.section]))
            self.assertTrue(np.allclose(hi - ob.hi, course.MARGINS[ob.section]))

    def test_slide_passes_under_the_bar_even_with_the_largest_margin(self):
        bar = [ob for ob in of_kind("bar") if ob.section == 2][0]
        lo, hi = collision3d.player_box(bar.center * [1, 0, 1], 0.0, SLIDE_HEIGHT)
        self.assertIsNone(collision3d.find_hit(lo, hi, [bar]))


if __name__ == "__main__":
    unittest.main()
