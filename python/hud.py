"""2D HUD: text (pygame.font -> texture) and flat rectangles, drawn in window pixels.

The Starter Pack draws no text, so this adds one small shader: a textured quad
with a tint. Text is rendered once per (string, size) by pygame.font into a
texture and kept in a cache. Origin of the window pixels is the top-left corner.
"""
import os

import numpy as np
import pygame
from OpenGL.GL import *  # noqa: F401,F403

from renderer import Program

HUD_VS = """
#version 330 core
layout(location=0) in vec2 a_pos;      // window pixels, origin top-left
layout(location=1) in vec2 a_uv;
uniform vec2 u_size;
out vec2 v_uv;
void main() {
    v_uv = a_uv;
    gl_Position = vec4(a_pos.x / u_size.x * 2.0 - 1.0, 1.0 - a_pos.y / u_size.y * 2.0, 0.0, 1.0);
}
"""
HUD_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
uniform vec4 u_color;
out vec4 frag;
void main() { frag = texture(u_tex, v_uv) * u_color; }
"""

FONTS = ["/System/Library/Fonts/AppleSDGothicNeo.ttc", "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
         "/Library/Fonts/Arial Unicode.ttf", "C:/Windows/Fonts/malgun.ttf",
         "/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]

HEART = ("0110110",
         "1111111",
         "1111111",
         "0111110",
         "0011100",
         "0001000")


def find_font():
    return next((p for p in FONTS if os.path.exists(p)), None)     # None: pygame's default (no Korean)


class Hud:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.prog = Program(HUD_VS, HUD_FS)
        self.vao, self.vbo = glGenVertexArrays(1), glGenBuffers(1)
        white = np.full((1, 1, 4), 255, np.uint8)
        self.white = self._texture(white.tobytes(), 1, 1)
        px = np.zeros((len(HEART), len(HEART[0]), 4), np.uint8)       # the pixel-art heart as a tiny texture
        for r, row in enumerate(HEART):
            for c, ch in enumerate(row):
                if ch == "1":
                    px[r, c] = 255
        self.heart_tex = self._texture(px.tobytes(), len(HEART[0]), len(HEART), nearest=True)
        self.fonts, self.cache = {}, {}
        self.font_path = find_font()
        self.quads = 0                                  # quads drawn this frame (for tests and tuning)

    @staticmethod
    def _texture(data, w, h, nearest=False):
        tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        f = GL_NEAREST if nearest else GL_LINEAR
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, f)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, f)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        return tex

    def begin(self):
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_CULL_FACE)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glUseProgram(self.prog.id)
        glUniform2f(self.prog.u("u_size"), self.width, self.height)
        glActiveTexture(GL_TEXTURE0)
        self.prog.i("u_tex", 0)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, None)
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, ctypes_offset(8))
        self.quads = 0

    def end(self):
        glBindVertexArray(0)
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_CULL_FACE)

    def _quad(self, tex, x, y, w, h, color):
        v = np.array([x, y, 0, 0, x + w, y, 1, 0, x + w, y + h, 1, 1,
                      x, y, 0, 0, x + w, y + h, 1, 1, x, y + h, 0, 1], np.float32)
        glBindTexture(GL_TEXTURE_2D, tex)
        self.prog.vec4("u_color", color)
        glBufferData(GL_ARRAY_BUFFER, v.nbytes, v, GL_STREAM_DRAW)
        glDrawArrays(GL_TRIANGLES, 0, 6)
        self.quads += 1

    # -- drawing -----------------------------------------------------------
    def rect(self, x, y, w, h, color):
        self._quad(self.white, x, y, w, h, color)

    def _font(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(self.font_path, size)
        return self.fonts[size]

    def _text_texture(self, s, size):
        key = (s, size)
        if key not in self.cache:
            if len(self.cache) > 300:                       # numbers change every frame: do not grow forever
                for tex, _, _ in self.cache.values():
                    glDeleteTextures([tex])
                self.cache.clear()
            surf = self._font(size).render(s, True, (255, 255, 255))
            w, h = surf.get_size()
            data = pygame.image.tobytes(surf, "RGBA", False)
            self.cache[key] = (self._texture(data, w, h), w, h)
        return self.cache[key]

    def text_size(self, s, size):
        return self._font(size).size(s)

    def text(self, s, x, y, size=24, color=(1, 1, 1, 1), anchor="left", shadow=True):
        """Draw text with its top-left (anchor='left'), top-centre ('center') or top-right ('right') at x, y."""
        tex, w, h = self._text_texture(s, size)
        if anchor == "center":
            x -= w / 2
        elif anchor == "right":
            x -= w
        if shadow:
            self._quad(tex, x + 2, y + 2, w, h, (0, 0, 0, 0.55 * color[3]))
        self._quad(tex, x, y, w, h, color)
        return w, h

    def heart(self, x, y, cell, color):
        self._quad(self.heart_tex, x, y, len(HEART[0]) * cell, len(HEART) * cell, color)

    def hearts(self, hp, max_hp, x, y, cell=4, hp_per_heart=2):
        gap = len(HEART[0]) * cell + 5
        for i in range(max_hp // hp_per_heart):
            full = hp >= (i + 1) * hp_per_heart
            self.heart(x + i * gap + 1, y + 1, cell, (0, 0, 0, 0.5))
            self.heart(x + i * gap, y, cell, (0.93, 0.2, 0.25, 1) if full else (0.28, 0.1, 0.12, 0.85))


def ctypes_offset(n):
    import ctypes
    return ctypes.c_void_p(n)


def project(p, view, proj, width, height):
    """World point -> window pixels (origin top-left), or None if behind the camera."""
    c = proj @ view @ np.array([p[0], p[1], p[2], 1.0])
    if c[3] <= 1e-6:
        return None
    return (c[0] / c[3] * 0.5 + 0.5) * width, (1 - (c[1] / c[3] * 0.5 + 0.5)) * height
