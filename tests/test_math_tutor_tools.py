"""Offline tests of the typed, read-only Math Tutor tool handlers."""

import unittest
from unittest.mock import patch

from app.core.llm import LLMToolCall, LLMToolDefinition
from app.services import math_tutor_tools as tools
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation
from app.services.math_tutor_tools import (
    ANALYZE_EQUATION_TOOL,
    ANALYZE_EQUATION_TOOL_NAME,
    CHECK_SOLUTION_TOOL,
    CHECK_SOLUTION_TOOL_NAME,
    EQUATION_CATEGORIES,
    MATH_TOOL_NAMES,
    MATH_TOOLS,
    QUESTION_TURN_TOOL_NAMES,
    QUESTION_TURN_TOOLS,
    STEP_VERDICTS,
    VALIDATE_STEP_TOOL,
    VALIDATE_STEP_TOOL_NAME,
    MathToolContext,
    MathToolRejected,
    analyze_equation,
    check_solution,
    execute_math_tool,
    execute_question_tool,
    validate_step,
)


def _context(equation: str = "2x + 4 = 16") -> MathToolContext:
    exercise = GeneratedExercise(
        ExerciseView("standard", equation),
        parse_equation(equation),
    )
    return MathToolContext(exercise=exercise, current_equation=equation)


def _call(
    name: str = ANALYZE_EQUATION_TOOL_NAME,
    arguments: str = "{}",
    call_id: str = "call_1",
) -> LLMToolCall:
    return LLMToolCall(call_id=call_id, name=name, arguments=arguments)


def _profile(category: str, **flags: bool) -> dict[str, object]:
    return {
        "category": category,
        "fractions": flags.get("fractions", False),
        "parentheses": flags.get("parentheses", False),
        "variable_both_sides": flags.get("variable_both_sides", False),
        "negative": flags.get("negative", False),
    }


TWO_STEP_PROFILE = _profile("two_step")


class MathToolDefinitionTests(unittest.TestCase):
    def test_exactly_three_tools_with_strict_empty_object_schemas(self) -> None:
        self.assertEqual(len(MATH_TOOLS), 3)
        self.assertEqual(
            {tool.name for tool in MATH_TOOLS},
            {
                ANALYZE_EQUATION_TOOL_NAME,
                VALIDATE_STEP_TOOL_NAME,
                CHECK_SOLUTION_TOOL_NAME,
            },
        )
        self.assertEqual(
            MATH_TOOL_NAMES,
            {
                ANALYZE_EQUATION_TOOL_NAME,
                VALIDATE_STEP_TOOL_NAME,
                CHECK_SOLUTION_TOOL_NAME,
            },
        )
        for tool in MATH_TOOLS:
            with self.subTest(tool=tool.name):
                self.assertIsInstance(tool, LLMToolDefinition)
                self.assertEqual(
                    tool.parameters,
                    {
                        "type": "object",
                        "properties": {},
                        "required": [],
                        "additionalProperties": False,
                    },
                )
        self.assertEqual(MATH_TOOLS, (
            ANALYZE_EQUATION_TOOL,
            VALIDATE_STEP_TOOL,
            CHECK_SOLUTION_TOOL,
        ))

    def test_question_turns_offer_only_analyze_equation(self) -> None:
        self.assertEqual(QUESTION_TURN_TOOLS, (ANALYZE_EQUATION_TOOL,))
        self.assertEqual(QUESTION_TURN_TOOL_NAMES, {ANALYZE_EQUATION_TOOL_NAME})


class MathToolHandlerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.context = _context()

    def test_analyze_equation_reports_only_safe_categories(self) -> None:
        cases = {
            "x + 5 = 12": "one_step_add_sub",
            "x - 5 = 12": "one_step_add_sub",
            "5 + x = 12": "one_step_add_sub",
            "2x = 12": "one_step_mul_div",
            "-2x = -12": "one_step_mul_div",
            "2x + 4 = 16": "two_step",
            "3x + 2 = x + 12": "variable_both_sides",
            "(x + 3)/2 = 5": "grouped_fraction",
            "x/3 + 2 = 7": "fraction_term",
            "x + x = 10": "other_linear",
            "x = 6": "other_linear",
        }
        for equation, expected in cases.items():
            with self.subTest(equation=equation):
                report = analyze_equation(_context(equation))
                self.assertEqual(
                    set(report),
                    {"category", "fractions", "parentheses", "variable_both_sides", "negative"},
                )
                self.assertEqual(report["category"], expected)
                self.assertIn(report["category"], EQUATION_CATEGORIES)
                for flag in ("fractions", "parentheses", "variable_both_sides", "negative"):
                    self.assertIsInstance(report[flag], bool)

    def test_analyze_equation_reports_bounded_structural_flags(self) -> None:
        cases = {
            "x + 5 = 12": _profile("one_step_add_sub"),
            "x - 5 = 12": _profile("one_step_add_sub", negative=True),
            "2x = 12": _profile("one_step_mul_div"),
            "-2x = -12": _profile("one_step_mul_div", negative=True),
            "2x + 4 = 16": TWO_STEP_PROFILE,
            "3x + 2 = x + 12": _profile("variable_both_sides", variable_both_sides=True),
            "(x + 3)/2 = 5": _profile("grouped_fraction", fractions=True, parentheses=True),
            "x/3 + 2 = 7": _profile("fraction_term", fractions=True),
            "x + x = 10": _profile("other_linear"),
        }
        for equation, expected in cases.items():
            with self.subTest(equation=equation):
                self.assertEqual(analyze_equation(_context(equation)), expected)

    def test_analyze_equation_unsupported_shape_uses_safe_conservative_profile(self) -> None:
        context = MathToolContext(
            exercise=self.context.exercise,
            current_equation="x/0 = 1",
        )
        self.assertEqual(analyze_equation(context), _profile("other_linear"))

    def test_analyze_equation_result_has_no_equation_coefficients_or_root(self) -> None:
        report = analyze_equation(self.context)
        self.assertEqual(report, TWO_STEP_PROFILE)
        rendered = repr(report)
        for secret in ("2x", "16", "6", "root", "coefficient"):
            self.assertNotIn(secret, rendered)
        self.assertNotIn("16", str(report.values()))
        self.assertFalse(any(character.isdigit() for character in rendered))

    def test_validate_step_reports_only_bounded_verdicts(self) -> None:
        cases = {
            "4x = 24": "accepted",
            "2x = 20": "incorrect",
            "bad private syntax": "unsupported",
            "2x+4=16": "no_progress",
            "x = 6": "solved",
        }
        for proposed, expected in cases.items():
            with self.subTest(proposed=proposed):
                report = validate_step(self.context, proposed)
                self.assertEqual(set(report), {"verdict"})
                self.assertEqual(report["verdict"], expected)
                self.assertIn(report["verdict"], STEP_VERDICTS)
                self.assertNotIn("accepted_equation", report)
                self.assertNotIn("completed", report)

    def test_check_solution_reports_only_final_form_and_verified_booleans(self) -> None:
        cases = {
            "x = 6": (True, True),
            "6 = x": (True, True),
            "x = -6": (True, False),
            "4x = 24": (False, False),
            "x = 12/2": (False, False),
            "not math": (False, False),
        }
        for proposed, expected in cases.items():
            with self.subTest(proposed=proposed):
                report = check_solution(self.context, proposed)
                self.assertEqual(set(report), {"final_form", "verified"})
                self.assertEqual(
                    (report["final_form"], report["verified"]),
                    expected,
                )
                self.assertIsInstance(report["final_form"], bool)
                self.assertIsInstance(report["verified"], bool)

    def test_reports_do_not_expose_next_equality_or_root(self) -> None:
        validate_report = validate_step(self.context, "4x = 24")
        check_report = check_solution(self.context, "x = 6")
        for report in (validate_report, check_report):
            rendered = repr(report)
            for secret in ("4x", "24", "x = 6", "= 6", "6"):
                self.assertNotIn(secret, rendered)


class MathToolExecutionSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.context = _context()

    def test_empty_object_arguments_are_accepted_with_whitespace(self) -> None:
        for arguments in ("{}", " { } ", "\n{}\t"):
            with self.subTest(arguments=arguments):
                report = execute_math_tool(_call(arguments=arguments), self.context)
                self.assertEqual(report, TWO_STEP_PROFILE)
                question_report = execute_question_tool(
                    _call(arguments=arguments), self.context
                )
                self.assertEqual(question_report, TWO_STEP_PROFILE)

    def test_approved_step_tools_run_with_server_supplied_step(self) -> None:
        validate_report = execute_math_tool(
            _call(VALIDATE_STEP_TOOL_NAME),
            self.context,
            proposed_equation="4x = 24",
        )
        self.assertEqual(validate_report, {"verdict": "accepted"})
        check_report = execute_math_tool(
            _call(CHECK_SOLUTION_TOOL_NAME),
            self.context,
            proposed_equation="x = 6",
        )
        self.assertEqual(check_report, {"final_form": True, "verified": True})

    def test_unknown_and_unapproved_tools_are_rejected_before_any_handler(self) -> None:
        with (
            patch.object(tools, "analyze_equation", side_effect=AssertionError),
            patch.object(tools, "validate_step", side_effect=AssertionError),
            patch.object(tools, "check_solution", side_effect=AssertionError),
        ):
            with self.assertRaises(MathToolRejected):
                execute_math_tool(_call("delete_session"), self.context)
            with self.assertRaises(MathToolRejected):
                execute_question_tool(
                    _call(VALIDATE_STEP_TOOL_NAME),
                    self.context,
                )
            with self.assertRaises(MathToolRejected):
                execute_question_tool(
                    _call(CHECK_SOLUTION_TOOL_NAME),
                    self.context,
                )
            with self.assertRaises(MathToolRejected):
                execute_math_tool(
                    _call(VALIDATE_STEP_TOOL_NAME),
                    self.context,
                    proposed_equation="4x = 24",
                    allowed_tools=QUESTION_TURN_TOOL_NAMES,
                )

    def test_malformed_non_object_or_non_empty_arguments_are_rejected(self) -> None:
        invalid_arguments = (
            "",
            "   ",
            "{",
            "not json",
            "{} {}",
            "[]",
            "null",
            "123",
            '"text"',
            "true",
            '{"equation": "2x = 12"}',
            '{"step": "x = 6"}',
            '{"session_id": "abc"}',
            '{"root": 6}',
            '{"x": 1}',
            '{"": null}',
        )
        with (
            patch.object(tools, "analyze_equation", side_effect=AssertionError),
            patch.object(tools, "validate_step", side_effect=AssertionError),
            patch.object(tools, "check_solution", side_effect=AssertionError),
        ):
            for arguments in invalid_arguments:
                with self.subTest(arguments=arguments):
                    with self.assertRaises(MathToolRejected):
                        execute_math_tool(_call(arguments=arguments), self.context)
                    with self.assertRaises(MathToolRejected):
                        execute_question_tool(
                            _call(arguments=arguments),
                            self.context,
                        )

    def test_step_tools_require_server_supplied_step_before_running(self) -> None:
        with (
            patch.object(tools, "validate_step", side_effect=AssertionError),
            patch.object(tools, "check_solution", side_effect=AssertionError),
        ):
            for name in (VALIDATE_STEP_TOOL_NAME, CHECK_SOLUTION_TOOL_NAME):
                with self.subTest(name=name):
                    with self.assertRaises(MathToolRejected):
                        execute_math_tool(_call(name), self.context)
                    with self.assertRaises(MathToolRejected):
                        execute_math_tool(
                            _call(name), self.context, proposed_equation=None
                        )

    def test_repeated_approved_calls_stay_bounded_and_read_only(self) -> None:
        before = (
            self.context.current_equation,
            self.context.exercise.view,
            self.context.exercise._parsed,
        )
        first = execute_question_tool(_call(), self.context)
        first["category"] = "mutated"
        second = execute_question_tool(_call(), self.context)
        self.assertEqual(second, TWO_STEP_PROFILE)
        self.assertNotIn("6", repr(second))
        self.assertNotIn("root", repr(second))
        self.assertNotIn("_parsed", repr(self.context))
        after = (
            self.context.current_equation,
            self.context.exercise.view,
            self.context.exercise._parsed,
        )
        self.assertEqual(before, after)
        direct_first = validate_step(self.context, "4x = 24")
        direct_second = validate_step(self.context, "4x = 24")
        self.assertEqual(direct_first, direct_second)


if __name__ == "__main__":
    unittest.main()
