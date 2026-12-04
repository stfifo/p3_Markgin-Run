"""The finish celebration: confetti, fireworks, nothing before the finish."""
import unittest

import numpy as np

import effects
from effects import Celebration
from world import World

DT = 1 / 60
RIGHT, UP = np.array([1.0, 0, 0]), np.array([0.0, 1, 0])


class Celebrate(unittest.TestCase):
    def test_nothing_before_the_finish(self):
        c = Celebration()
        c.update(1.0)
        self.assertFalse(c.active)
        self.assertEqual(c.billboards(RIGHT, UP), {})

    def test_confetti_bursts_at_the_finish_in_many_colours(self):
        c = Celebration()
        c.start(np.array([10.0, 0, 5.0]))
        self.assertEqual(c.count, effects.CONFETTI_COUNT)
        b = c.billboards(RIGHT, UP)
        self.assertGreaterEqual(len(b), 6)                               # several colours
        self.assertEqual(sum(len(v) for v in b.values()), effects.CONFETTI_COUNT * 6)

    def test_fireworks_follow_in_bursts_and_everything_ends(self):
        c = Celebration()
        c.start(np.zeros(3))
        peak, t = c.count, 0.0
        while c.active and t < 20:
            c.update(DT)
            peak = max(peak, c.count)
            t += DT
        self.assertGreater(peak, effects.CONFETTI_COUNT + effects.SPARKS)        # sparks added to the confetti
        self.assertFalse(c.active)
        self.assertLess(t, 10.0)

    def test_particles_fall_and_stay_above_the_road(self):
        c = Celebration()
        c.start(np.zeros(3))
        for _ in range(120):
            c.update(DT)
            self.assertTrue(np.all(c.pos[:, 1] > 0))

    def test_same_seed_same_show(self):
        a, b = Celebration(seed=3), Celebration(seed=3)
        for c in (a, b):
            c.start(np.zeros(3))
            for _ in range(90):
                c.update(DT)
        self.assertTrue(np.allclose(a.pos, b.pos))

    def test_world_finish_triggers_the_state_callback(self):
        import course
        w = World(start_s=course.LENGTH - 3.0, obstacles=[], npcs=[])
        seen = []
        w.on_state.append(seen.append)
        w.start()
        for _ in range(200):
            w.update(DT)
        self.assertEqual(seen[-1], World.FINISHED)


if __name__ == "__main__":
    unittest.main()
