"""Make town.json: the Starter Pack town (scene.json) tiled 2 x 2 into a bigger town.

The roads of the Starter Pack end exactly at x = +-56 and z = +-48, so a copy
shifted by (112, 0), (0, 96) or (112, 96) continues them. Props that two copies
share on a seam (the end tiles of the roads) are kept once.

Run from the pack folder:  python tools/make_town.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIFT_X, SHIFT_Z = 112.0, 96.0
COPIES = [(0, 0), (1, 0), (0, 1), (1, 1)]          # (columns, rows) of shifted copies
GROUND = 400                                        # metres, centred on the town (see marathon.py)

with open(os.path.join(ROOT, "scene.json"), encoding="utf-8") as f:
    scene = json.load(f)

props, seen = [], set()
for cx, cz in COPIES:
    for p in scene["props"]:
        q = dict(p)
        x, y, z = p["pos"]
        q["pos"] = [round(x + cx * SHIFT_X, 2), y, round(z + cz * SHIFT_Z, 2)]
        key = (q["model"], q["pos"][0], q["pos"][1], q["pos"][2], q.get("rotY", 0), q.get("scale", 1))
        if key not in seen:
            seen.add(key)
            props.append(q)

town = dict(scene)
town["ground"] = {"size": GROUND, "color": scene["ground"]["color"]}
town["props"] = props
town.pop("dog", None)                               # the marathon has no dog
with open(os.path.join(ROOT, "town.json"), "w", encoding="utf-8") as f:
    json.dump(town, f, ensure_ascii=False, indent=1)
print(f"{len(scene['props'])} props x {len(COPIES)} copies -> {len(props)} props (after removing seam duplicates)")
