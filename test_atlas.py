import unittest
import json
from pathlib import Path
import numpy as np
from PIL import Image
from atlas import blend, select, key, site


class AtlasTest(unittest.TestCase):
    def test_two_view_disagreement(self):
        # Without a third vote the reference can retain a foreground object.
        wall = Image.new("RGB", (32, 32), (60,) * 3)
        blocked = wall.copy()
        blocked.paste((245,) * 3, (8, 8, 24, 24))
        for primary, other in [(wall, blocked), (blocked, wall)]:
            result = blend([primary, other])
            np.testing.assert_allclose(
                result.getpixel((16, 16)), primary.getpixel((16, 16)), atol=1
            )

    def test_atlas_references(self):
        records = json.loads(Path("facades.json").read_bytes())
        reviewed = json.loads(Path("reviewed.json").read_bytes())
        for tag, record in reviewed.items():
            self.assertEqual(records[tag], record)
        candidates = {key(a, b): cs for a, b, _, cs in select()}
        for tag in records.keys() - reviewed.keys():
            record = records[tag]
            self.assertIn(record["projectionReference"], candidates[tag])
            self.assertEqual(record["camera"], record["sources"][0])
            self.assertGreaterEqual(len({c[4] for c in record["sources"]}), 2)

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
        hedge = wall.copy()
        hedge.paste((50, 75, 35), (0, 32, 96, 96))
        self.assertEqual(quality([hedge, hedge]), [])
        self.assertEqual(quality([hedge, wall]), [])
        self.assertEqual(quality([hedge, wall, wall]), [1, 2])

    def test_obscured_walls_use_masonry(self):
        records = json.loads(Path("facades.json").read_bytes())
        for tag in ("10.163,55.904,5.978,58.996", "-1.484,11.763,-3.785,13.477"):
            self.assertNotIn(tag, records)
