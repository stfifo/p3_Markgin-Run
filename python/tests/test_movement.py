"""Movement feel: sideways acceleration, variable jump, jump distance, air control, slide.

Run from python/:  uv run python -m unittest discover tests
"""
import unittest

import runner as rn
from runner import Runner

DT = 1 / 60


def run(r, seconds, **keys):
    """Step the runner with constant keys; returns (forward, sideways) distance moved."""
    fwd = lat = 0.0
    for _ in range(round(seconds / DT)):
        df, dl = r.update(DT, **keys)
        fwd += df
        lat += dl
    return fwd, lat


def started(**kw):
    r = Runner(**kw)
    r.start()
    return r


def jump(r, hold_frames):
    """Press Up for hold_frames frames, then let go and wait for the landing.
    Returns (apex height, forward distance flown, frames in the air)."""
    apex = fwd = 0.0
    frames = 0
    r.update(DT, jump=True)
    for i in range(1, 600):
        df, _ = r.update(DT, jump=i < hold_frames)
        apex = max(apex, r.y)
        fwd += df
        frames += 1
        if not r.airborne:
            break
    return apex, fwd, frames


class SidewaysAcceleration(unittest.TestCase):
    def test_speeds_up_while_held(self):
        r = started()
        run(r, 0.25, right=True)
        self.assertAlmostEqual(r.lat_v, 2.0, delta=0.1)       # halfway after 0.25 s
        run(r, 0.25, right=True)
        self.assertAlmostEqual(r.lat_v, rn.MAX_LATERAL, delta=0.1)   # full speed after 0.5 s
        run(r, 1.0, right=True)
        self.assertLessEqual(r.lat_v, rn.MAX_LATERAL + 1e-9)  # never faster than the limit

    def test_slows_down_after_release(self):
        r = started()
        run(r, 1.0, left=True)
        self.assertAlmostEqual(r.lat_v, -rn.MAX_LATERAL, delta=0.1)
        run(r, 0.2, left=False)
        self.assertLess(abs(r.lat_v), rn.MAX_LATERAL)         # still gliding
        self.assertGreater(abs(r.lat_v), 0.0)
        run(r, 0.3, left=False)
        self.assertEqual(r.lat_v, 0.0)                        # stopped after about 0.4 s

    def test_reversing_brakes_faster_than_releasing(self):
        a, b = started(), started()
        run(a, 1.0, right=True)
        run(b, 1.0, right=True)
        run(a, 0.2, right=False)                              # release
        run(b, 0.2, left=True)                                # push the other way
        self.assertLess(b.lat_v, a.lat_v)

    def test_forward_motion_is_automatic(self):
        r = started()
        fwd, _ = run(r, 1.0)
        self.assertAlmostEqual(fwd, rn.RUN_SPEED, delta=0.05)

    def test_nothing_moves_before_the_start(self):
        r = Runner()
        self.assertEqual(run(r, 1.0, right=True, jump=True), (0.0, 0.0))


class VariableJump(unittest.TestCase):
    def test_tap_is_a_small_hop(self):
        apex, _, _ = jump(started(), hold_frames=3)           # Up held for 0.05 s
        self.assertLess(apex, 0.6)
        self.assertGreater(apex, 0.2)

    def test_hold_is_a_high_jump(self):
        apex, _, _ = jump(started(), hold_frames=200)
        self.assertAlmostEqual(apex, rn.JUMP_SPEED ** 2 / (2 * rn.GRAVITY), delta=0.1)   # about 1.5 m

    def test_height_grows_with_how_long_the_key_is_held(self):
        apexes = [jump(started(), hold_frames=n)[0] for n in (2, 4, 8, 200)]
        self.assertEqual(apexes, sorted(apexes))
        self.assertLess(apexes[0], apexes[-1] - 0.5)

    def test_a_held_key_does_not_jump_again_after_landing(self):
        r = started()
        jump(r, hold_frames=10 ** 6)                          # Up stays down all the way to the landing
        self.assertFalse(r.airborne)
        r.update(DT, jump=True)                               # ... and is still down
        self.assertFalse(r.airborne)

    def test_no_double_jump(self):
        r = started()
        r.update(DT, jump=True)
        r.update(DT, jump=False)
        vy = r.vy
        r.update(DT, jump=True)                               # pressed again in the air
        self.assertLess(r.vy, vy)                             # gravity only, no new take-off


class JumpDistance(unittest.TestCase):
    def test_faster_run_jumps_farther(self):
        fast = jump(started(), hold_frames=200)
        slow_runner = started()
        slow_runner.speed_scale = 0.4                         # e.g. right after a stumble
        slow = jump(slow_runner, hold_frames=200)
        self.assertAlmostEqual(fast[1] / slow[1], 1 / 0.4, delta=0.05)
        self.assertAlmostEqual(fast[1], rn.RUN_SPEED * fast[2] * DT, delta=0.1)

    def test_forward_speed_is_kept_in_the_air(self):
        r = started()
        r.update(DT, jump=True)
        r.speed_scale = 0.4                                   # changing the run speed in the air ...
        self.assertAlmostEqual(r.forward_speed, rn.RUN_SPEED)  # ... does not change the jump


class AirControl(unittest.TestCase):
    def test_can_steer_in_the_air_but_less_than_on_the_ground(self):
        ground, air = started(), started()
        run(ground, 0.2, right=True)
        air.update(DT, jump=True)
        run(air, 0.2, right=True, jump=True)
        self.assertGreater(air.lat_v, 0.0)
        self.assertAlmostEqual(air.lat_v / ground.lat_v, 0.5, delta=0.1)

    def test_momentum_stays_in_the_air(self):
        r = started()
        run(r, 1.0, right=True)                               # full sideways speed
        r.update(DT, right=True, jump=True)
        run(r, 0.3, right=False, jump=True)                   # let go of Right in the air
        self.assertGreater(r.lat_v, 0.8 * rn.MAX_LATERAL)     # still drifting
        grounded = started()
        run(grounded, 1.0, right=True)
        run(grounded, 0.5, right=False)
        self.assertEqual(grounded.lat_v, 0.0)                 # but stops on the ground (about 0.4 s)


class Slide(unittest.TestCase):
    def test_slide_stays_while_down_is_held(self):
        r = started()
        r.update(DT, down=True)
        self.assertEqual(r.state, Runner.SLIDE)
        self.assertEqual(r.height, rn.SLIDE_HEIGHT)
        run(r, 3.0, down=True)                                # held for 3 s: still sliding
        self.assertEqual(r.state, Runner.SLIDE)
        self.assertEqual(r.height, rn.SLIDE_HEIGHT)
        run(r, rn.SLIDE_MIN_TIME + 0.05, down=False)          # let go: up again
        self.assertEqual(r.state, Runner.RUN)
        self.assertEqual(r.height, rn.STAND_HEIGHT)

    def test_no_slide_in_the_air(self):
        r = started()
        r.update(DT, jump=True)
        r.update(DT, jump=True, down=True)
        self.assertNotEqual(r.state, Runner.SLIDE)


class Animation(unittest.TestCase):
    def test_clips_follow_the_state(self):
        clips = []
        r = Runner(set_clip=lambda name, *a: clips.append(name))
        r.start()
        r.update(DT, jump=True)
        jump(r, hold_frames=200)
        r.update(DT, down=True)
        self.assertEqual(clips, ["idle", "sprint", "jump", "fall", "sprint", "crouch"])


if __name__ == "__main__":
    unittest.main()
