"""Offline Math Tutor engine tests, also collected by the normal pytest suite."""

import re
import unittest
from dataclasses import asdict
from inspect import signature
from random import Random

from sympy import Rational

from app.services.math_tutor_engine import (
    LEVELS,
    MAX_INPUT_LENGTH,
    MAX_TOKENS,
    UnsupportedEquation,
    _generate_exercise_with_rng,
    generate_exercise,
    parse_equation,
)


class MathTutorParserTests(unittest.TestCase):
    def test_supported_linear_forms_have_exact_roots(self) -> None:
        cases = {
            "2x + 4 = 16": Rational(6),
            "x/3 + 2 = 7": Rational(15),
            "(x + 3)/2 = 5": Rational(7),
            "2(x+1) = 4": Rational(1),
            "-2x = -12": Rational(6),
            "2x = 1": Rational(1, 2),
            "x = -3": Rational(-3),
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(parse_equation(source).root, expected)

    def test_precedence_and_permitted_unicode_normalization(self) -> None:
        self.assertEqual(parse_equation("2+3*x=17").root, Rational(5))
        self.assertEqual(parse_equation("−2×х=−12").root, Rational(6))
        self.assertEqual(
            parse_equation("−2×х=−12").normalized_tokens,
            parse_equation("-2*x=-12").normalized_tokens,
        )

    def test_input_is_one_fully_consumed_equality(self) -> None:
        for source in ("", "x", "x=", "=1", "x=1=2", "x=1 trailing", "x(2)=2", "(2)x=2"):
            with self.subTest(source=source):
                self.assert_unsupported(source)

    def test_unsafe_syntax_is_rejected_with_fixed_error(self) -> None:
        for source in (
            "x=1.5",
            "x^2=1",
            "x**2=1",
            "sin(x)=1",
            "x=1;print(1)",
            "y=1",
            "x=1e2",
            "x_1=1",
            "Х=1",  # unapproved Cyrillic uppercase lookalike
            "x＝1",  # fullwidth equals
            "x\n=1",
            "x=1=1",
        ):
            with self.subTest(source=source):
                self.assert_unsupported(source)

    def test_syntactic_x_dependence_blocks_nonlinear_and_denominator_forms(self) -> None:
        for source in (
            "x*x=4",
            "(x-x)*x=0",
            "1/x=2",
            "x/(x-x+1)=1",
            "x/0=1",
            "0=0",
            "0=1",
        ):
            with self.subTest(source=source):
                self.assert_unsupported(source)

    def test_each_resource_limit_is_enforced(self) -> None:
        cases = (
            "x=" + " " * 255 + "1",  # 258 characters
            "x" + "+0" * 50 + "=1",  # more than 100 tokens
            "(" * 13 + "x" + ")" * 13 + "=1",
            "x+1000001=1",
            "x+1000000*1000000=1",  # intermediate constant exceeds 10^9
        )
        for source in cases:
            with self.subTest(source=source):
                self.assert_unsupported(source)

    def test_limits_are_inclusive(self) -> None:
        self.assertEqual(parse_equation("(" * 12 + "x" + ")" * 12 + "=1").root, Rational(1))
        self.assertEqual(parse_equation("x+1000000*1000=1000000*1000").root, Rational(0))

    def assert_unsupported(self, source: str) -> None:
        with self.assertRaises(UnsupportedEquation) as captured:
            parse_equation(source)
        self.assertEqual(captured.exception.code, "unsupported")
        self.assertEqual(str(captured.exception), "unsupported equation")
        if source:
            self.assertNotIn(source, str(captured.exception))


class MathTutorGenerationTests(unittest.TestCase):
    def test_one_hundred_seeds_per_level_are_valid_and_reproducible(self) -> None:
        for level in LEVELS:
            forms: set[str] = set()
            for seed in range(100):
                with self.subTest(level=level, seed=seed):
                    exercise = _generate_exercise_with_rng(level, Random(seed))
                    replay = _generate_exercise_with_rng(level, Random(seed))
                    self.assertEqual(exercise.view, replay.view)
                    parsed = parse_equation(exercise.view.equation)
                    self.assertEqual(parsed.root, exercise._parsed.root)
                    self.assertEqual(parsed.root.q, 1)
                    self.assertLessEqual(len(exercise.view.equation), MAX_INPUT_LENGTH)
                    self.assertLessEqual(len(parsed.normalized_tokens), MAX_TOKENS)
                    forms.add(self._form(level, exercise.view.equation))
            self.assertEqual(len(forms), 2)

    def test_public_view_has_no_answer_fields_or_seed_argument(self) -> None:
        self.assertEqual(list(signature(generate_exercise).parameters), ["level"])
        exercise = generate_exercise()
        self.assertEqual(exercise.view.level, "standard")
        self.assertEqual(set(asdict(exercise.view)), {"level", "equation"})
        self.assertNotIn("root", repr(exercise.view))
        self.assertNotIn("answer", repr(exercise.view))
        self.assertNotIn("_parsed", repr(exercise))
        with self.assertRaisesRegex(ValueError, "unsupported exercise level"):
            generate_exercise("unknown")

    def _form(self, level: str, equation: str) -> str:
        if level == "basic":
            if re.fullmatch(r"x [+-] [1-9] = -?\d+", equation):
                return "shift"
            self.assertRegex(equation, r"^-?[2-5]x = -?\d+$")
            return "scale"
        if level == "standard":
            if re.fullmatch(r"x/[2-5] [+-] [1-9] = -?\d+", equation):
                return "divide"
            self.assertRegex(equation, r"^-?[2-5]x [+-] [1-9] = -?\d+$")
            return "affine"
        if equation.startswith("("):
            self.assertRegex(equation, r"^\(x \+ \d+\)/[2-5] = -?\d+$")
            return "fraction"
        self.assertRegex(equation, r"^[2-5]x [+-] [1-9] = -?[1-3]x [+-] \d+$")
        return "both_sides"


if __name__ == "__main__":
    unittest.main()
