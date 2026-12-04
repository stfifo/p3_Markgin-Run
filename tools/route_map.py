"""Top-down map of the course for the report (no OpenGL): road grid of town.json, the route,
the obstacles by kind, the section borders and the water stations.

    cd python && uv run python ../tools/route_map.py ../out/fig/route.png
"""
import json
import os
import sys

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "python"))
import course  # noqa: E402

SCALE = 4.0                 # pixels per metre
X0, Z0 = -70.0, -50.0       # world corner at the top-left of the image
W, H = int(220 * SCALE), int(190 * SCALE)


def px(x, z):
    return int((x - X0) * SCALE), int((z - Z0) * SCALE)


def main(out):
    pygame.init()
    pygame.font.init()
    font = pygame.font.Font("/System/Library/Fonts/AppleSDGothicNeo.ttc", 20)
    small = pygame.font.Font("/System/Library/Fonts/AppleSDGothicNeo.ttc", 15)
    img = pygame.Surface((W, H))
    img.fill((233, 239, 226))
    with open(os.path.join(HERE, "..", "town.json"), encoding="utf-8") as f:
        props = json.load(f)["props"]
    for p in props:                                              # roads and buildings as faint marks
        x, z = p["pos"][0], p["pos"][2]
        name = p["model"].split("/")[-1]
        if "road" in p["model"]:
            pygame.draw.rect(img, (190, 196, 208), (*px(x - 4, z - 4), int(8 * SCALE), int(8 * SCALE)))
        elif "building" in name or "suburban" in p["model"]:
            pygame.draw.rect(img, (214, 216, 222), (*px(x - 2, z - 2), int(4 * SCALE), int(4 * SCALE)))
    colors = ["#2e86c1", "#d4ac0d", "#c0392b"]                    # sections 1..3
    for seg in course.SEGMENTS:
        a, b = px(*seg.start[[0, 2]]), px(*seg.point(seg.length)[[0, 2]])
        s_a, s_b = seg.s0, seg.s0 + seg.length
        # draw each section's part of the segment in the section colour
        for k in range(3):
            lo, hi = max(s_a, course.SECTION_LENGTH * k), min(s_b, course.SECTION_LENGTH * (k + 1))
            if hi > lo:
                p0 = seg.point(lo - seg.s0)[[0, 2]]
                p1 = seg.point(hi - seg.s0)[[0, 2]]
                pygame.draw.line(img, colors[k], px(*p0), px(*p1), 7)
    kind_color = {"hurdle": (232, 116, 42), "bar": (142, 68, 173), "wall": (93, 109, 126)}
    for ob in course.OBSTACLES:
        pygame.draw.circle(img, kind_color[ob.kind], px(ob.center[0], ob.center[2]), 6)
    for st in course.STATIONS:
        pygame.draw.circle(img, (63, 169, 245), px(st.center[0], st.center[2]), 8)
        pygame.draw.circle(img, (255, 255, 255), px(st.center[0], st.center[2]), 8, 2)
    x, z = course.WAYPOINTS[0]
    pygame.draw.circle(img, (30, 130, 76), px(x, z), 11)
    img.blit(font.render("출발", True, (30, 130, 76)), (px(x, z)[0] - 20, px(x, z)[1] + 14))
    x, z = course.WAYPOINTS[-1]
    pygame.draw.circle(img, (20, 20, 20), px(x, z), 11)
    img.blit(font.render("결승", True, (20, 20, 20)), (px(x, z)[0] + 14, px(x, z)[1] - 10))
    legend = [("구간 1 (margin 0.00 m)", colors[0]), ("구간 2 (margin 0.15 m)", colors[1]), ("구간 3 (margin 0.30 m)", colors[2]),
              ("허들", kind_color["hurdle"]), ("낮은 바", kind_color["bar"]), ("벽", kind_color["wall"]),
              ("급수대", (63, 169, 245))]
    pygame.draw.rect(img, (255, 255, 255), (12, 12, 250, 28 + 24 * len(legend)))
    for i, (label, c) in enumerate(legend):
        pygame.draw.circle(img, c, (30, 38 + 24 * i), 7)
        img.blit(small.render(label, True, (30, 30, 30)), (46, 28 + 24 * i))
    pygame.image.save(img, out)
    print("saved", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "route.png")
