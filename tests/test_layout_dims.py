import unittest

from braillelabel import dims
from braillelabel.braille import SPACE, translate, wrap
from braillelabel.errors import BrlError
from braillelabel.layout import build_layout, dot_positions, plate_size

ADA = dims.PRESETS["ada-2010"]


def code_of(func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except BrlError as err:
        return err.code
    return None


class WrapTests(unittest.TestCase):
    def test_wrap_at_spaces_and_drop_space_at_break(self):
        cells = translate("ab cd ef")
        lines = wrap(cells, 5, 4)
        self.assertEqual([len(x) for x in lines], [5, 2])
        self.assertNotIn(SPACE, lines[1][:1])
        self.assertEqual(wrap(cells, 8, 4), [cells])

    def test_brl003_word_too_long(self):
        self.assertEqual(code_of(wrap, translate("abcdef"), 5, 4), "BRL003")

    def test_brl004_too_many_lines(self):
        self.assertEqual(code_of(wrap, translate("a b c"), 1, 2), "BRL004")


class LayoutTests(unittest.TestCase):
    def test_dot_xy_cell_0_and_cell_2(self):
        # Cell 0 holds dots 1 and 3 (a letter with 1 and 3 is k). Cell 2 holds dots 1-6.
        dots = dot_positions([[0b000101, 0, 0b111111]], ADA)
        first = ADA.margin + ADA.base / 2
        self.assertAlmostEqual(dots[0][0], first)                              # dot 1
        self.assertAlmostEqual(dots[0][1], first)
        self.assertAlmostEqual(dots[1][1], first + 2 * ADA.dot_pitch)          # dot 3
        cell2 = [d for d in dots[2:]]
        self.assertEqual(len(cell2), 6)
        self.assertAlmostEqual(cell2[0][0], first + 2 * ADA.cell_pitch)        # dot 1
        self.assertAlmostEqual(cell2[3][0], first + 2 * ADA.cell_pitch + ADA.dot_pitch)   # dot 4
        self.assertAlmostEqual(cell2[4][1], first + ADA.dot_pitch)             # dot 5

    def test_second_line_offset(self):
        dots = dot_positions([[1], [1]], ADA)
        self.assertAlmostEqual(dots[1][1] - dots[0][1], ADA.line_pitch)

    def test_plate_size(self):
        w, h = plate_size(10, 1, ADA)
        self.assertAlmostEqual(w, 73.6)
        self.assertAlmostEqual(h, 14.35)
        w2, h2 = plate_size(10, 2, ADA)
        self.assertAlmostEqual(h2, 14.35 + ADA.line_pitch)


class DimensionTests(unittest.TestCase):
    def test_presets_load(self):
        self.assertEqual(set(dims.PRESETS), {"ada-2010", "ukaaf-b008", "nls-800"})
        self.assertEqual(dims.PRESETS["nls-800"].cell_pitch, 6.22)
        self.assertEqual(dims.PRESETS["ukaaf-b008"].line_pitch, 10.0)

    def test_ada_values_are_midpoints_of_ranges(self):
        for key in dims.DIM_NAMES:
            lo, hi = dims.ADA_RANGES[key]
            self.assertAlmostEqual(getattr(ADA, key), (lo + hi) / 2, places=9)

    def test_ranges_inside_and_outside(self):
        self.assertTrue(all(row[4] == "inside" for row in dims.ada_report(ADA)))
        states = {row[0]: row[4] for row in dims.ada_report(dims.PRESETS["nls-800"])}
        self.assertEqual(states["base"], "outside")
        self.assertEqual(states["height"], "outside")
        self.assertEqual(states["line_pitch"], "inside")
        self.assertEqual(states["dot_pitch"], "inside")

    def test_brl005_unknown_preset_and_mix(self):
        self.assertEqual(code_of(dims.resolve, "nope"), "BRL005")
        self.assertEqual(code_of(dims.resolve, "ada-2010", {"base": 1.6}), "BRL005")

    def test_brl010_out_of_range(self):
        p = dims.resolve(None, {"base": 2.5})
        self.assertEqual(code_of(dims.validate, p, True), "BRL010")
        p = dims.resolve(None, None, {"max_cells": 41})
        self.assertEqual(code_of(dims.validate, p, False), "BRL010")

    def test_brl011_dots_touch(self):
        p = dims.resolve(None, {"base": 2.0, "dot_pitch": 2.3})
        self.assertEqual(code_of(dims.validate, p, True), "BRL011")

    def test_brl012_cells_run_together(self):
        p = dims.resolve(None, {"cell_pitch": 5.0, "base": 1.6, "dot_pitch": 2.5})
        self.assertEqual(code_of(dims.validate, p, True), "BRL012")

    def test_brl013_lines_too_close(self):
        p = dims.resolve(None, {"line_pitch": 8.0, "dot_pitch": 3.0})
        self.assertEqual(code_of(dims.validate, p, True), "BRL013")

    def test_brl014_taller_than_half_sphere(self):
        p = dims.resolve(None, {"base": 1.0, "height": 0.6})
        self.assertEqual(code_of(dims.validate, p, True), "BRL014")

    def test_presets_pass_validation(self):
        for p in dims.PRESETS.values():
            self.assertIsNone(code_of(dims.validate, p, False))

    def test_room_101_layout_numbers(self):
        layout = build_layout("Room 101", ADA)
        self.assertEqual(len(layout.dots), 23)
        self.assertEqual(layout.cells_max, 10)


if __name__ == "__main__":
    unittest.main()
