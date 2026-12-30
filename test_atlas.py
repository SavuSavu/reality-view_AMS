import unittest
import numpy as np
from PIL import Image
from atlas import blend, select, key, site


class AtlasTest(unittest.TestCase):
    def test_outlier(self):
        crops = [Image.new("RGB", (16, 16), (x,) * 3) for x in (245, 61, 60)]
        self.assertLess(np.array(blend(crops)).max(), 65)

    def test_selection(self):
        rows = list(select())
        self.assertGreater(len(rows), 17)
        for a, b, h, cs in rows:
            self.assertNotIn(key(a, b), site["projection"]["accepted"])
            self.assertEqual(len(set(c[4] for c in cs)), len(cs))

    def test_quality(self):
        from atlas import quality

        leaf = Image.new("RGB", (96, 96), (55, 100, 35))
        wall = Image.fromarray(
            np.repeat(np.tile(np.array([30, 200], dtype=np.uint8), 6), 8)[
                None, :
            ].repeat(96, axis=0)
        ).convert("RGB")
        self.assertEqual(quality([leaf, leaf]), [])
        self.assertEqual(quality([wall, wall, leaf]), [0, 1])
