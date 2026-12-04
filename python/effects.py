"""Finish-line celebration: confetti and fireworks made of small camera-facing quads.

No OpenGL here: update() moves the particles and billboards() returns triangles grouped by
colour, which the game draws with Renderer.draw_shapes. Fixed random seed, so a run
looks the same every time.
"""
import math

import numpy as np

PALETTE = ((1.0, 0.25, 0.3), (1.0, 0.8, 0.15), (0.3, 0.9, 0.4), (0.25, 0.7, 1.0),
           (0.8, 0.4, 1.0), (1.0, 0.55, 0.15), (1.0, 1.0, 1.0), (1.0, 0.45, 0.75))
GOLD = (1, 6, 5)                # palette indices used by the reward shower: yellow, white, orange
CONFETTI_COUNT = 260
CONFETTI_LIFE = 4.5             # s
FIREWORK_TIMES = (0.3, 0.8, 1.3, 1.8, 2.4, 3.0)      # s after the finish: one burst each
SPARKS = 45
SPARK_LIFE = 1.3
GRAVITY = 6.0


class Celebration:
    def __init__(self, seed=7):
        self.rng = np.random.default_rng(seed)
        self.clear()

    def clear(self):
        self.t = None                      # None: not started
        self.pos = np.zeros((0, 3))
        self.vel = np.zeros((0, 3))
        self.color = np.zeros(0, int)
        self.size = np.zeros(0)
        self.phase = np.zeros(0)
        self.age = np.zeros(0)
        self.life = np.zeros(0)
        self.drag = np.zeros(0)
        self.pending = list(FIREWORK_TIMES)
        self.center = np.zeros(3)

    @property
    def active(self):
        return self.t is not None and (len(self.pos) > 0 or bool(self.pending))

    @property
    def count(self):
        return len(self.pos)

    def _add(self, pos, vel, color, size, life, drag):
        n = len(pos)
        self.pos = np.vstack([self.pos, pos])
        self.vel = np.vstack([self.vel, vel])
        self.color = np.concatenate([self.color, color])
        self.size = np.concatenate([self.size, size])
        self.phase = np.concatenate([self.phase, self.rng.uniform(0, 2 * math.pi, n)])
        self.age = np.concatenate([self.age, np.zeros(n)])
        self.life = np.concatenate([self.life, life])
        self.drag = np.concatenate([self.drag, drag])

    def start(self, center):
        """The finish: a burst of confetti around `center` (the runner)."""
        self.clear()
        self.t = 0.0
        self.center = np.asarray(center, float)
        n = CONFETTI_COUNT
        ang = self.rng.uniform(0, 2 * math.pi, n)
        out = self.rng.uniform(1.0, 5.0, n)
        vel = np.stack([np.cos(ang) * out, self.rng.uniform(5.0, 11.0, n), np.sin(ang) * out], axis=1)
        pos = self.center + np.stack([self.rng.uniform(-1, 1, n), self.rng.uniform(0.5, 1.5, n), self.rng.uniform(-1, 1, n)], axis=1)
        self._add(pos, vel, self.rng.integers(0, len(PALETTE), n), self.rng.uniform(0.07, 0.13, n),
                  self.rng.uniform(CONFETTI_LIFE * 0.7, CONFETTI_LIFE, n), np.full(n, 1.6))

    def burst(self, center, count=70, drift=(0.0, 0.0, 0.0), ring=False):
        """A small golden shower around `center` (a reward in the middle of the run). `drift` is added to the
        speed of every spark, so the shower travels along with the runner. With `ring` a ring of sparks also
        spreads out over the road. Several bursts can overlap; nothing is cleared."""
        if self.t is None:
            self.t = 0.0
            self.pending = []                  # a reward shower has no fireworks
        center, drift = np.asarray(center, float), np.asarray(drift, float)
        n = count
        ang = self.rng.uniform(0, 2 * math.pi, n)
        out = self.rng.uniform(0.5, 3.5, n)
        vel = np.stack([np.cos(ang) * out, self.rng.uniform(3.5, 8.0, n), np.sin(ang) * out], axis=1) + drift
        pos = center + np.stack([self.rng.uniform(-0.3, 0.3, n), self.rng.uniform(0.0, 0.6, n), self.rng.uniform(-0.3, 0.3, n)], axis=1)
        color = self.rng.choice(GOLD, n)
        self._add(pos, vel, color, self.rng.uniform(0.06, 0.11, n), self.rng.uniform(1.0, 1.7, n), np.full(n, 1.4))
        if ring:
            m = 40
            a = np.linspace(0, 2 * math.pi, m, endpoint=False)
            v = np.stack([np.cos(a) * 6.0, np.full(m, 1.5), np.sin(a) * 6.0], axis=1) + drift
            self._add(np.tile(center + (0.0, 0.3, 0.0), (m, 1)), v, np.full(m, GOLD[0]), np.full(m, 0.09),
                      np.full(m, 1.0), np.full(m, 2.2))

    def _firework(self, forward):
        """A burst in front of the camera (`forward`: unit vector on the ground it looks along), so it is on screen."""
        f = np.array([0.0, 0.0, -1.0]) if forward is None else np.asarray(forward, float)
        side = np.array([-f[2], 0.0, f[0]])
        c = self.center + f * self.rng.uniform(5, 11) + side * self.rng.uniform(-6, 6) + np.array([0.0, self.rng.uniform(3.5, 7.0), 0.0])
        color = int(self.rng.integers(0, len(PALETTE)))
        d = self.rng.normal(size=(SPARKS, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        speed = self.rng.uniform(4.0, 8.0, (SPARKS, 1))
        self._add(np.tile(c, (SPARKS, 1)), d * speed, np.full(SPARKS, color), np.full(SPARKS, 0.1),
                  np.full(SPARKS, SPARK_LIFE), np.full(SPARKS, 1.2))

    def update(self, dt, forward=None):
        if self.t is None:
            return
        self.t += dt
        while self.pending and self.t >= self.pending[0]:
            self.pending.pop(0)
            self._firework(forward)
        if not len(self.pos):
            return
        self.vel[:, 1] -= GRAVITY * dt
        self.vel *= (1 - self.drag * dt)[:, None]
        self.pos += self.vel * dt
        self.age += dt
        alive = (self.age < self.life) & (self.pos[:, 1] > 0.0)       # confetti ends on the road
        for name in ("pos", "vel", "color", "size", "phase", "age", "life", "drag"):
            setattr(self, name, getattr(self, name)[alive])

    def billboards(self, right, up):
        """{palette index: triangle vertices}. Quads face the camera; confetti flutters (its width
        follows |cos(phase)|) and every particle shrinks away at the end of its life."""
        out = {}
        if not len(self.pos):
            return out
        right, up = np.asarray(right, float), np.asarray(up, float)
        fade = np.clip((self.life - self.age) / 0.5, 0.0, 1.0)
        flutter = 0.35 + 0.65 * np.abs(np.cos(self.phase + self.age * 9.0))
        w = self.size * fade * np.where(self.life > 2.0, flutter, 1.0)
        h = self.size * fade
        for c in np.unique(self.color):
            m = self.color == c
            p, ww, hh = self.pos[m], w[m][:, None], h[m][:, None]
            a, b, d, e = p - right * ww - up * hh, p + right * ww - up * hh, p + right * ww + up * hh, p - right * ww + up * hh
            out[int(c)] = np.stack([a, b, d, a, d, e], axis=1).reshape(-1, 3)
        return out
