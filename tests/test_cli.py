import contextlib
import io
import os
import re
import tempfile
import unittest

from braillelabel import dims
from braillelabel.cli import main
from braillelabel.layout import build_layout
from braillelabel.svg import svg_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
ADA = dims.PRESETS["ada-2010"]


def run(*argv):
    """Run the CLI and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class SvgTests(unittest.TestCase):
    def test_circle_count_equals_dot_count(self):
        layout = build_layout("Room 101", ADA)
        text = svg_text(layout)
        self.assertEqual(text.count("<circle"), len(layout.dots))
        self.assertIn("preset ada-2010", text)
        self.assertIn(">Room 101<", text)

    def test_svg_is_well_formed_xml(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring(svg_text(build_layout("It's 2.5", ADA)).encode("utf-8"))
        self.assertTrue(root.tag.endswith("svg"))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def test_translate_prints_braille_and_dots(self):
        code, out, _ = run("translate", "Hi!", "--dots")
        self.assertEqual(code, 0)
        self.assertIn("⠠⠓⠊⠖", out)
        self.assertIn("⠠ 6 | ⠓ 125 | ⠊ 24 | ⠖ 235", out)

    def test_make_writes_stl_and_svg(self):
        stl, svg = self.path("pantry.stl"), self.path("pantry.svg")
        code, out, _ = run("make", "Pantry", "-o", stl, "--svg", svg)
        self.assertEqual(code, 0)
        self.assertEqual(os.path.getsize(stl), 84 + 50 * (12 + 160 * 23))
        with open(svg, encoding="utf-8") as f:
            self.assertEqual(f.read().count("<circle"), 23)

    def test_make_with_custom_options(self):
        stl = self.path("c.stl")
        code, out, _ = run("make", "Hi", "-o", stl, "--dot-base", "1.6", "--max-cells", "5")
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(stl))

    def test_batch_writes_every_row(self):
        out_dir = self.path("out")
        code, out, _ = run("batch", os.path.join(SAMPLES, "labels.csv"), "-o", out_dir)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(os.listdir(out_dir)),
                         sorted(f"{i}.{e}" for i in
                                ("pantry", "room-101", "exit", "kitchen", "mug-2", "spices",
                                 "rm-3a", "well-known") for e in ("stl", "svg")))
        self.assertIn("8 labels written", out)

    def test_batch_bad_labels_reports_all_errors_and_writes_nothing(self):
        out_dir = self.path("bad")
        code, _, err = run("batch", os.path.join(SAMPLES, "bad_labels.csv"), "-o", out_dir)
        self.assertEqual(code, 1)
        for brl in ("BRL015", "BRL001", "BRL003", "BRL004"):
            self.assertIn(brl, err)
        self.assertFalse(os.path.exists(out_dir))

    def test_brl015_header_and_id_rules(self):
        cases = {
            "name,text\nx,y\n": "BRL015",
            "id,text\nbad id,Hello\n": "BRL015",
            "id,text\n,Hello\n": "BRL015",
        }
        for body, brl in cases.items():
            with self.subTest(body=body):
                src = self.path("in.csv")
                with open(src, "w", encoding="utf-8", newline="") as f:
                    f.write(body)
                code, _, err = run("batch", src, "-o", self.path("o"))
                self.assertEqual(code, 1)
                self.assertIn(brl, err)

    def test_exit_codes(self):
        self.assertEqual(run("make", "Pantry", "-o", self.path("a.stl"))[0], 0)
        self.assertEqual(run("make", "@", "-o", self.path("a.stl"))[0], 1)
        self.assertEqual(run("make", "a", "-o", self.path("a.stl"), "--preset", "x")[0], 1)
        self.assertEqual(run("make", "a", "-o", self.path("a.stl"), "--preset", "nls-800",
                             "--dot-base", "1.5")[0], 1)
        self.assertEqual(run("bogus")[0], 2)
        self.assertEqual(run("make", "a")[0], 2)
        self.assertEqual(run("batch", self.path("missing.csv"), "-o", self.path("o"))[0], 2)

    def test_ranges_ada_is_all_inside(self):
        code, out, _ = run("ranges", "--preset", "ada-2010")
        self.assertEqual(code, 0)
        self.assertEqual(len(re.findall(r"\binside\b", out)), 5)
        self.assertNotIn("outside", out)

    def test_ranges_custom_and_nls(self):
        code, out, _ = run("ranges", "--dot-base", "1.8")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"base\s+1\.80\s+1\.5\.\.1\.6\s+outside")
        out = run("ranges", "--preset", "nls-800")[1]
        self.assertIn("outside", out)

    def test_presets_table(self):
        code, out, _ = run("presets")
        self.assertEqual(code, 0)
        for name in dims.PRESETS:
            self.assertIn(name, out)

    def test_demo_room_101_line_and_count(self):
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            code, out, _ = run("demo")
            files = sorted(os.listdir("demo-out"))
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0)
        self.assertIn("Room 101  ⠠⠗⠕⠕⠍⠀⠼⠁⠚⠁  10 cells, 1 line, plate 73.6 x 14.4 x 2.0 mm, "
                      "23 dots -> demo-out/room-101.stl", out.splitlines())
        self.assertTrue(out.rstrip().endswith(
            "11 labels written (8 rows with ada-2010, Room 101 with each of 3 presets)"))
        self.assertEqual(len([f for f in files if f.endswith(".stl")]), 11)
        self.assertEqual(len([f for f in files if f.endswith(".svg")]), 11)


if __name__ == "__main__":
    unittest.main()
