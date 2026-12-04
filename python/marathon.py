"""P3: Obstacle Marathon (built on the Starter Pack town).

Run:  uv run marathon.py

Controls
  Left / Right   move sideways (hold to speed up, let go to slow down)
  Up             jump (tap = small hop, hold = high jump; also steerable in the air)
  Down           slide
  Space          start, then pause / resume       Esc   quit        F12   screenshot
  A  show all obstacle boxes    S  screen shake on/off    D  mute    Z  route on the road on/off
  X  animation blend panel (1 / 2 / 3 = cross-fade 0.0 / 0.2 / 1.0 s)    C  restart
  A key that is switched on is shown at the bottom of the screen with a grey background.
The runner moves forward by itself along the winding course (see course.py).
"""
import json
import math
import os
import time

import OpenGL
OpenGL.ERROR_CHECKING = False
import numpy as np
import pygame
from OpenGL.GL import GL_TRIANGLES

import course
import npc
from actors import heading_of, turn_toward
from boxmodel import BoxModel
from camera import FollowCamera, look_at, rotate_y, scale, translate
from gltf import Animator
from main import H, W, screenshot, setup_window
from physics import make_collider
from renderer import Renderer
from animhud import BlendControl
from autopilot import Autopilot
from effects import PALETTE, Celebration
from feedback import Feedback
from hud import Hud, project
from runner import Runner
from sound import Sound
from trackviz import BAND_ALPHA, RAIL_ALPHA, SECTION_COLOR, Trail, track_shapes
from viz import CollisionViz
from world import MAX_HP, World
from scene import ROOT, Instance, Scene, srgb_hex_to_linear


