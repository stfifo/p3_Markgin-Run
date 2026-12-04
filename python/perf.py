"""R6: frame times over the whole course, played by the autopilot.

    uv run perf.py            (opens a hidden window, takes about a minute and a half)

Each frame = update + draw + glFinish (so the GPU work is included). Prints the average
fps, the 1% low and the worst frame, and writes docs/perf.json.
"""
import json
import os
import time

os.environ["CG_SHOT"] = "perf"          # hidden window
import numpy as np
import pygame
from OpenGL.GL import glFinish

import marathon
from autopilot import Autopilot
from world import World


def main():
    marathon.setup_window()
    game = marathon.Game()
    game.autopilot = Autopilot()
    game.start()
    keys = pygame.key.get_pressed()
    times, marks = [], []
    while game.world.status == World.RUN:
        t0 = time.perf_counter()
        game.update(1 / 60, keys)
        game.draw()
        glFinish()
        times.append(time.perf_counter() - t0)
    ts = np.array(times[30:])
    result = {"frames": len(ts), "sim_seconds": round(game.world.t, 1), "hits": game.world.hits,
              "status": game.world.status, "avg_ms": round(float(ts.mean() * 1000), 2),
              "avg_fps": round(float(1 / ts.mean()), 1), "p99_ms": round(float(np.percentile(ts, 99) * 1000), 2),
              "fps_1pct_low": round(float(1 / np.percentile(ts, 99)), 1), "worst_ms": round(float(ts.max() * 1000), 1)}
    print(json.dumps(result, indent=1))
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "perf.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    pygame.quit()


if __name__ == "__main__":
    main()
