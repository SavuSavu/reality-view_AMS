import unittest
import numpy as np
from elevation import Field
from surfaces import partition
from shapely.geometry import box


class FieldTests(unittest.TestCase):
    def test_orientation(self):
        f = Field.__new__(Field)
        f.size = 10
        f.datum = 0
        f.grid = np.array([[1.0, 2.0], [3.0, 4.0]])
        self.assertEqual(f.at(-2.5, 2.5), 1)
        self.assertEqual(f.at(2.5, -2.5), 4)
        self.assertEqual(f.at(0, 0), 2.5)
        _, _, v, t = next(partition({"size": 10}, {"road_class": "road"}, f))
        self.assertEqual(len(t), 8)
        self.assertTrue(np.allclose(f.sample(v[:, :2]), v[:, 2]))
