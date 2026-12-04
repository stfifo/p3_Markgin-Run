"""NPC runners crossing the lane: passable by waiting on the side they leave, a hit otherwise."""
import unittest

import numpy as np

import course
import npc
from autopilot import Autopilot, play
from world import World

DT = 1 / 60


def testable():
    """Indices of the runners that start far enough after a corner to be run alone (the one at 121 m is 11 m after it)."""
    return [i for i, n in enumerate(npc.build_npcs())
            if n.s - max(c for c in course.CORNERS if c < n.s) - 2.0 >= n.lead + 3.0]


def trial(i, pilot, lateral=None):
    spec = npc.build_npcs()[i]
    start = max(spec.s - 25.0, max(c for c in course.CORNERS if c < spec.s) + 2.0)     # not before the corner: the lateral offset is set on this segment
    w = World(start_s=start, obstacles=[], npcs=[spec], stations=[])
    if lateral is not None:
        w.lat = lateral
        w.pos = w.segment.point(float(np.dot(w.pos - w.segment.start, w.segment.dir)), lateral)
    w.start()
    play(w, pilot, 10.0, until=lambda w: w.dist > spec.s + 4.0)
    return w, spec


class Npc(unittest.TestCase):
    def test_one_two_and_four_runners_in_the_three_sections(self):
        sections = [n.section for n in npc.build_npcs()]
        self.assertEqual([sections.count(k) for k in (0, 1, 2)], [1, 2, 4])
        self.assertEqual([n.speed for n in npc.build_npcs()], [2.0, 2.0, 2.5, 3.0, 3.0, 3.0, 3.0])

    def test_npc_waits_beside_the_lane_then_crosses_it(self):
        n = npc.build_npcs()[0]
        self.assertFalse(n.solid)
        n.update(DT, n.s - n.lead + 0.01)
        self.assertTrue(n.solid)
        for _ in range(int(2 * npc.EDGE / n.speed / DT) + 5):
            n.update(DT, n.s)
        self.assertTrue(n.done)
        self.assertFalse(n.solid)

    def test_standing_on_the_side_it_leaves_passes(self):
        self.assertGreaterEqual(len(testable()), 5)
        for i in testable():
            w, n = trial(i, Autopilot(), lateral=None)
            self.assertEqual(w.hits, 0, i)

    def test_standing_in_its_way_collides(self):
        for i in testable():
            w, n = trial(i, Autopilot(mistakes=("npc",)), lateral=-n_side(i) * 1.6)
            self.assertEqual(w.hits, 1, i)
            hit = [e for e in w.events if e["type"] == "hit"][0]
            self.assertEqual(hit["kind"], "npc")

    def test_jump_does_not_help(self):
        class Jumper(Autopilot):
            def keys(self, world):
                k = super().keys(world)
                n = world.npcs[0]
                k["jump"] = -4.0 < n.s - world.dist < 1.0
                return k
        w, n = trial(3, Jumper(mistakes=("npc",)), lateral=-n_side(3) * 1.6)
        self.assertEqual(w.hits, 1)

    def test_whole_course_with_the_autopilot_has_no_hit(self):
        w = World()
        w.start()
        play(w, Autopilot(), 200)
        self.assertEqual(w.status, World.FINISHED)
        self.assertEqual(w.hits, 0)


def n_side(i):
    return npc.build_npcs()[i].side


if __name__ == "__main__":
    unittest.main()
