"""What the player sees, hears and feels at a collision (R7).

One collision triggers four kinds of feedback: a text on the screen, a sound, the stumble
animation and a short camera shake (the shake can be switched off with the C key).
Each feedback is also written to `log`, so a test can count them.
"""
import math

from world import HIT_DAMAGE

MESSAGE_TIME = 1.2
SHAKE_TIME = 0.3
SHAKE_SIZE = 0.12       # m, camera offset at the start of the shake


class Feedback:
    def __init__(self, world, sound=None):
        self.world, self.sound = world, sound
        self.log = []                   # (time, kind) with kind in text, sound, anim, shake
        self.message, self.message_t = "", 0.0
        self.shake_on = True            # C key
        self.shake_t = 0.0
        self.hit_flash = 0.0
        world.on_hit.append(self.on_hit)

    def on_hit(self, e):
        t = e["t"]
        names = {"hurdle": "허들", "bar": "낮은 바", "wall": "벽", "npc": "러너", "car": "자동차", "dogs": "강아지 떼"}
        self.message, self.message_t = f"{names[e['kind']]} 충돌!  HP -{HIT_DAMAGE}", MESSAGE_TIME
        self.log.append((t, "text"))
        if self.sound is not None:
            self.sound.play("wall", e["pos"])
        self.log.append((t, "sound"))
        if self.world.runner.state == "STUMBLE":
            self.log.append((t, "anim"))
        if self.shake_on:
            self.shake_t = SHAKE_TIME
            self.log.append((t, "shake"))
        self.hit_flash = 0.25

    def update(self, dt):
        self.message_t = max(0.0, self.message_t - dt)
        self.shake_t = max(0.0, self.shake_t - dt)
        self.hit_flash = max(0.0, self.hit_flash - dt)

    def shake_offset(self, t):
        """Camera offset (x, y) in metres at time t: a fast wobble that fades out."""
        if self.shake_t <= 0:
            return 0.0, 0.0
        k = self.shake_t / SHAKE_TIME
        return (SHAKE_SIZE * k * math.sin(t * 90.0), SHAKE_SIZE * k * math.cos(t * 70.0))

    def toggle_shake(self):
        self.shake_on = not self.shake_on
        if not self.shake_on:
            self.shake_t = 0.0
