"""Runner movement: Mario-style sideways acceleration, variable jump, slide.

No OpenGL here, so tests can step it with plain numbers. The game connects it
to the character with a callback:  set_clip(name, fade, loop, speed).

Controls (held keys are passed to update() every frame)
  left / right   sideways: speeds up while held, slows down after release
  jump  (Up)     tap = small hop, hold = high jump; keeps the forward speed in the air
  down  (Down)   slide as long as the key is held (low enough to pass under a bar)

Forward motion is automatic. update() returns how far the runner moves forward
and sideways in this step; the game turns that into a world position along
the route (course.py).
"""
from course import RUN_SPEED

# sideways movement (m/s and m/s^2)
MAX_LATERAL = 4.0
GROUND_ACCEL = 8.0          # speeding up while a key is held: 0 -> 4 m/s in 0.5 s
GROUND_BRAKE = 16.0         # pressing the opposite key while moving (Mario's skid)
GROUND_FRICTION = 10.0      # after releasing: 4 -> 0 m/s in 0.4 s
AIR_ACCEL = GROUND_ACCEL / 2        # less control in the air ...
AIR_BRAKE = GROUND_BRAKE / 2
AIR_FRICTION = GROUND_FRICTION / 5  # ... and the momentum stays

# jump
JUMP_SPEED = 6.5            # m/s upward at take-off; apex 6.5^2 / (2 * 14) = 1.5 m when held
GRAVITY = 14.0              # m/s^2
JUMP_CUT = 2.5              # upward speed is cut to this when the key is released early

# slide and body
SLIDE_MIN_TIME = 0.15       # s: even a tap slides this long (the slide lasts as long as Down is held)
STAND_HEIGHT = 1.6          # m (model height 0.72 * scale 2.2)
SLIDE_HEIGHT = 0.7

# stumble (after a collision)
STUMBLE_TIME = 0.8          # s, no jump or slide
STUMBLE_SPEED = 0.4         # forward speed right after the hit (fraction of normal)
RECOVER_TIME = 1.5          # s until the normal speed is back


def approach(v, target, step):
    """Move v toward target by at most step."""
    if v < target:
        return min(target, v + step)
    return max(target, v - step)


