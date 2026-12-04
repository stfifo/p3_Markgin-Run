"""R5 (collision box shown only at the collision, same box as the test) and R7 (four feedbacks)."""
import unittest

import numpy as np

import collision3d
import course
from autopilot import Autopilot, play, wall_side
from feedback import Feedback
from viz import SHOW_TIME, CollisionViz, dashed_lines, solid_triangles
from world import World

DT = 1 / 60


class FakeRenderer:
    def __init__(self):
        self.calls = []

    def draw_shapes(self, verts, mode, view, proj, color, depth=False, alpha=1.0):
        self.calls.append(("shapes", len(verts)))

    def draw_boxes(self, boxes, view, proj, color=None):
        self.calls.append(("boxes", len(boxes)))


class FakeSound:
    def __init__(self):
        self.played = []

    def play(self, role, pos=None, volume=1.0):
        self.played.append(role)


def crash(ob_kind, section):
    """A run that crashes into the first obstacle of that kind in that section; returns (world, viz, feedback, sound)."""
    ob = [o for o in course.OBSTACLES if o.kind == ob_kind and o.section == section][0]
    w = World(start_s=ob.s - 8.0, obstacles=[ob], npcs=[])
    viz, snd = CollisionViz(), FakeSound()
    fb = Feedback(w, snd)
    w.on_hit.append(viz.on_hit)
    if ob_kind == "wall":                          # start in front of the wall (the lane centre just misses it)
        seg = w.segment
        w.lat = wall_side(ob) * 1.75
        w.pos = seg.point(float(np.dot(w.pos - seg.start, seg.dir)), w.lat)
    w.start()
    return w, viz, fb, snd, ob


def run_until_hit(w, viz, fb, seconds=6.0):
    pilot = Autopilot(mistakes=("hurdle", "bar", "wall"))
    for _ in range(int(seconds / DT)):
        w.update(DT, **pilot.keys(w))
        viz.update(DT)
        fb.update(DT)
        if w.hits:
            return


