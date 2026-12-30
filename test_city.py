import json, tempfile, unittest
from pathlib import Path
from PIL import Image
from shapely.geometry import box, Point, mapping
from shapely.ops import transform
from pyproj import Transformer
from city import build


class ImportTest(unittest.TestCase):
    def test_other_city(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            out = p / "game"
            cfg = dict(
                size=100,
                origin=[500000, 5000000],
                crs="EPSG:32635",
                spawn=[0, 0],
                credit="Łódź & Zürich",
                course=dict(
                    axis=[[0, -40], [0, 40]], range=[0, 80], halfWidth=1.75, name="Łódź"
                ),
            )
            (p / "city.json").write_text(
                json.dumps(cfg, ensure_ascii=False), encoding="utf-8"
            )
            Image.new("RGB", (128, 128), "green").save(p / "ortho.jpg")
            features = []
            unproject = Transformer.from_crs(32635, 4326, always_xy=True).transform
            from shapely.affinity import translate

            for kind, g in [
                ("road", box(-3, -60, 3, 60)),
                ("building", box(6, 5, 12, 16)),
                ("walk", box(3, -50, 5, 50)),
                ("tree", Point(-8, 7)),
                ("lamp", Point(4, 1)),
            ]:
                geom = transform(unproject, translate(g, *cfg["origin"]))
                features.append(
                    dict(
                        type="Feature",
                        geometry=mapping(geom),
                        properties=dict(kind=kind, label="Zürich"),
                    )
                )
            (p / "features.geojson").write_text(
                json.dumps(
                    dict(type="FeatureCollection", features=features),
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            build(p, out)
            self.assertTrue((out / "stream/map.json").exists())
            self.assertEqual(
                json.loads((out / "course.json").read_text(encoding="utf-8"))["name"],
                "Łódź",
            )
            self.assertFalse((out / "seed.json").exists())
            self.assertIn(
                "Łódź &amp; Zürich", (out / "index.html").read_text(encoding="utf-8")
            )
            self.assertNotIn(
                "Amsterdam", (out / "index.html").read_text(encoding="utf-8")
            )
