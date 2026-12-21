"""cad-drafting-skill 测试（unittest，无第三方测试框架依赖）。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)

import ezdxf  # noqa: E402

from cad import Drawing, build_from_description, build_from_spec, export  # noqa: E402
from cad.exporters import export_dxf, export_svg  # noqa: E402


class TestModel(unittest.TestCase):
    def test_validation_unknown_layer(self):
        d = Drawing()
        d.add_layer(name="OUTLINE")
        d.add_shape("line", "MISSING", x1=0, y1=0, x2=1, y2=1)
        with self.assertRaises(ValueError):
            d.validate()

    def test_bad_shape(self):
        d = Drawing()
        d.add_layer(name="OUTLINE")
        with self.assertRaises(ValueError):
            d.add_shape("circle", "OUTLINE", cx=0, cy=0, r=-1)

    def test_bounds(self):
        d = build_from_spec({
            "shapes": [
                {"type": "rectangle", "x": 0, "y": 0, "width": 10, "height": 20},
                {"type": "circle", "cx": 30, "cy": 5, "r": 2},
            ]
        })
        minx, miny, maxx, maxy = d.bounds()
        self.assertAlmostEqual(minx, 0)
        self.assertAlmostEqual(miny, 0)
        self.assertAlmostEqual(maxx, 32)
        self.assertAlmostEqual(maxy, 20)


class TestBuilder(unittest.TestCase):
    def test_from_spec(self):
        d = build_from_spec({
            "name": "test",
            "layers": [{"name": "A", "color": "#FF0000"}],
            "shapes": [{"type": "circle", "layer": "A", "cx": 1, "cy": 2, "r": 3}],
            "dimensions": [
                {"type": "linear", "p1": [0, 0], "p2": [10, 0], "base": [5, -5]}
            ],
        })
        self.assertEqual(len(d.shapes), 1)
        self.assertEqual(len(d.dimensions), 1)
        self.assertEqual(d.layers[0].color, "#FF0000")

    def test_from_description(self):
        text = (
            "矩形 OUTLINE 0,0 100,60\n"
            "圆 OUTLINE 50,30 10\n"
            "线性标注 DIM 0,0 100,0 50,-15\n"
        )
        d = build_from_description(text)
        self.assertEqual(len(d.shapes), 2)
        self.assertEqual(len(d.dimensions), 1)

    def test_bad_description(self):
        with self.assertRaises(ValueError):
            build_from_description("未知命令 OUTLINE 0,0")


class TestExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_dxf_roundtrip(self):
        d = build_from_spec({
            "layers": [
                {"name": "OUTLINE", "color": "#FF0000", "linetype": "CENTER"},
                {"name": "DIM"},
            ],
            "shapes": [
                {"type": "line", "layer": "OUTLINE", "x1": 0, "y1": 0, "x2": 10, "y2": 10},
                {"type": "circle", "layer": "OUTLINE", "cx": 5, "cy": 5, "r": 2},
                {"type": "arc", "layer": "OUTLINE", "cx": 0, "cy": 0, "r": 3,
                 "start_angle": 0, "end_angle": 90},
                {"type": "rectangle", "layer": "OUTLINE", "x": 0, "y": 0,
                 "width": 20, "height": 10},
            ],
            "dimensions": [
                {"type": "linear", "layer": "DIM", "p1": [0, 0], "p2": [20, 0],
                 "base": [10, -5]},
                {"type": "radius", "layer": "DIM", "center": [0, 0], "radius": 3,
                 "angle": 45},
            ],
        })
        path = os.path.join(self.dir, "out.dxf")
        export_dxf(d, path)
        doc = ezdxf.readfile(path)
        msp = doc.modelspace()
        self.assertGreaterEqual(len(list(msp)), 4)
        self.assertIn("OUTLINE", doc.layers)
        self.assertIn("DIM", doc.layers)

    def test_svg_output(self):
        d = build_from_spec({
            "shapes": [{"type": "circle", "cx": 0, "cy": 0, "r": 5}],
        })
        path = os.path.join(self.dir, "out.svg")
        export_svg(d, path)
        with open(path, "r", encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn("<svg", content)
        self.assertIn("<circle", content)

    def test_export_dispatch(self):
        d = build_from_spec({"shapes": [{"type": "line", "x1": 0, "y1": 0,
                                          "x2": 1, "y2": 1}]})
        for fmt in ("dxf", "svg"):
            path = os.path.join(self.dir, f"out.{fmt}")
            export(d, path)
            self.assertTrue(os.path.getsize(path) > 0)


class TestCLI(unittest.TestCase):
    def test_cli_spec(self):
        spec = {
            "shapes": [{"type": "line", "x1": 0, "y1": 0, "x2": 10, "y2": 10}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = os.path.join(tmp, "spec.json")
            with open(spec_path, "w", encoding="utf-8") as fh:
                json.dump(spec, fh)
            out = os.path.join(tmp, "out.dxf")
            result = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, "cad_cli.py"),
                 "--spec", spec_path, "--out", out],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(os.path.exists(out))

    def test_cli_describe(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out.svg")
            result = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, "cad_cli.py"),
                 "--describe", "圆 OUTLINE 0,0 5", "--out", out],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out, encoding="utf-8") as fh:
                self.assertIn("<circle", fh.read())


if __name__ == "__main__":
    unittest.main(verbosity=2)