class Visualisation(unittest.TestCase):
    def test_nothing_is_drawn_without_a_collision(self):
        w = World(start_s=0.0)
        viz, r = CollisionViz(), FakeRenderer()
        w.on_hit.append(viz.on_hit)
        w.start()
        play(w, Autopilot(), 30.0, until=lambda w: w.dist > 120)       # a clean run past several obstacles
        for _ in range(300):
            viz.update(DT)
            viz.draw(r, None, None)
        self.assertEqual(w.hits, 0)
        self.assertEqual(r.calls, [])
        self.assertEqual(viz.draw_calls, 0)

    def test_shown_boxes_are_the_tested_boxes_and_the_margin_grows(self):
        for section, margin in ((0, 0.10), (1, 0.20), (2, 0.40)):
            for kind in ("hurdle", "bar", "wall"):
                if not [o for o in course.OBSTACLES if o.kind == kind and o.section == section]:
                    continue
                w, viz, fb, snd, ob = crash(kind, section)
                run_until_hit(w, viz, fb)
                self.assertEqual(w.hits, 1, (kind, section))
                e = [e for e in w.events if e["type"] == "hit"][0]
                a = viz.active
                self.assertTrue(np.array_equal(a["actual"][0], e["runner"][0]))       # the runner's box: error 0
                self.assertTrue(np.array_equal(a["actual"][1], e["runner"][1]))
                self.assertTrue(np.array_equal(e["obstacle"][0], ob.lo))              # the obstacle is left alone
                self.assertTrue(np.allclose(a["actual"][0] - a["expanded"][0], margin))
                self.assertTrue(np.allclose(a["expanded"][1] - a["actual"][1], margin))
                tris = np.array(solid_triangles(*a["actual"]))
                self.assertTrue(np.allclose(tris.min(axis=0), e["runner"][0]) and np.allclose(tris.max(axis=0), e["runner"][1]))
                # the dashed runner box grown by the margin tests the same as the obstacle grown by the margin
                self.assertTrue(collision3d.overlaps(*a["expanded"], ob.lo, ob.hi))
                self.assertTrue(collision3d.overlaps(e["runner"][0], e["runner"][1], *e["expanded"]))

    def test_shown_for_two_seconds(self):
        w, viz, fb, snd, ob = crash("hurdle", 0)
        run_until_hit(w, viz, fb)
        r = FakeRenderer()
        frames = 0
        while viz.active:
            viz.draw(r, None, None)
            viz.update(DT)
            frames += 1
        self.assertAlmostEqual(frames * DT, SHOW_TIME, delta=0.2)
        self.assertGreater(len(r.calls), 0)
        n = len(r.calls)
        viz.draw(r, None, None)
        self.assertEqual(len(r.calls), n)                                # gone afterwards

    def test_the_box_follows_the_runner_while_it_is_shown(self):
        w, viz, fb, snd, ob = crash("hurdle", 1)
        run_until_hit(w, viz, fb)
        at_hit = viz.shapes()
        for _ in range(60):                                              # 1 s later the runner has moved on
            w.update(DT)
            viz.update(DT)
        self.assertIsNotNone(viz.active)
        box = w.player_box()
        solid, _ = viz.shapes(box)
        tris = np.array(solid)
        self.assertTrue(np.allclose(tris.min(axis=0), box[0], atol=0.01) and np.allclose(tris.max(axis=0), box[1], atol=0.01))
        self.assertFalse(np.allclose(np.array(at_hit[0]).min(axis=0), tris.min(axis=0), atol=0.5))   # not left behind
        lo, hi = viz.grown(box)[1]
        self.assertTrue(np.allclose(box[0] - lo, 0.20) and np.allclose(hi - box[1], 0.20))

    def test_dashes_follow_the_box_edges(self):
        lo, hi = np.zeros(3), np.array([1.0, 2.0, 3.0])
        pts = np.array(dashed_lines(lo, hi))
        self.assertTrue(np.all(pts >= lo - 1e-9) and np.all(pts <= hi + 1e-9))
        self.assertGreater(len(pts), 24)                                 # broken into pieces, not 12 plain lines

    def test_b_key_draws_all_boxes_only_when_on(self):
        viz, r = CollisionViz(), FakeRenderer()
        boxes = [(ob.lo, ob.hi) for ob in course.OBSTACLES]
        viz.draw(r, None, None, boxes)
        self.assertEqual(r.calls, [])
        viz.show_all = True
        viz.draw(r, None, None, boxes)
        self.assertEqual(r.calls, [("boxes", len(boxes))])
        viz.draw(r, None, None, boxes, (np.zeros(3), np.ones(3)))        # plus the runner's own box
        self.assertEqual(r.calls[-1], ("boxes", len(boxes) + 1))

    def test_b_key_also_draws_the_margin_box_of_the_runner(self):
        viz, r = CollisionViz(), FakeRenderer()
        viz.show_all = True
        box = (np.zeros(3), np.ones(3))
        viz.draw(r, None, None, [], box, 0.0)                            # section 1: margin 0, nothing extra
        self.assertEqual([c[0] for c in r.calls], ["boxes"])
        r.calls.clear()
        viz.draw(r, None, None, [], box, 0.30)                           # section 3: the grown box is drawn too
        self.assertEqual([c[0] for c in r.calls], ["boxes", "shapes"])
        pts = np.array(dashed_lines(box[0] - 0.30, box[1] + 0.30))
        self.assertEqual(r.calls[-1], ("shapes", len(pts)))
        self.assertAlmostEqual(pts.min(), -0.30)
        self.assertAlmostEqual(pts.max(), 1.30)


class FeedbackOnHit(unittest.TestCase):
    def test_four_feedbacks_per_collision(self):
        for kind in ("hurdle", "bar", "wall"):
            w, viz, fb, snd, ob = crash(kind, 0)
            run_until_hit(w, viz, fb)
            kinds = sorted(k for _, k in fb.log)
            self.assertEqual(kinds, ["anim", "shake", "sound", "text"], kind)      # 4/4
            self.assertEqual(snd.played, ["wall"])
            self.assertTrue(fb.message)

    def test_no_shake_when_switched_off(self):
        w, viz, fb, snd, ob = crash("hurdle", 0)
        fb.toggle_shake()
        run_until_hit(w, viz, fb)
        self.assertEqual(sorted(k for _, k in fb.log), ["anim", "sound", "text"])
        self.assertEqual(fb.shake_offset(1.0), (0.0, 0.0))

    def test_shake_is_small_and_short(self):
        w, viz, fb, snd, ob = crash("hurdle", 0)
        run_until_hit(w, viz, fb)
        peak = max(max(abs(x) for x in fb.shake_offset(i * 0.01)) for i in range(100))
        self.assertLessEqual(peak, 0.15)
        for _ in range(int(0.35 / DT)):
            fb.update(DT)
        self.assertEqual(fb.shake_offset(1.0), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