class Runner:
    READY, RUN, JUMP, FALL, SLIDE, STUMBLE, FINISHED, OVER = (
        "READY", "RUN", "JUMP", "FALL", "SLIDE", "STUMBLE", "FINISHED", "OVER")

    def __init__(self, set_clip=None, base_speed=RUN_SPEED):
        self.set_clip = set_clip or (lambda *a, **k: None)
        self.base_speed = base_speed
        self.speed_scale = 1.0          # 1.0 normal; below 1.0 after a stumble (S3)
        self.state = self.READY
        self.lat_v = 0.0                # sideways speed (+ = to the runner's right)
        self.y = 0.0                    # height of the feet above the road
        self.vy = 0.0
        self.air_speed = 0.0            # forward speed kept from take-off
        self.slide_t = 0.0
        self.stumble_t = 0.0
        self.since_hit = 99.0           # s since the last stumble
        self._jump_prev = self._down_prev = False
        self.on_jump, self.on_land = [], []      # observers: f(runner)
        self.set_clip("idle", 0.0, True, 1.0)

    # -- state helpers -----------------------------------------------------
    @property
    def airborne(self):
        return self.state in (self.JUMP, self.FALL)

    @property
    def height(self):
        return SLIDE_HEIGHT if self.state == self.SLIDE else STAND_HEIGHT

    @property
    def forward_speed(self):
        return self.air_speed if self.y > 0 else self.base_speed * self.speed_scale

    def start(self):
        self.state = self.RUN
        self.set_clip("sprint", 0.2, True, 1.0)

    def finish(self):
        self.state = self.FINISHED
        self.lat_v = 0.0
        self.set_clip("idle", 0.2, True, 1.0)

    def stumble(self):
        """A collision: stagger and slow down. Jump and slide are off for STUMBLE_TIME."""
        self.state = self.STUMBLE
        self.stumble_t = 0.0
        self.since_hit = 0.0
        self.speed_scale = STUMBLE_SPEED
        if self.y > 0:                              # hit in the air: slower while still flying
            self.air_speed *= STUMBLE_SPEED
        self.set_clip("die", 0.05, False, 1.0)

    def defeat(self):
        self.state = self.OVER
        self.lat_v = 0.0
        self.set_clip("die", 0.1, False, 1.0)

    def hit_side_wall(self):
        """The game calls this when the runner is pushed against the edge of the lane."""
        self.lat_v = 0.0

    # -- one step ----------------------------------------------------------
    def update(self, dt, left=False, right=False, jump=False, down=False):
        """Advance dt seconds with the held keys. Returns (forward, sideways) distance moved."""
        jump_pressed = jump and not self._jump_prev
        down_pressed = down and not self._down_prev
        self._jump_prev, self._down_prev = jump, down
        if self.state in (self.READY, self.FINISHED, self.OVER):
            return 0.0, 0.0

        self.since_hit += dt                        # the speed comes back linearly after a stumble
        if self.since_hit < RECOVER_TIME + dt:
            self.speed_scale = STUMBLE_SPEED + (1 - STUMBLE_SPEED) * min(1.0, self.since_hit / RECOVER_TIME)
        self._lateral(dt, int(right) - int(left))
        if self.state == self.STUMBLE:
            self.stumble_t += dt
            if self.y > 0 or self.vy > 0:
                self._gravity(dt)
            if self.stumble_t >= STUMBLE_TIME and self.y <= 0:
                self.state = self.RUN
                self.set_clip("sprint", 0.2, True, 1.0)
        elif jump_pressed and not self.airborne and self.state in (self.RUN, self.SLIDE):
            self._take_off()
        elif down_pressed and self.state == self.RUN:
            self.state, self.slide_t = self.SLIDE, 0.0
            self.set_clip("crouch", 0.1, False, 1.0)
        if self.airborne:
            self._fly(dt, jump)
        elif self.state == self.SLIDE:
            self.slide_t += dt
            if not down and self.slide_t >= SLIDE_MIN_TIME:
                self.state = self.RUN
                self.set_clip("sprint", 0.2, True, 1.0)
        return self.forward_speed * dt, self.lat_v * dt

    def _lateral(self, dt, d):
        ground = not self.airborne and self.y <= 0
        if d == 0:
            self.lat_v = approach(self.lat_v, 0.0, (GROUND_FRICTION if ground else AIR_FRICTION) * dt)
        elif self.lat_v * d < 0:                    # pushing against the current motion: brake harder
            self.lat_v += d * (GROUND_BRAKE if ground else AIR_BRAKE) * dt
        else:
            self.lat_v += d * (GROUND_ACCEL if ground else AIR_ACCEL) * dt
        self.lat_v = max(-MAX_LATERAL, min(MAX_LATERAL, self.lat_v))

    def _take_off(self):
        self.air_speed = self.forward_speed         # a faster run gives a longer jump (read before the state changes)
        self.state = self.JUMP
        self.vy = JUMP_SPEED
        self.set_clip("jump", 0.1, False, 0.6)
        for f in self.on_jump:
            f(self)

    def _fly(self, dt, jump_held):
        if not jump_held and self.vy > JUMP_CUT:    # released early: a small hop
            self.vy = JUMP_CUT
        if self._gravity(dt):
            self.state = self.RUN
            self.set_clip("sprint", 0.2, True, 1.0)
            for f in self.on_land:
                f(self)
        elif self.state == self.JUMP and self.vy <= 0:
            self.state = self.FALL
            self.set_clip("fall", 0.1, False, 1.0)

    def _gravity(self, dt):
        """One step of vertical motion; True when the feet reach the road."""
        self.vy -= GRAVITY * dt
        self.y += self.vy * dt
        if self.y <= 0:
            self.y, self.vy = 0.0, 0.0
            return True
        return False