CULL = 70.0             # metres: farther objects are not drawn (the town has 860 props); fog already hides most of them
TRACK_STEP = 4.0          # metres: the drawn piece of the route is rebuilt this often
BARKS = 4                # barks while a dog pack crosses
BARK_EVERY = 0.4         # s between two barks
NEAR_CROSSER = 45.0      # metres: crossers farther than this are neither moved nor drawn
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
        self.hud = Hud(W, H)
        self.sound = Sound()
        self.sound.start_music("bgm.wav", 0.3)               # 8-bit style loop made by tools/make_bgm.py
        self.viz = CollisionViz()
        self.fx = Celebration()                       # confetti and fireworks at the finish
        self.reward_fx = Celebration(seed=11)         # golden showers for the rewards in the middle of the run
        self.reward_msg, self.reward_t = "", 0.0
        self.orbit = 0.0                              # camera turns around the runner after the finish
        self.blend = BlendControl()

        self.runner = scene.make(scene.data["player"])
        self.runner.__class__ = TiltedInstance

        self.removed = [p for p in scene.props if blocks_lane(p)]       # cars parked in the lane
        scene_props = [p for p in scene.props if p not in self.removed]

        self.obstacles = course.OBSTACLES
        self.things = []                              # drawn besides town and runner
        self.walls = []                               # sliding walls: (obstacle, instance), moved every frame
        for ob in self.obstacles:
            if ob.kind == "wall":                     # the box is built around its centre and placed with the instance
                half = (ob.hi - ob.lo) / 2
                inst = Instance(BoxModel(-half, half, srgb_hex_to_linear(ob.color), "wall"))
                inst.pos[:] = ob.center
                self.walls.append((ob, inst))
                continue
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

        self.trail = Trail()                          # the route is drawn on the road (trackviz.py): band, rails, arrows, trail
        self.show_track = True                        # Z key
        self.paused = False                           # Space while running
        self.track_key, self.track_cache = None, {}
        # water stations: a worker beside the lane holds out a cup (the cup disappears when taken)
        self.cups, self.npcs = [], []
        for st in course.STATIONS:
            worker = scene.make({"model": "mini-characters/character-worker.glb", "pos": [0, 0, 0], "scale": 2.2})
            worker.pos[:] = st.npc_pos
            worker.heading = heading_of(st.npc_dir)
            worker.animator = Animator(worker.model, "holding-right")
            self.npcs.append(worker)
            self.cups.append(box_instance(st.lo, st.hi, "#3fa9f5", "cup"))
        self.station_things = self.npcs + self.cups + [inst for _, inst in self.walls]
        self.crossers = []                              # what crosses the lane (npc.py): runners, cars, dog packs
        for c in npc.build_crossers():                  # one list of drawn instances per crosser, same order as World.npcs
            if c.kind == "car":
                parts = [scene.make({"model": c.model, "pos": [0, 0, 0]})]
            elif c.kind == "dogs":
                parts = []
                for _ in npc.DogPack.DOGS:
                    dog = scene.make({"model": "cube-pets/animal-dog.glb", "pos": [0, 0, 0], "scale": 1.1})
                    dog.animator = Animator(dog.model, "run")
                    parts.append(dog)
            else:
                runner = scene.make({"model": "mini-characters/character-male-c.glb", "pos": [0, 0, 0], "scale": 2.2})
                runner.animator = Animator(runner.model, "sprint")
                parts = [runner]
            self.crossers.append(parts)
            self.station_things += parts

        scene.ground.pos[:] = (56.0, -0.02, 48.0)     # centre of the tiled town
        self.static = scene_props + self.things       # everything that never moves (culled by distance)
        for inst in [scene.ground, self.runner] + self.static + self.station_things:
            self.renderer.upload(inst.model)
        boxes = [inst.aabb() for inst in self.static]
        self.centers = np.array([((lo + hi) / 2)[[0, 2]] for lo, hi in boxes])

        self.cam = FollowCamera(yaw=0.0, pitch=0.30, dist=8.0)
        self.autopilot = None                         # an Autopilot plays by itself (fps test)
        self.start_s = float(os.environ.get("CG_S", 0.0))   # development: start further along the course
        self.shake_on = True
        self.reset()

    def reset(self):
        """A new run (C key). Keeps the S setting."""
        self.world = World(self.start_s, set_clip=self._set_clip)
        self.set_paused(False)
        self.feedback = Feedback(self.world, self.sound)
        self.feedback.shake_on = self.shake_on
        self.world.on_hit.append(self.viz.on_hit)
        self.world.on_heal.append(self.on_heal)
        self.world.on_reward.append(self.on_reward)
        self.world.on_state.append(self.on_state)
        self.crossing = [False] * len(self.world.npcs)      # which crossers have already started (for their sound)
        self.barks = [0] * len(self.world.npcs)             # barks a dog pack has made, and the time of the next one
        self.bark_at = [0.0] * len(self.world.npcs)
        self.fx.clear()
        self.reward_fx.clear()
        self.reward_msg, self.reward_t = "", 0.0
        self.orbit = 0.0
        self.world.runner.on_jump.append(lambda r: self.sound.play("throw", self.runner.pos, 0.6))
        self.world.runner.on_land.append(lambda r: self.sound.play("bounce", self.runner.pos, 0.5))
        self.step_t = 0.0
        self.viz.active = None
        self.trail.clear()
        self.runner.pos[:] = self.world.pos
        self.runner.heading = heading_of(self.world.segment.dir)
        self.runner.pitch = 0.0
        self.cam.yaw = self._camera_yaw()
        self.cam.target = self.runner.pos + (0, 1.2, 0)
        self.t = 0.0

    def _set_clip(self, name, fade=0.2, loop=True, speed=1.0):
        """Called by the movement logic: play an animation clip on the character."""
        anim = self.runner.animator
        anim.speed = speed
        anim.play(name, fade=self.blend.fade_for(fade), loop=loop)

    def on_state(self, status):
        if status == World.FINISHED:                  # the finish line: fanfare, confetti, fireworks, camera turn
            self.sound.play("finish")
            self.fx.start(self.world.pos)

    def on_reward(self, e):
        """A reward in the middle of the run: a golden shower that travels with the runner, a chime and a banner."""
        w = self.world
        drift = w.segment.dir * w.runner.forward_speed
        if e["reward"] == "section":
            self.reward_fx.burst(w.pos, 110, drift, ring=True)
            self.reward_msg = f"구간 {e['section'] + 1} 돌파!"
        else:
            self.reward_fx.burst(w.pos, 50 + 10 * (e["count"] // 5), drift, ring=e["count"] % 10 == 0)
            self.reward_msg = f"연속 {e['count']}개 통과!"
        self.reward_t = 1.6
        self.sound.play("reward")

    def on_heal(self, e):
        self.feedback.message, self.feedback.message_t = "체력 회복!", 1.2
        self.sound.play("select")

    def start(self):
        if self.world.status == World.READY:
            self.world.start()
            self.sound.play("select")
        elif self.world.status in (World.FINISHED, World.OVER):
            self.reset()

    def set_paused(self, paused):
        self.paused = paused
        self.sound.pause(paused)

    def space(self):
        """Space: start, pause or resume while running, restart after the end."""
        if self.world.status == World.RUN:
            self.set_paused(not self.paused)
            if not self.paused:
                self.sound.play("select")
        else:
            self.start()

    @staticmethod
    def _camera_yaw_of(direction):
        return math.atan2(-direction[0], -direction[2])      # camera looks along `direction`

    def _camera_yaw(self):
        return self._camera_yaw_of(self.world.segment.dir)

    # -- frame -------------------------------------------------------------
    def update(self, dt, keys):
        w, r = self.world, self.runner
        if self.paused:                               # everything stands still: world, animations, effects, timers
            return
        if self.autopilot:
            w.update(dt, **self.autopilot.keys(w))
        else:
            w.update(dt, left=keys[pygame.K_LEFT], right=keys[pygame.K_RIGHT],
                     jump=keys[pygame.K_UP], down=keys[pygame.K_DOWN])
        self.t += dt
        if w.status == World.RUN and w.runner.state == Runner.RUN:      # footsteps: two per stride
            self.step_t += dt * w.runner.forward_speed / 5.0
            if self.step_t >= 0.25:
                self.step_t = 0.0
                self.sound.play("step_hard", w.pos, 0.8)
        if w.status == World.RUN:
            self.trail.add(w.pos)
        r.pos[:] = w.pos
        r.pos[1] = w.runner.y                                          # height above the road
        r.heading = turn_toward(r.heading, heading_of(w.segment.dir), 10.0, dt)
        if w.status == World.FINISHED:
            self.orbit += 0.45 * dt                                      # a slow victory turn around the runner
        self.fx.update(dt, self.cam.forward_xz())
        self.reward_fx.update(dt)
        self.reward_t = max(0.0, self.reward_t - dt)
        diff = (self._camera_yaw() + self.orbit - self.cam.yaw + math.pi) % (2 * math.pi) - math.pi
        self.cam.yaw += diff * (1 - math.exp(-4.0 * dt))               # the camera turns with the route
        target = SLIDE_PITCH if w.runner.state == Runner.SLIDE else 0.0
        r.pitch += (target - r.pitch) * (1 - math.exp(-18.0 * dt))     # lie back while sliding
        r.animator.update(dt)
        for n in self.npcs:
            n.animator.update(dt)
        for ob, inst in self.walls:                                    # the sliding walls follow the world
            inst.pos[:] = ob.center
        for i, (parts, n) in enumerate(zip(self.crossers, w.npcs)):    # the crossers: runners, cars, dogs
            if n.active and not self.crossing[i]:                      # it sets off: a bark or a horn
                self.crossing[i] = True
                if n.kind != "dogs":
                    self.sound.play({"car": "horn"}.get(n.kind, "move"), n.position)
            if n.kind == "dogs" and n.active and not n.done and self.barks[i] < BARKS and w.t >= self.bark_at[i]:
                self.barks[i] += 1                                     # a pack keeps barking while it crosses
                self.bark_at[i] = w.t + BARK_EVERY
                self.sound.play("bark", n.position)
            if abs(n.s - w.dist) > NEAR_CROSSER:
                continue
            heading = heading_of(n.direction)
            if n.kind == "dogs":
                seg = n.segment
                for dog, (fo, ao) in zip(parts, npc.DogPack.DOGS):
                    dog.pos[:] = seg.point(n.forward + fo, n.lat + ao)
                    dog.heading = heading
                    dog.animator.speed = 1.6 if n.active else 0.0
                    dog.animator.update(dt)
            else:
                inst = parts[0]
                inst.pos[:] = n.position
                inst.heading = heading
                if inst.animator is not None:
                    inst.animator.speed = 1.0 if n.active else 0.0
                    inst.animator.update(dt)
        if self.blend.visible:
            self.blend.record(self.t, r.animator)
        low = r.pos.copy()
        low[1] *= 0.4                                                  # the camera follows jumps only a little
        self.cam.follow(low, dt, height=1.2)
        self.viz.update(dt)
        self.feedback.update(dt)
        c = math.cos(self.cam.yaw), -math.sin(self.cam.yaw)
        self.sound.listener(self.cam.eye, (c[0], 0.0, c[1]))

    def view(self):
        """Camera view with the (optional) hit shake: the camera slides sideways and up and down."""
        dx, dy = self.feedback.shake_offset(self.t)
        if dx == 0.0 and dy == 0.0:
            return self.cam.view()
        c = math.cos(self.cam.yaw), -math.sin(self.cam.yaw)
        off = np.array([c[0] * dx, dy, c[1] * dx])
        return look_at(self.cam.eye + off, self.cam.target + off)

    def draw(self):
        view, proj = self.view(), self.cam.proj(W / H)
        w = self.world
        d = np.linalg.norm(self.centers - self.runner.pos[[0, 2]], axis=1)
        mover = [self.runner]
        cups = [c for i, c in enumerate(self.cups) if i not in w.taken]
        crossing = [inst for parts, n in zip(self.crossers, w.npcs)
                    if not n.done and abs(n.s - w.dist) <= NEAR_CROSSER for inst in parts]
        walls = [inst for ob, inst in self.walls if abs(ob.s - w.dist) <= CULL]
        visible = [self.scene.ground] + mover + self.npcs + crossing + cups + walls + [inst for inst, x in zip(self.static, d) if x < CULL]
        casters = mover + crossing + [inst for ob, inst in self.walls if abs(ob.s - w.dist) <= SHADOW_CULL] + [inst for inst, x in zip(self.static, d) if x < SHADOW_CULL]
        self.renderer.render(visible, view, proj, self.cam.eye, self.runner.pos, shadow_instances=casters)
        if self.show_track:
            self.draw_track(view, proj)
        right = np.array([math.cos(self.cam.yaw), 0.0, -math.sin(self.cam.yaw)])
        for fx in (self.fx, self.reward_fx):
            if fx.active:
                for c, tris in fx.billboards(right, np.array([0.0, 1.0, 0.0])).items():
                    self.renderer.draw_shapes(tris, GL_TRIANGLES, view, proj, PALETTE[c], depth=True)
        self.viz.draw(self.renderer, view, proj, [(ob.lo, ob.hi) for ob in self.obstacles], w.player_box(), w.margin)
        self.draw_hud(view, proj)

    def draw_track(self, view, proj):
        """The route on the road: translucent band, rails, chevrons, the corner arrow and the runner's trail."""
        r = self.renderer
        key = int(self.world.dist // TRACK_STEP)                    # the road does not change: rebuild every few metres
        if key != self.track_key:
            self.track_key, self.track_cache = key, track_shapes(key * TRACK_STEP)
        shapes = self.track_cache
        for sec in range(3):
            if f"band{sec}" in shapes:
                r.draw_shapes(shapes[f"band{sec}"], GL_TRIANGLES, view, proj, SECTION_COLOR[sec], depth=True, alpha=BAND_ALPHA)
            if f"rail{sec}" in shapes:
                r.draw_shapes(shapes[f"rail{sec}"], GL_TRIANGLES, view, proj, SECTION_COLOR[sec], depth=True, alpha=RAIL_ALPHA)
        if "chevron" in shapes:
            r.draw_shapes(shapes["chevron"], GL_TRIANGLES, view, proj, (1.0, 1.0, 1.0), depth=True, alpha=0.65)
        if "arrow" in shapes:
            r.draw_shapes(shapes["arrow"], GL_TRIANGLES, view, proj, (1.0, 0.82, 0.2), depth=True, alpha=0.9)
        old, new = self.trail.triangles(self.world.pos)
        r.draw_shapes(old, GL_TRIANGLES, view, proj, (0.4, 1.0, 0.9), depth=True, alpha=0.35)
        r.draw_shapes(new, GL_TRIANGLES, view, proj, (0.4, 1.0, 0.9), depth=True, alpha=0.8)

    def draw_hud(self, view, proj):
        h, w = self.hud, self.world
        h.begin()
        h.hearts(w.hp, MAX_HP, 24, 20)
        sec = w.section
        h.text(f"구간 {sec + 1} / 3   충돌 margin {w.margin:.2f} m", W / 2, 18, 24, (1, 1, 1, 1), "center")
        seg = w.segment
        left = seg.length - float(np.dot(w.pos - seg.start, seg.dir))
        turn = course.turn_at(w.k)
        corner = "결승까지 %.0f m" % max(0.0, course.LENGTH - w.dist) if turn is None else \
            "다음 코너 %s %s  %.0f m" % ("→" if turn > 0 else "←", "오른쪽" if turn > 0 else "왼쪽", max(0.0, left))
        h.text(corner, W / 2, 66, 20, (1, 0.95, 0.6, 1), "center")
        bar_w, bx, by = 360, W / 2 - 180, 52
        h.rect(bx, by, bar_w, 8, (0, 0, 0, 0.45))
        h.rect(bx, by, bar_w * min(1.0, w.dist / course.LENGTH), 8, (0.95, 0.77, 0.25, 1))
        for k in (1, 2):
            h.rect(bx + bar_w * k / 3 - 1, by - 3, 2, 14, (1, 1, 1, 0.9))
        h.text(f"{w.t:5.1f} 초", W - 24, 18, 26, (1, 1, 1, 1), "right")
        h.text(f"{min(w.dist, course.LENGTH):.0f} / {course.LENGTH:.0f} m", W - 24, 50, 20, (1, 1, 1, 0.85), "right")
        if self.feedback.hit_flash > 0:
            h.rect(0, 0, W, H, (1, 0.1, 0.1, 0.35 * self.feedback.hit_flash / 0.25))
        if w.streak >= 2:                                                  # passed in a row without touching
            h.text(f"연속 {w.streak}개 통과", 24, 50, 22, (1, 0.85, 0.3, 1))
        if self.reward_t > 0:                                              # reward banner: pops in, then fades
            k = self.reward_t / 1.6
            size = 44 + int(16 * max(0.0, (k - 0.8) / 0.2))
            h.text(self.reward_msg, W / 2, H * 0.27, size, (1, 0.87, 0.25, min(1.0, k * 3)), "center")
        if self.feedback.message_t > 0:
            h.text(self.feedback.message, W / 2, H * 0.2, 40, (1, 0.35, 0.3, min(1.0, self.feedback.message_t * 3)), "center")
        label = self.viz.label()
        if label:
            p = project(self.viz.label_anchor(w.player_box()) + (0, 0.25, 0), view, proj, W, H)
            if p:
                h.text(label, p[0], p[1] - 30, 22, (1, 0.3, 0.3, 1), "center")
        if w.status == World.READY:
            h.rect(0, H * 0.28, W, 150, (0, 0, 0, 0.45))
            h.text("Margin Run", W / 2, H * 0.30, 56, (1, 1, 1, 1), "center")
            h.text("Space: 시작     ← → : 피하기     ↑ : 점프 (꾹 누르면 높게)     ↓ : 슬라이드 (누르는 동안)", W / 2, H * 0.30 + 84, 24,
                   (1, 1, 1, 1), "center")
        elif w.status == World.OVER:
            h.rect(0, H * 0.33, W, 130, (0, 0, 0, 0.55))
            h.text("게임 오버", W / 2, H * 0.35, 56, (1, 0.4, 0.35, 1), "center")
            h.text(f"{w.dist:.0f} m 지점   C 또는 Space: 다시 시작", W / 2, H * 0.35 + 72, 24, (1, 1, 1, 1), "center")
        elif w.status == World.FINISHED:
            h.rect(0, H * 0.33, W, 150, (0, 0, 0, 0.55))
            hue = ((self.fx.t or 0.0) * 0.8) % 1.0                     # the title cycles through the rainbow
            r, g, b = (abs((hue * 6 + k) % 6 - 3) - 1 for k in (3, 2, 4))
            h.text("결승!", W / 2, H * 0.35, 64, (min(1, max(0, r)) * 0.6 + 0.4, min(1, max(0, g)) * 0.6 + 0.4,
                                                    min(1, max(0, b)) * 0.6 + 0.4, 1), "center")
            if self.fx.t is not None and self.fx.t < 0.5:                # a white flash at the line
                h.rect(0, 0, W, H, (1, 1, 1, 0.6 * (1 - self.fx.t / 0.5)))
            h.text(f"기록 {w.t:.1f} 초   남은 HP {w.hp // 2} / {MAX_HP // 2}   충돌 {w.hits}회", W / 2, H * 0.35 + 72, 26,
                   (1, 1, 1, 1), "center")
            h.text("C 또는 Space: 다시 시작", W / 2, H * 0.35 + 108, 20, (1, 1, 1, 0.8), "center")
        if self.blend.visible:
            self.blend.draw(h, self.runner.animator, W - 360, 100)
        if self.paused:
            h.rect(0, 0, W, H, (0, 0, 0, 0.35))
            h.rect(0, H * 0.40, W, 110, (0, 0, 0, 0.6))
            h.text("일시정지", W / 2, H * 0.42, 52, (1, 1, 1, 1), "center")
            h.text("Space: 계속     C: 다시 시작", W / 2, H * 0.42 + 70, 22, (1, 1, 1, 0.85), "center")
        self.draw_key_chips(h)
        h.end()

    def draw_key_chips(self, h):
        """The keys along the bottom edge. A key that is switched on has a grey background and white text,
        one that is off has plain, dimmer text."""
        x, y, size, pad, gap = 24, H - 44, 18, 9, 10
        for key, label, on in key_chips(self):
            text = f"{key}  {label}"
            width = h.text_size(text, size)[0] + 2 * pad
            if on:
                h.rect(x, y - 4, width, size + 14, CHIP_ON)
            h.text(text, x + pad, y, size, (1, 1, 1, 1.0 if on else 0.6), shadow=not on)
            x += width + gap

    def write_log(self, path):
        """The event log (hits, state changes, feedback) as JSON lines."""
        def plain(v):
            if isinstance(v, np.ndarray):
                return [round(float(x), 4) for x in v]
            if isinstance(v, tuple):
                return [plain(x) for x in v]
            return round(v, 4) if isinstance(v, float) else v
        with open(path, "w", encoding="utf-8") as f:
            for e in self.world.events:
                f.write(json.dumps({k: plain(v) for k, v in e.items()}, ensure_ascii=False) + "\n")
            for t, kind in self.feedback.log:
                f.write(json.dumps({"t": round(t, 4), "type": "feedback", "kind": kind}) + "\n")


# Keys are matched by their position on the keyboard (scancode), not by the letter they type:
# with a Korean input method on, pressing B sends the letter "ㅠ" (key 12640) but the same scancode.
KEY_BY_SCANCODE = {
    pygame.KSCAN_SPACE: pygame.K_SPACE, pygame.KSCAN_A: pygame.K_a, pygame.KSCAN_S: pygame.K_s,
    pygame.KSCAN_D: pygame.K_d, pygame.KSCAN_Z: pygame.K_z, pygame.KSCAN_X: pygame.K_x, pygame.KSCAN_C: pygame.K_c,
    pygame.KSCAN_0: pygame.K_0, pygame.KSCAN_1: pygame.K_1, pygame.KSCAN_2: pygame.K_2,
    pygame.KSCAN_3: pygame.K_3, pygame.KSCAN_ESCAPE: pygame.K_ESCAPE, pygame.KSCAN_F12: pygame.K_F12,
}


def game_key(key, scancode):
    """The pygame.K_* of a key press: from its position on the keyboard, else from its letter."""
    return KEY_BY_SCANCODE.get(scancode, key)


CHIP_ON = (0.42, 0.42, 0.42, 0.92)      # background of a key that is switched on (the text is white)


def key_chips(game):
    """(key, label, switched on) for the keys shown at the bottom of the screen."""
    status = game.world.status
    space = "시작" if status == World.READY else "일시정지" if status == World.RUN and not game.paused else \
        "계속" if game.paused else "다시 시작"
    return [("Space", space, game.paused),
            ("A", "충돌 박스", game.viz.show_all),
            ("S", "화면 흔들림", game.feedback.shake_on),
            ("D", "음소거", game.sound.muted),
            ("Z", "경로 표시", game.show_track),
            ("X", "애니메이션 블렌딩", game.blend.visible),
            ("C", "다시 시작", False)]


def handle_key(game, key):
    """One key press of the game (use game_key() to get `key`). True if it was a game key."""
    if key == pygame.K_SPACE:
        game.space()
    elif key == pygame.K_c:
        game.reset()
    elif key == pygame.K_a:
        game.viz.show_all = not game.viz.show_all
    elif key == pygame.K_s:
        game.feedback.toggle_shake()
        game.shake_on = game.feedback.shake_on
    elif key == pygame.K_z:
        game.show_track = not game.show_track
    elif key == pygame.K_x:
        game.blend.toggle()
    elif key in (pygame.K_0, pygame.K_1, pygame.K_2, pygame.K_3):
        game.blend.set_option(key - pygame.K_0)
    elif key == pygame.K_d:
        game.sound.toggle_mute()
    else:
        return False
    return True


GAME_KEYS = (pygame.K_SPACE, pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_z, pygame.K_x, pygame.K_c,
             pygame.K_0, pygame.K_1, pygame.K_2, pygame.K_3)


def main():
    setup_window()
    pygame.key.stop_text_input()          # no text input: a Korean (or other) input method must not swallow the letter keys
    game = Game()
    shot = os.environ.get("CG_SHOT")
    shot_sec = float(os.environ.get("CG_SHOT_SEC", "1.0"))
    game.viz.show_all = bool(os.environ.get("CG_BOXES"))       # A key from the start
    game.blend.visible = bool(os.environ.get("CG_PANEL"))      # X key from the start
    if os.environ.get("CG_AUTO"):                 # the autopilot plays (CG_MISTAKE=wall,bar makes it fail those kinds)
        game.autopilot = Autopilot(mistakes=[m for m in os.environ.get("CG_MISTAKE", "").split(",") if m])
    fixed_step = bool(shot)
    if shot or os.environ.get("CG_START"):
        game.start()
    clock = pygame.time.Clock()
    sim_t, fps_t = 0.0, 0.0
    keylog = bool(os.environ.get("CG_KEYLOG"))
    print(__doc__)
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        if fixed_step:
            dt = 1 / 60                           # fixed step: repeatable screenshots
        sim_t += dt
        game.sound.time = sim_t
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and game_key(e.key, e.scancode) == pygame.K_ESCAPE):
                running = False
            elif e.type == pygame.KEYDOWN:
                if keylog:                            # CG_KEYLOG=1: what does the keyboard send? (input method check)
                    print(f"KEYDOWN key={e.key} name={pygame.key.name(e.key)!r} unicode={e.unicode!r} scancode={e.scancode}"
                          f"  -> {'game key' if game_key(e.key, e.scancode) in GAME_KEYS else 'not a game key'}")
                key = game_key(e.key, e.scancode)
                if handle_key(game, key):
                    pass
                elif key == pygame.K_F12:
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
            pygame.display.set_caption(f"Obstacle Marathon | {clock.get_fps():.0f} fps")
    if os.environ.get("CG_LOG"):
        game.write_log(os.environ["CG_LOG"])
    pygame.quit()


if __name__ == "__main__":
    main()
