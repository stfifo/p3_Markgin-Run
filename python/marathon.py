"""P3: Obstacle Marathon (built on the Starter Pack).

Run:  uv run marathon.py

Controls
  Left / Right   move sideways          Space   start
  Esc            quit                   F12     screenshot
The runner moves forward by itself along the course (+X).
"""
import math
import os
import time

import OpenGL
OpenGL.ERROR_CHECKING = False
import numpy as np
import pygame

import course
from actors import heading_of
from boxmodel import BoxModel
from camera import FollowCamera
from main import H, W, screenshot, setup_window
from renderer import Renderer
from scene import ROOT, Instance, Scene, srgb_hex_to_linear


def box_instance(lo, hi, hex_color, name="box"):
    return Instance(BoxModel(lo, hi, srgb_hex_to_linear(hex_color), name))


class Game:
    def __init__(self):
        self.scene = scene = Scene(os.path.join(ROOT, "course.json"))
        self.renderer = Renderer(W, H)
        self.renderer.set_environment(scene.sun)

        self.runner = scene.make(scene.data["player"])
        self.runner.animator.play("sprint")
        self.runner.heading = heading_of(np.array([1.0, 0.0, 0.0]))
        if os.environ.get("CG_X"):                    # development: start somewhere else on the course
            self.runner.pos[0] = float(os.environ["CG_X"])

        self.obstacles = course.OBSTACLES
        self.things = []                              # everything that is drawn besides ground and runner
        for ob in self.obstacles:
            self.things.append(box_instance(ob.lo, ob.hi, ob.color, ob.kind))
            if ob.kind == "bar":                      # two posts hold the bar (decoration, no collision)
                for side in (-1, 1):
                    z0 = side * course.LANE_HALF
                    lo = [ob.x - 0.1, 0.0, min(z0, z0 + side * 0.2)]
                    hi = [ob.x + 0.1, ob.hi[1], max(z0, z0 + side * 0.2)]
                    self.things.append(box_instance(lo, hi, "#6c3483", "post"))
        # start line, section lines and finish line lie flat on the ground
        marks = [(course.START_X, "#ffffff"), (course.FINISH_X, "#ffffff")]
        marks += [(course.START_X + course.SECTION_LENGTH * k, "#f4d03f") for k in (1, 2)]
        for x, color in marks:
            self.things.append(box_instance([x - 0.25, 0.0, -course.LANE_HALF],
                                            [x + 0.25, 0.03, course.LANE_HALF], color, "line"))

        self.everything = [scene.ground, self.runner] + self.things
        for inst in self.everything:
            self.renderer.upload(inst.model)

        self.cam = FollowCamera(yaw=math.radians(scene.data["camera"]["yaw"]), pitch=0.30, dist=8.0)
        self.cam.target = self.runner.pos + (0, 1.2, 0)
        self.running = False
        self.t = 0.0                                  # race time (simulation seconds)

    # -- frame -------------------------------------------------------------
    def update(self, dt, keys):
        r = self.runner
        if self.running:
            self.t += dt
            side = (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT])   # +Z is the screen's right side
            r.pos[0] += course.RUN_SPEED * dt
            r.pos[2] = float(np.clip(r.pos[2] + side * 4.0 * dt, -course.LANE_HALF + 0.35,
                                     course.LANE_HALF - 0.35))
            if r.pos[0] >= course.FINISH_X:
                self.running = False
        r.animator.update(dt)
        self.cam.follow(r.pos, dt, height=1.2)

    def draw(self):
        view, proj = self.cam.view(), self.cam.proj(W / H)
        self.renderer.render(self.everything, view, proj, self.cam.eye, self.runner.pos)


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
            x = game.runner.pos[0]
            pygame.display.set_caption(f"Obstacle Marathon | {clock.get_fps():.0f} fps | "
                                       f"x {x:.0f} m | section {course.section_of(x) + 1}")
    pygame.quit()


if __name__ == "__main__":
    main()
