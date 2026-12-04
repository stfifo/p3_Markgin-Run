"""P3: Obstacle Marathon (built on the Starter Pack town).

Run:  uv run marathon.py

Controls
  Left / Right   move sideways (hold to speed up, let go to slow down)
  Up             jump (tap = small hop, hold = high jump; also steerable in the air)
  Down           slide
  Space          start        Esc   quit        F12   screenshot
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
from camera import FollowCamera, rotate_y, scale, translate
from main import H, W, screenshot, setup_window
from physics import make_collider
from renderer import Renderer
from runner import Runner
from scene import ROOT, Instance, Scene, srgb_hex_to_linear


CULL = 100.0            # metres: farther objects are not drawn (the town has 860 props)
SHADOW_CULL = 36.0      # metres: only objects this close cast shadows (the shadow map is 48 m wide)


SLIDE_PITCH = math.radians(-80)    # lying back, feet first: the crouch clip alone barely lowers the body


def rotate_x(rad):
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], float)


class TiltedInstance(Instance):
    """An Instance that can also lean forward or backward (pitch), used for the slide."""
    pitch = 0.0

    def matrix(self):
        key = (*self.pos, self.heading, self.scale, self.pitch)
        if key != getattr(self, "_key", None):
            self._key = key
            self._matrix = (translate(*self.pos) @ rotate_y(self.heading)
                            @ rotate_x(self.pitch) @ scale(self.scale))
        return self._matrix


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
        self.runner.__class__ = TiltedInstance
        self.logic = Runner(set_clip=self._set_clip)    # movement rules, no OpenGL (runner.py)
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

    def _set_clip(self, name, fade=0.2, loop=True, speed=1.0):
        """Called by the movement logic: play an animation clip on the character."""
        anim = self.runner.animator
        anim.speed = speed
        anim.play(name, fade=fade, loop=loop)

    def start(self):
        if not self.running and not self.finished:
            self.running = True
            self.logic.start()

    @staticmethod
    def _camera_yaw_of(direction):
        return math.atan2(-direction[0], -direction[2])      # camera looks along `direction`

    def _camera_yaw(self):
        return self._camera_yaw_of(course.SEGMENTS[self.k].dir)

    # -- frame -------------------------------------------------------------
    def update(self, dt, keys):
        r, logic = self.runner, self.logic
        seg = course.SEGMENTS[self.k]
        if self.running:
            self.t += dt
            forward, sideways = logic.update(dt, left=keys[pygame.K_LEFT], right=keys[pygame.K_RIGHT],
                                             jump=keys[pygame.K_UP], down=keys[pygame.K_DOWN])
            r.pos += seg.dir * forward + seg.right * sideways
            f = float(np.dot(r.pos - seg.start, seg.dir))
            lat = float(np.dot(r.pos - seg.start, seg.right))
            clamped = max(-course.LATERAL_LIMIT, min(course.LATERAL_LIMIT, lat))
            if clamped != lat:
                logic.hit_side_wall()                                  # pressed against the lane edge
            r.pos[:] = seg.point(f, clamped)
            r.pos[1] = logic.y                                         # height above the road
            self.dist = max(self.dist, seg.s0 + f)
            if f >= seg.length:
                if self.k < len(course.SEGMENTS) - 1:
                    self.k += 1                                        # round the corner
                else:
                    self.running, self.finished = False, True
                    logic.finish()
        seg = course.SEGMENTS[self.k]
        r.heading = turn_toward(r.heading, heading_of(seg.dir), 10.0, dt)
        diff = (self._camera_yaw() - self.cam.yaw + math.pi) % (2 * math.pi) - math.pi
        self.cam.yaw += diff * (1 - math.exp(-4.0 * dt))               # the camera turns with the route
        target = SLIDE_PITCH if logic.state == Runner.SLIDE else 0.0
        r.pitch += (target - r.pitch) * (1 - math.exp(-18.0 * dt))     # lie back while sliding
        r.animator.update(dt)
        low = r.pos.copy()
        low[1] *= 0.4                                                  # the camera follows jumps only a little
        self.cam.follow(low, dt, height=1.2)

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
        game.start()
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
                    game.start()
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
