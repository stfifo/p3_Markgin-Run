"""P3: Obstacle Marathon (built on the Starter Pack town).

Run:  uv run marathon.py

Controls
  Left / Right   move sideways          Space   start
  Esc            quit                   F12     screenshot
The runner moves forward by itself along the winding course (see course.py).
"""
import math
import os
import time

import OpenGL
OpenGL.ERROR_CHECKING = False
import numpy as np
import pygame

import course
from actors import heading_of, turn_toward
from boxmodel import BoxModel
from camera import FollowCamera
from main import H, W, screenshot, setup_window
from physics import make_collider
from renderer import Renderer
from scene import ROOT, Instance, Scene, srgb_hex_to_linear


CULL = 100.0            # metres: farther objects are not drawn (the town has 860 props)
SHADOW_CULL = 36.0      # metres: only objects this close cast shadows (the shadow map is 48 m wide)


def box_instance(lo, hi, hex_color, name="box"):
    return Instance(BoxModel(lo, hi, srgb_hex_to_linear(hex_color), name))


def blocks_lane(prop):
    """True for props (parked cars...) that stand inside the running lane. Thin poles
    (street lights, signs) stand beside the lane and stay."""
    c = make_collider(prop.name, *prop.aabb(), prop.pos)
    if c is None or (c[0] == "circle" and c[2] <= 0.2):
        return False
    for seg in course.SEGMENTS:
        end = seg.point(seg.length)
        lo = np.minimum(seg.start, end)[[0, 2]] - course.LANE_HALF * np.abs(seg.right)[[0, 2]]
        hi = np.maximum(seg.start, end)[[0, 2]] + course.LANE_HALF * np.abs(seg.right)[[0, 2]]
        if c[0] == "box":
            if not (c[2][0] < lo[0] or c[1][0] > hi[0] or c[2][1] < lo[1] or c[1][1] > hi[1]):
                return True
        elif np.hypot(*(c[1] - np.clip(c[1], lo, hi))) < c[2]:
            return True
    return False


