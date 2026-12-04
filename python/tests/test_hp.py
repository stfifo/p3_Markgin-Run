"""R2 (stumble and slow down) and R4 (HP, invulnerable time, game over)."""
import unittest

import numpy as np

import course
from autopilot import Autopilot, play
from runner import RECOVER_TIME, RUN_SPEED, Runner
from world import HIT_DAMAGE, INVULNERABLE_TIME, MAX_HP, World

DT = 1 / 60


def hurdle():
    return [ob for ob in course.OBSTACLES if ob.kind == "hurdle"][0]


def crash_into(ob):
    """A world whose runner runs straight into `ob`; stops at the hit."""
    w = World(start_s=ob.s - 8.0, obstacles=[ob], npcs=[])
    w.start()
    play(w, Autopilot(mistakes=("hurdle", "bar", "wall")), 5.0, until=lambda w: w.hits > 0)
    return w


class Stumble(unittest.TestCase):
    def test_stumble_state_within_0_1_s_and_half_speed(self):
        w = crash_into(hurdle())
        hit = [e for e in w.events if e["type"] == "hit"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(w.runner.state, Runner.STUMBLE)               # same frame as the hit
        self.assertLessEqual(hit[0]["speed_after"], 0.5 * hit[0]["speed_before"])
        self.assertAlmostEqual(hit[0]["speed_before"], RUN_SPEED)

    def test_speed_is_back_within_1_5_s(self):
        w = crash_into(hurdle())
        t_hit, frames = w.t, 0
        while w.runner.forward_speed < RUN_SPEED - 1e-9 and frames < 600:
            w.update(DT)
            frames += 1
        self.assertLessEqual(w.t - t_hit, RECOVER_TIME + 2 * DT)
        self.assertEqual(w.runner.state, Runner.RUN)                  # the stagger ended too

    def test_no_jump_while_stumbling(self):
        w = crash_into(hurdle())
        w.update(DT, jump=True)
        self.assertEqual(w.runner.state, Runner.STUMBLE)
        self.assertEqual(w.runner.y, 0.0)


class Hp(unittest.TestCase):
    def setUp(self):
        self.w = World(start_s=0.0, obstacles=[], npcs=[])      # only the hits the test registers
        self.w.start()
        self.ob = hurdle()
        self.box = (self.ob.lo, self.ob.hi)

    def hit(self):
        return self.w.register_hit(self.ob, *self.box)

    def test_one_hit_costs_2_hp(self):
        self.assertIsNotNone(self.hit())
        self.assertEqual(self.w.hp, MAX_HP - HIT_DAMAGE)

    def test_overlap_during_invulnerable_time_costs_nothing(self):
        self.hit()
        for _ in range(int(0.9 / DT)):                                  # still overlapping 0.9 s later
            self.w.update(DT)
            self.assertIsNone(self.hit())
        self.assertEqual(self.w.hp, MAX_HP - HIT_DAMAGE)                # one deduction in total
        for _ in range(int(0.2 / DT)):
            self.w.update(DT)
        self.assertIsNotNone(self.hit())                                # invulnerable time is over
        self.assertEqual(self.w.hp, MAX_HP - 2 * HIT_DAMAGE)

    def test_game_over_at_zero_and_never_below(self):
        n = 0
        while self.w.status == World.RUN and n < 100:
            if self.hit() is not None:
                n += 1
            self.w.update(INVULNERABLE_TIME + 0.05)
        self.assertEqual(n, MAX_HP // HIT_DAMAGE)
        self.assertEqual(self.w.status, World.OVER)
        self.assertEqual(self.w.runner.state, Runner.OVER)
        self.assertEqual(self.w.hp, 0)
        self.w.update(DT)
        self.hit()
        self.assertEqual(self.w.hp, 0)

    def test_finish_when_the_route_ends(self):
        w = World(start_s=course.LENGTH - 6.0, obstacles=[], npcs=[])
        w.start()
        play(w, Autopilot(), 5.0)
        self.assertEqual(w.status, World.FINISHED)
        self.assertEqual(w.hp, MAX_HP)


if __name__ == "__main__":
    unittest.main()
