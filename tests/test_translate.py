import unittest

from braillelabel.braille import dots_report, to_unicode, translate
from braillelabel.errors import BrlError


def uni(text):
    return to_unicode(translate(text))


class TranslateTests(unittest.TestCase):
    def test_every_letter(self):
        table = dict(zip("abcdefghijklmnopqrstuvwxyz",
                         "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵"))
        for letter, cell in table.items():
            with self.subTest(letter=letter):
                self.assertEqual(uni(letter), cell)

    def test_digits(self):
        self.assertEqual(uni("1234567890"), "⠼⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚")

    def test_punctuation(self):
        self.assertEqual(uni(",.?!-':;"), "⠂⠲⠦⠖⠤⠄⠒⠆")

    def test_vector_a(self):
        self.assertEqual(uni("a"), "⠁")

    def test_vector_room_101(self):
        self.assertEqual(uni("Room 101"), "⠠⠗⠕⠕⠍⠀⠼⠁⠚⠁")

    def test_vector_exit(self):
        self.assertEqual(uni("EXIT"), "⠠⠠⠑⠭⠊⠞")

    def test_vector_3a(self):
        self.assertEqual(uni("3a"), "⠼⠉⠰⠁")

    def test_vector_2_point_5(self):
        self.assertEqual(uni("2.5"), "⠼⠃⠲⠑")

    def test_vector_hi(self):
        self.assertEqual(uni("Hi!"), "⠠⠓⠊⠖")

    def test_vector_1st(self):
        self.assertEqual(uni("1st"), "⠼⠁⠎⠞")

    def test_vector_well_known(self):
        self.assertEqual(uni("well-known"), "⠺⠑⠇⠇⠤⠅⠝⠕⠺⠝")

    def test_mixed_case_run_uses_single_capitals(self):
        self.assertEqual(uni("ExIT"), "⠠⠑⠭⠠⠊⠠⠞")

    def test_numeric_mode_rules(self):
        self.assertEqual(uni("1,000"), "⠼⠁⠂⠚⠚⠚")          # comma between digits stays numeric
        self.assertEqual(uni("5, 6"), "⠼⠑⠂⠀⠼⠋")           # comma before a space ends it
        self.assertEqual(uni("1-2"), "⠼⠁⠤⠼⠃")              # hyphen ends it
        self.assertEqual(uni("3A"), "⠼⠉⠠⠁")                # grade 1 indicator is for lowercase

    def test_dots_report(self):
        self.assertEqual(dots_report(translate("Hi")), "⠠ 6 | ⠓ 125 | ⠊ 24")

    def test_brl001_names_character_and_position(self):
        with self.assertRaises(BrlError) as ctx:
            translate("ab@c")
        self.assertEqual(ctx.exception.code, "BRL001")
        self.assertIn("'@'", ctx.exception.message)
        self.assertIn("position 3", ctx.exception.message)

    def test_brl001_rejects_non_ascii_and_tab(self):
        for text in ("café", "a\tb", "٣"):
            with self.subTest(text=text):
                with self.assertRaises(BrlError) as ctx:
                    translate(text)
                self.assertEqual(ctx.exception.code, "BRL001")

    def test_brl002_empty_and_spaces(self):
        for text in ("", "   "):
            with self.subTest(text=text):
                with self.assertRaises(BrlError) as ctx:
                    translate(text)
                self.assertEqual(ctx.exception.code, "BRL002")


if __name__ == "__main__":
    unittest.main()
