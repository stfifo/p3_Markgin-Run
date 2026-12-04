"""Water stations (HP +4, once per cup, never above 20) and the animation blend HUD (R8)."""
import unittest

import course
from animhud import OPTIONS, BlendControl, weights
from autopilot import Autopilot, play
from gltf import Animator, Clip
from world import HEAL, MAX_HP, World

DT = 1 / 60


class Water(unittest.TestCase):
    def run_to_station(self, hp, drink=True, i=0):
        st = course.STATIONS[i]
        w = World(start_s=st.s - 12.0, obstacles=[], npcs=[])
        w.hp = hp
        w.start()
        play(w, Autopilot(drink=drink), 6.0, until=lambda w: w.dist > st.s + 3)
        return w

    def test_stations_are_at_the_end_of_sections_1_and_2(self):
        self.assertEqual(len(course.STATIONS), 2)
        for k, st in enumerate(course.STATIONS, start=1):
            self.assertLess(course.SECTION_LENGTH * k - 30.0, st.s)
            self.assertLess(st.s, course.SECTION_LENGTH * k)
            self.assertTrue(all(abs(st.s - ob.s) >= 4.0 for ob in course.OBSTACLES))

    def test_taking_the_cup_heals_4_hp(self):
        w = self.run_to_station(hp=10)
        self.assertEqual(w.hp, 10 + HEAL)
        self.assertEqual(w.taken, {0})
        self.assertEqual([e["type"] for e in w.events if e["type"] == "heal"], ["heal"])

    def test_hp_never_goes_above_the_maximum(self):
        w = self.run_to_station(hp=MAX_HP - 2)
        self.assertEqual(w.hp, MAX_HP)

    def test_running_in_the_lane_centre_misses_the_cup(self):
        w = self.run_to_station(hp=10, drink=False)
        self.assertEqual(w.hp, 10)
        self.assertEqual(w.taken, set())

    def test_a_cup_heals_only_once(self):
        w = self.run_to_station(hp=4)
        hp = w.hp
        st = course.STATIONS[0]
        w.check_water()                       # still overlapping or not: the cup is gone
        self.assertEqual(w.hp, hp)


def fake_model(**durations):
    class M:
        clips = {n: Clip(n) for n in durations}
    for n, d in durations.items():
        M.clips[n].duration = d
    return M()


class BlendHud(unittest.TestCase):
    def play_and_measure(self, fade):
        a = Animator(fake_model(run=0.5, jump=0.5), "run")
        a.update(DT)
        a.play("jump", fade=fade, loop=False)
        sums, frames = [], 0
        while True:
            wo, wn = weights(a)[1], weights(a)[3]
            sums.append(wo + wn)
            if wn >= 1.0:
                break
            a.update(DT)
            frames += 1
            if frames > 200:
                break
        return sums, frames

    def test_weights_add_up_to_100_percent_every_frame(self):
        for fade in OPTIONS.values():
            sums, _ = self.play_and_measure(fade)
            self.assertTrue(all(abs(s - 1.0) < 1e-9 for s in sums), fade)

    def test_transition_lasts_the_fade_time(self):
        for fade in OPTIONS.values():
            _, frames = self.play_and_measure(fade)
            self.assertLessEqual(abs(frames - round(fade / DT)), 1, (fade, frames))

    def test_keys_1_2_3_set_the_fade_time(self):
        b = BlendControl()
        self.assertEqual(b.fade_for(0.1), 0.1)               # automatic: the game's own value
        for key, fade in ((1, 0.0), (2, 0.2), (3, 1.0)):
            b.set_option(key)
            self.assertEqual(b.fade_for(0.1), fade)
        b.set_option(0)
        self.assertEqual(b.fade_for(0.1), 0.1)


if __name__ == "__main__":
    unittest.main()
