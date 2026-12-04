"""The visible route: band, rails, chevrons, corner arrows and the trail."""
import unittest

import numpy as np

import course
import trackviz
from trackviz import Trail, track_shapes


def inside(tris, p):
    """True if the ground point p = (x, z) is inside one of the (flat) triangles."""
    t = np.asarray(tris).reshape(-1, 3, 3)[:, :, [0, 2]]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    u = ((b[:, 1] - c[:, 1]) * (p[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (p[1] - c[:, 1])) / d
    v = ((c[:, 1] - a[:, 1]) * (p[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (p[1] - c[:, 1])) / d
    return bool(np.any((u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)))


def route_point(s, lateral=0.0):
    k, f = course.locate(s)
    p = course.SEGMENTS[k].point(f, lateral)
    return p[0], p[2]


class Track(unittest.TestCase):
    def test_band_lies_under_the_runner_and_covers_the_whole_lane_width(self):
        for s in (5.0, 60.0, 100.0, 200.0, 400.0, 530.0):
            shapes = track_shapes(s)
            band = np.concatenate([v for k, v in shapes.items() if k.startswith("band")])
            for lat in (-2.9, 0.0, 2.9):
                self.assertTrue(inside(band, route_point(s, lat)), (s, lat))

    def test_band_follows_the_corner_without_a_hole(self):
        for corner in course.CORNERS:
            shapes = track_shapes(corner - 20.0)
            band = np.concatenate([v for k, v in shapes.items() if k.startswith("band")])
            k = course.locate(corner - 0.01)[0]
            wp = course.SEGMENTS[k + 1].start
            for dx, dz in ((0, 0), (2.5, 2.5), (-2.5, 2.5), (2.5, -2.5), (-2.5, -2.5)):      # the square round the turning point
                self.assertTrue(inside(band, (wp[0] + dx, wp[2] + dz)), (corner, dx, dz))

    def test_section_colours_change_at_the_section_border(self):
        shapes = track_shapes(course.SECTION_LENGTH - 5.0)
        self.assertTrue(inside(shapes["band0"], route_point(course.SECTION_LENGTH - 8.0)))
        self.assertTrue(inside(shapes["band1"], route_point(course.SECTION_LENGTH + 8.0)))
        self.assertFalse(inside(shapes["band1"], route_point(course.SECTION_LENGTH - 8.0)))

    def test_only_a_window_of_the_route_is_made(self):
        shapes = track_shapes(300.0)
        everything = np.concatenate(list(shapes.values()))
        self.assertLess(len(everything), 3000)
        far = route_point(100.0)
        self.assertFalse(any(inside(v, far) for v in shapes.values()))

    def test_chevrons_point_forward_and_arrows_mark_the_turn(self):
        s = course.CORNERS[0] - 20.0
        shapes = track_shapes(s)
        self.assertGreaterEqual(len(shapes["chevron"]) // 12, 3)
        k = course.locate(s)[0]
        arrow = shapes["arrow"]
        turn = course.turn_at(k)
        end = course.SEGMENTS[k].length
        tip = route_point(course.SEGMENTS[k].s0 + end - 4.5 - 0.0, turn * (2.2 + 0.5))
        self.assertTrue(inside(arrow, tip))                          # the head is on the side it turns to
        self.assertFalse(inside(arrow, route_point(course.SEGMENTS[k].s0 + end - 4.5, -turn * 1.5)))

    def test_rails_run_along_both_edges(self):
        shapes = track_shapes(40.0)
        rail = shapes["rail0"]
        self.assertTrue(inside(rail, route_point(45.0, 2.7)) and inside(rail, route_point(45.0, -2.7)))
        self.assertFalse(inside(rail, route_point(45.0, 0.0)))


class TrailTest(unittest.TestCase):
    def test_trail_records_every_half_metre_and_forgets_old_points(self):
        t = Trail()
        for i in range(2000):
            t.add(np.array([i * 0.1, 0.0, 0.0]))
        self.assertLessEqual(len(t.points), Trail.KEEP)
        self.assertAlmostEqual(float(np.linalg.norm(t.points[-1] - t.points[-2])), 0.5, places=3)

    def test_trail_strip_runs_through_the_points(self):
        t = Trail()
        for i in range(40):
            t.add(np.array([i * 0.5, 0.0, 3.0]))
        old, new = t.triangles(head=np.array([20.0, 0.0, 3.0]))
        both = np.concatenate([old, new])
        self.assertTrue(inside(both, (10.0, 3.0)) and not inside(both, (10.0, 3.5)))
        self.assertGreater(len(old), 0)
        t.clear()
        self.assertEqual(len(t.triangles()[0]) + len(t.triangles()[1]), 0)


if __name__ == "__main__":
    unittest.main()
