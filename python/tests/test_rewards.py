"""Rewards in the middle of the run: a streak of clean passes and entering a new section."""
import unittest

import numpy as np

import course
from autopilot import Autopilot, play
from effects import Celebration
from world import STREAK_STEP, World

DT = 1 / 60


def run(pilot, **kw):
    w = World(**kw)
    got = []
    w.on_reward.append(got.append)
    w.start()
    play(w, pilot, 200)
    return w, got


class Rewards(unittest.TestCase):
    def test_clean_run_gets_a_streak_reward_every_five_and_two_section_rewards(self):
        w, got = run(Autopilot())
        total = len(w.items)
        self.assertEqual(w.passed, total)
        streaks = [e["count"] for e in got if e["reward"] == "streak"]
        self.assertEqual(streaks, list(range(STREAK_STEP, total + 1, STREAK_STEP)))
        self.assertEqual([e["section"] for e in got if e["reward"] == "section"], [1, 2])
        self.assertTrue(all(e["type"] == "reward" for e in w.events if "reward" in e))

    def test_touching_an_obstacle_ends_the_streak(self):
        w, got = run(Autopilot(fail_at=(6,)))                     # miss the 7th fixed obstacle on purpose
        self.assertEqual(w.hits, 1)
        counts = [e["count"] for e in got if e["reward"] == "streak"]
        self.assertEqual(counts[:2], [5, 5])                      # the second 5 is a new streak: it was cut at the 7th, not 10
        self.assertEqual(w.passed, len(w.items) - 1)              # the touched one does not count

    def test_items_before_the_start_do_not_count(self):
        w = World(start_s=300.0, npcs=[])
        self.assertEqual(w.next_item, sum(1 for o in w.items if o.s + 3.0 < 300.0))
        w.start()
        w.update(DT)
        self.assertEqual(w.passed, 0)

    def test_no_reward_before_anything_is_passed(self):
        w = World()
        w.start()
        got = []
        w.on_reward.append(got.append)
        for _ in range(60):
            w.update(DT)
        self.assertEqual(got, [])
        self.assertEqual(w.streak, 0)


class Shower(unittest.TestCase):
    def test_burst_adds_gold_sparks_that_travel_with_the_runner(self):
        c = Celebration(seed=1)
        c.burst(np.zeros(3), 50, drift=(0.0, 0.0, -5.0))
        self.assertEqual(c.count, 50)
        self.assertTrue(set(np.unique(c.color)) <= set(__import__("effects").GOLD))
        self.assertLess(c.vel[:, 2].mean(), -3.0)                 # moves along with the runner
        c.burst(np.zeros(3), 30, ring=True)
        self.assertEqual(c.count, 50 + 30 + 40)                   # bursts add up, the ring is 40 sparks

    def test_shower_dies_out(self):
        c = Celebration(seed=1)
        c.burst(np.zeros(3), 60, ring=True)
        for _ in range(int(3.0 / DT)):
            c.update(DT)
        self.assertFalse(c.active)


if __name__ == "__main__":
    unittest.main()
