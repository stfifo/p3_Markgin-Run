"""Animation blending HUD (N key): shows how the character's pose is mixed.

When the state changes, the Animator cross-fades from the old clip to the new one:
pose = (1 - a) * old + a * new, with a growing from 0 to 1 over the fade time. This panel
shows both weights as bars. Keys 1 / 2 / 3 set the fade time to 0.0 / 0.2 / 1.0 s
(0 = back to the game's own fade times), so the difference can be seen on the runner.
"""
OPTIONS = {1: 0.0, 2: 0.2, 3: 1.0}


def weights(anim):
    """(old clip name, old weight, new clip name, new weight); the two weights add up to 1."""
    cur = anim.clip.name if anim.clip else "-"
    if anim.prev is not None and anim.fade_len > 0 and anim.fade < anim.fade_len:
        a = anim.fade / anim.fade_len
        return anim.prev.name, 1.0 - a, cur, a
    return "-", 0.0, cur, 1.0


class BlendControl:
    def __init__(self):
        self.visible = False
        self.fade = None                # None: the game's own fade times
        self.log = []                   # (time, old weight, new weight) every frame the panel is on

    def toggle(self):
        self.visible = not self.visible

    def set_option(self, key):
        self.fade = OPTIONS.get(key)    # key 0 (or anything else) -> None

    def fade_for(self, default):
        return default if self.fade is None else self.fade

    def record(self, t, anim):
        _, wo, _, wn = weights(anim)
        self.log.append((t, wo, wn))

    def draw(self, hud, anim, x, y):
        old, wo, new, wn = weights(anim)
        hud.rect(x - 12, y - 10, 340, 168, (0, 0, 0, 0.55))
        hud.text("애니메이션 블렌딩 (N)", x, y, 22, (1, 0.95, 0.6, 1))
        fade = "상태별" if self.fade is None else f"{self.fade:.1f} s"
        hud.text(f"cross-fade: {fade}   (1: 0.0  2: 0.2  3: 1.0  0: 자동)", x, y + 30, 15, (1, 1, 1, 0.9))
        for i, (name, w, color) in enumerate(((old, wo, (0.45, 0.65, 1, 1)), (new, wn, (1, 0.6, 0.3, 1)))):
            yy = y + 62 + i * 46
            hud.text(f"{name}  {w * 100:3.0f}%", x, yy, 20, (1, 1, 1, 1))
            hud.rect(x, yy + 28, 270, 8, (1, 1, 1, 0.18))
            hud.rect(x, yy + 28, 270 * w, 8, color)
