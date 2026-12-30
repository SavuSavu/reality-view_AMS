import unittest
import numpy as np
from PIL import Image
from facades import project


class Projection(unittest.TestCase):
    def test_cardinal_directions_and_wrap(self):
        u, v = np.meshgrid(np.arange(200), np.arange(100))
        im = Image.fromarray(np.stack([u, v, v], axis=2).astype("uint8"))
        for p, expected in [((0, 5), 100), ((5, 0), 150), ((-5, 0), 50), ((0, -5), 0)]:
            patch = np.array(project(im, p, p, [0, 0], 4, 2, 0))
            self.assertEqual(patch[0, 0, 0], expected)
            self.assertLess(patch[0, 0, 1], patch[-1, 0, 1])
        self.assertEqual(
            project(im, (5, 0), (5, 0), [0, 0], 4, 2, 90).getpixel((0, 0))[0], 100
        )