class Game:
    def __init__(self):
        self.scene = scene = Scene(os.path.join(ROOT, "town.json"))   # Starter Pack town tiled 2 x 2
        self.renderer = Renderer(W, H)
        self.renderer.set_environment(scene.sun)

        self.runner = scene.make(scene.data["player"])
        self.runner.animator.play("sprint")
        self.k = 0                                    # index of the segment the runner is on
        self.dist = 0.0                               # distance run along the route (m)
        start = float(os.environ.get("CG_S", 0.0))    # development: start further along the course
        self.k, forward = course.locate(start)
        self.runner.pos[:] = course.SEGMENTS[self.k].point(forward)
        self.dist = start
        self.runner.heading = heading_of(course.SEGMENTS[self.k].dir)

        self.removed = [p for p in scene.props if blocks_lane(p)]       # cars parked in the lane
        scene_props = [p for p in scene.props if p not in self.removed]

        self.obstacles = course.OBSTACLES
        self.things = []                              # drawn besides town and runner
        for ob in self.obstacles:
            self.things.append(box_instance(ob.lo, ob.hi, ob.color, ob.kind))
            if ob.kind == "bar":                      # two posts hold the bar (decoration, no collision)
                seg_i, fwd = course.locate(ob.s)
                for side in (-1, 1):
                    lo, hi = course.oriented_box(course.SEGMENTS[seg_i], fwd,
                                                 side * (course.LANE_HALF + 0.1), 0.2, 0.1, 0.0, ob.hi[1])
                    self.things.append(box_instance(lo, hi, "#6c3483", "post"))
        # start, section and finish lines lie flat on the road
        marks = [(0.0, "#ffffff"), (course.LENGTH, "#ffffff")]
        marks += [(course.SECTION_LENGTH * k, "#f4d03f") for k in (1, 2)]
        for s, color in marks:
            seg_i, fwd = course.locate(min(s, course.LENGTH - 0.01))
            lo, hi = course.oriented_box(course.SEGMENTS[seg_i], fwd, 0.0, 0.5, course.LANE_HALF, 0.0, 0.03)
            self.things.append(box_instance(lo, hi, color, "line"))

        scene.ground.pos[:] = (56.0, -0.02, 48.0)     # centre of the tiled town
        self.static = scene_props + self.things       # everything that never moves (culled by distance)
        for inst in [scene.ground, self.runner] + self.static:
            self.renderer.upload(inst.model)
        boxes = [inst.aabb() for inst in self.static]
        self.centers = np.array([((lo + hi) / 2)[[0, 2]] for lo, hi in boxes])

        self.cam = FollowCamera(yaw=self._camera_yaw(), pitch=0.30, dist=8.0)
        self.cam.target = self.runner.pos + (0, 1.2, 0)
        self.running = False
        self.finished = False
        self.t = 0.0                                  # race time (simulation seconds)

    @staticmethod
    def _camera_yaw_of(direction):
        return math.atan2(-direction[0], -direction[2])      # camera looks along `direction`

    def _camera_yaw(self):
        return self._camera_yaw_of(course.SEGMENTS[self.k].dir)

    # -- frame -------------------------------------------------------------
    def update(self, dt, keys):
        r = self.runner
        seg = course.SEGMENTS[self.k]
        if self.running:
            self.t += dt
            side = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]          # to the runner's right
            r.pos += seg.dir * course.RUN_SPEED * dt + seg.right * (side * 4.0 * dt)
            f = float(np.dot(r.pos - seg.start, seg.dir))
            lat = float(np.dot(r.pos - seg.start, seg.right))
            lat = max(-course.LATERAL_LIMIT, min(course.LATERAL_LIMIT, lat))
            r.pos[:] = seg.point(f, lat)
            self.dist = max(self.dist, seg.s0 + f)
            if f >= seg.length:
                if self.k < len(course.SEGMENTS) - 1:
                    self.k += 1                                        # round the corner
                else:
                    self.running, self.finished = False, True
        seg = course.SEGMENTS[self.k]
        r.heading = turn_toward(r.heading, heading_of(seg.dir), 10.0, dt)
        diff = (self._camera_yaw() - self.cam.yaw + math.pi) % (2 * math.pi) - math.pi
        self.cam.yaw += diff * (1 - math.exp(-4.0 * dt))               # the camera turns with the route
        r.animator.update(dt)
        self.cam.follow(r.pos, dt, height=1.2)

    def draw(self):
        view, proj = self.cam.view(), self.cam.proj(W / H)
        d = np.linalg.norm(self.centers - self.runner.pos[[0, 2]], axis=1)
        visible = [self.scene.ground, self.runner] + [inst for inst, x in zip(self.static, d) if x < CULL]
        casters = [self.runner] + [inst for inst, x in zip(self.static, d) if x < SHADOW_CULL]
        self.renderer.render(visible, view, proj, self.cam.eye, self.runner.pos, shadow_instances=casters)


def main():
    setup_window()
    game = Game()
    shot = os.environ.get("CG_SHOT")
    shot_sec = float(os.environ.get("CG_SHOT_SEC", "1.0"))
    if shot or os.environ.get("CG_START"):
        game.running = True
    clock = pygame.time.Clock()
    sim_t, fps_t = 0.0, 0.0
    print(__doc__)
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        if shot:
            dt = 1 / 60                               # fixed step: repeatable screenshots
        sim_t += dt
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    game.running = True
                elif e.key == pygame.K_F12:
                    screenshot(f"shot_{time.strftime('%H%M%S')}.png")
        game.update(dt, pygame.key.get_pressed())
        game.draw()
        if shot and sim_t >= shot_sec:
            screenshot(shot)
            running = False
        pygame.display.flip()
        fps_t += dt
        if fps_t > 0.5:
            fps_t = 0
            pygame.display.set_caption(f"Obstacle Marathon | {clock.get_fps():.0f} fps | "
                                       f"{game.dist:.0f}/{course.LENGTH:.0f} m | "
                                       f"section {course.section_of(game.dist) + 1}")
    pygame.quit()


if __name__ == "__main__":
    main()
