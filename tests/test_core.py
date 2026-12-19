import itertools
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from core import Recognizer, Solver, feedback, resource


def reference_feedback(guess, answer):
    """Independent position assignment used to verify duplicate allocation."""
    used = set()
    marks = [0] * len(guess)
    for i, letter in enumerate(guess):
        if answer[i] == letter:
            marks[i] = 2
            used.add(i)
    for i, letter in enumerate(guess):
        if marks[i] == 2:
            continue
        matches = [j for j, value in enumerate(answer) if j not in used and value == letter]
        if matches:
            marks[i] = 1
            used.add(matches[0])
    return marks


SAMPLE_ROWS = [
    ("AUTHORIZED", [1, 1, 1, 0, 0, 1, 1, 0, 0, 1]),
    ("MEITNERIUM", [0, 0, 1, 1, 1, 0, 2, 2, 1, 0]),
    ("TERRACOTTA", [1, 0, 1, 0, 1, 0, 0, 0, 0, 0]),
]


class FeedbackTests(unittest.TestCase):
    def test_repeated_letters(self):
        self.assertEqual(feedback("ALLEY", "APPLE"), [2, 1, 0, 1, 0])
        self.assertEqual(feedback("EERIE", "EAGLE"), [2, 0, 0, 0, 2])
        self.assertEqual(feedback("ABBEY", "BABEL"), [1, 1, 2, 2, 0])

    def test_exhaustive_small_alphabet(self):
        words = ["".join(chars) for chars in itertools.product("ABC", repeat=4)]
        for guess in words:
            for answer in words:
                self.assertEqual(feedback(guess, answer), reference_feedback(guess, answer))


class SolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.solver = Solver()

    def test_supplied_example(self):
        self.assertEqual(self.solver.solve(10, SAMPLE_ROWS), [("INDUSTRIAL", 4.71)])

    def test_lengths_five_to_ten_against_brute_force(self):
        for length in range(5, 11):
            pool = self.solver.words[str(length)]
            answer = next(word for word, score in pool if score >= 4.0)
            guesses = [pool[len(pool) // 5][0], pool[len(pool) // 2][0], pool[-1][0]]
            rows = [(guess, reference_feedback(guess, answer)) for guess in guesses]
            expected = {
                word for word, _ in pool
                if all(reference_feedback(guess, word) == marks for guess, marks in rows)
            }
            actual = {word for word, _ in self.solver.solve(length, rows)}
            with self.subTest(length=length):
                self.assertEqual(actual, expected)
                self.assertIn(answer, actual)

    def test_common_filter_keeps_industrial(self):
        self.assertEqual(self.solver.solve(10, SAMPLE_ROWS, common=True), [("INDUSTRIAL", 4.71)])

    def test_conflicting_greens_have_no_answer(self):
        self.assertEqual(self.solver.solve(5, [("APPLE", [2]*5), ("AMPLE", [2]*5)]), [])

    def test_custom_dictionary(self):
        solver = Solver()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.txt"
            path.write_text("APPLE,alphabet\nIndustrial;testword;xx;abcdé\n", encoding="utf-8")
            self.assertEqual(solver.import_words(path), 4)
        self.assertIn("TESTWORD", solver.custom)
        self.assertNotIn("ABCDÉ", solver.custom)


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recognizer = Recognizer()

    def test_original_screenshot(self):
        with Image.open(resource("sample.png")) as image:
            board = self.recognizer.read(image)
        self.assertEqual(board.length, 10)
        rows = [("".join(tile.letter for tile in row), [tile.mark for tile in row]) for row in board.rows]
        self.assertEqual(rows, SAMPLE_ROWS)
        self.assertEqual(Solver().solve(10, rows), [("INDUSTRIAL", 4.71)])

    def test_without_windows_english_ocr(self):
        from unittest.mock import patch
        with patch("core.OcrEngine", None), Image.open(resource("sample.png")) as image:
            board = self.recognizer.read(image)
        rows = [("".join(tile.letter for tile in row), [tile.mark for tile in row]) for row in board.rows]
        self.assertEqual(rows, SAMPLE_ROWS)
        self.assertTrue(board.warnings)

    def test_blank_image_has_actionable_error(self):
        with self.assertRaises(ValueError):
            self.recognizer.read(Image.new("RGB", (300, 300), "white"))

    def test_wrong_selected_length_is_rejected(self):
        with Image.open(resource("sample.png")) as image, self.assertRaises(ValueError):
            self.recognizer.read(image, length=5)


if __name__ == "__main__":
    unittest.main()
