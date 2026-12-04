"""A colored box built in code (like PlaneModel and SphereModel in scene.py).

The obstacles of the marathon are boxes. The same lo/hi corners are used to
draw the box and to test collisions, so the box on screen is exactly the box
that is tested (R5: the drawn box and the collision box are identical).
"""
import numpy as np

import gltf
from scene import PlaneModel

# the six faces: (outward normal, four corners as (x, y, z) selectors: 0 = lo, 1 = hi)
# corners are listed counter-clockwise when seen from outside, so back-face culling keeps them
_FACES = (
    ((1, 0, 0), ((1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1))),      # +x
    ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),     # -x
    ((0, 1, 0), ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0))),      # +y
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),     # -y
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),      # +z
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),     # -z
)


class BoxModel(PlaneModel):
    """An axis-aligned box from corner lo to corner hi, in world coordinates.
    Place it with an Instance at the origin (pos = 0, scale = 1)."""

    def __init__(self, lo, hi, color, name="box"):
        super().__init__(1.0, color)
        self.name = name
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        pos, nor, idx = [], [], []
        for normal, corners in _FACES:
            base = len(pos)
            for c in corners:
                pos.append([hi[k] if c[k] else lo[k] for k in range(3)])
                nor.append(normal)
            idx += [base, base + 1, base + 2, base, base + 2, base + 3]
        pr = self.meshes[0][0]
        pr.position = np.array(pos, np.float32)
        pr.normal = np.array(nor, np.float32)
        pr.uv = np.zeros((len(pos), 2), np.float32)
        pr.indices = np.array(idx, np.uint32)
        self.bounds = (lo.copy(), hi.copy())
        self.lo, self.hi = lo, hi
