"""Typed, read-only Math Tutor tools over deterministic engine data.

The three tools accept no model-supplied arguments: the authorized session,
its current accepted equality and the learner's actual submitted step are
server context. Every handler is a pure function of that context, returns only
a bounded report and never exposes the private root, coefficients, an accepted
or evaluated next equality or a full solution.

Model-selected calls are untrusted input. A caller validates the tool name
against the per-turn allowlist and the raw argument string against the strict
empty-object schema before any handler runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Final

from app.core.llm import LLMToolCall, LLMToolDefinition
from app.services.math_tutor_engine import (
    GeneratedExercise,
    UnsupportedEquation,
    check_step,
    parse_equation,
)

ANALYZE_EQUATION_TOOL_NAME: Final = "analyze_equation"
VALIDATE_STEP_TOOL_NAME: Final = "validate_step"
CHECK_SOLUTION_TOOL_NAME: Final = "check_solution"

EQUATION_CATEGORIES: Final = frozenset(
    {
        "one_step_add_sub",
        "one_step_mul_div",
        "two_step",
        "variable_both_sides",
        "grouped_fraction",
        "fraction_term",
        "other_linear",
    }
)
STEP_VERDICTS: Final = frozenset(
    {"accepted", "incorrect", "unsupported", "no_progress", "solved"}
)

_EMPTY_OBJECT_SCHEMA: Final = {
    "type": "object",
    "properties": {},
    "required": [],
    "additionalProperties": False,
}

ANALYZE_EQUATION_TOOL: Final = LLMToolDefinition(
    name=ANALYZE_EQUATION_TOOL_NAME,
    description=(
        "Report only a safe pedagogical category and boolean structural flags "
        "for the authorized session's current equation. Accepts no arguments."
    ),
    parameters=_EMPTY_OBJECT_SCHEMA,
)
VALIDATE_STEP_TOOL: Final = LLMToolDefinition(
    name=VALIDATE_STEP_TOOL_NAME,
    description=(
        "Report only the bounded verdict for the learner's actual submitted step. "
        "Accepts no arguments."
    ),
    parameters=_EMPTY_OBJECT_SCHEMA,
)
CHECK_SOLUTION_TOOL: Final = LLMToolDefinition(
    name=CHECK_SOLUTION_TOOL_NAME,
    description=(
        "Report only final-form and verified status for the learner's actual "
        "submitted step. Accepts no arguments."
    ),
    parameters=_EMPTY_OBJECT_SCHEMA,
)

MATH_TOOLS: Final = (
    ANALYZE_EQUATION_TOOL,
    VALIDATE_STEP_TOOL,
    CHECK_SOLUTION_TOOL,
)
QUESTION_TURN_TOOLS: Final = (ANALYZE_EQUATION_TOOL,)
MATH_TOOL_NAMES: Final = frozenset(
    {
        ANALYZE_EQUATION_TOOL_NAME,
        VALIDATE_STEP_TOOL_NAME,
        CHECK_SOLUTION_TOOL_NAME,
    }
)
QUESTION_TURN_TOOL_NAMES: Final = frozenset({ANALYZE_EQUATION_TOOL_NAME})


@dataclass(frozen=True, slots=True)
class MathToolContext:
    """Server-owned context for Math tool handlers; never model arguments."""

    exercise: GeneratedExercise = field(repr=False)
    current_equation: str


class MathToolRejected(Exception):
    """A selected Math tool call was rejected before any handler ran."""

    def __init__(self) -> None:
        super().__init__("The math tool call was rejected")


def analyze_equation(context: MathToolContext) -> dict[str, object]:
    """Return only safe shape metadata for the current accepted equality."""
    return equation_profile(context.current_equation)


def equation_category(equation: str) -> str:
    """Return only the fixed vocabulary category for one equation."""
    profile = equation_profile(equation)
    category = profile["category"]
    return category if isinstance(category, str) else "other_linear"


def equation_profile(equation: str) -> dict[str, object]:
    """Return only a fixed category and boolean structural flags."""
    try:
        tokens = parse_equation(equation).normalized_tokens
    except UnsupportedEquation:
        return _profile("other_linear", ())
    return _profile(_safe_category(tokens), tokens)


def _profile(category: str, tokens: tuple[str, ...]) -> dict[str, object]:
    if not tokens:
        return {
            "category": category,
            "fractions": False,
            "parentheses": False,
            "variable_both_sides": False,
            "negative": False,
        }
    equals_index = tokens.index("=")
    left = tokens[:equals_index]
    right = tokens[equals_index + 1 :]
    return {
        "category": category,
        "fractions": "/" in tokens,
        "parentheses": "(" in tokens or ")" in tokens,
        "variable_both_sides": "x" in left and "x" in right,
        "negative": "-" in tokens,
    }


def validate_step(context: MathToolContext, proposed_equation: str) -> dict[str, object]:
    """Return only the bounded verdict code for the actual submitted step."""
    return {"verdict": _step_verdict(context, proposed_equation)}


def check_solution(context: MathToolContext, proposed_equation: str) -> dict[str, object]:
    """Return only final-form and verified booleans for the submitted step."""
    return {
        "final_form": _is_final_form_equation(proposed_equation),
        "verified": _step_verdict(context, proposed_equation) == "solved",
    }


def execute_math_tool(
    call: LLMToolCall,
    context: MathToolContext,
    *,
    proposed_equation: str | None = None,
    allowed_tools: frozenset[str] = MATH_TOOL_NAMES,
) -> dict[str, object]:
    """Validate one selected call and run its approved handler.

    The tool name, per-turn allowlist and strict empty-object arguments are
    checked before any handler runs. The submitted step is server context and
    is required for the two step tools.
    """
    if not isinstance(call, LLMToolCall):
        raise MathToolRejected()
    if call.name not in allowed_tools or call.name not in MATH_TOOL_NAMES:
        raise MathToolRejected()
    _require_empty_arguments(call.arguments)
    if call.name == ANALYZE_EQUATION_TOOL_NAME:
        return analyze_equation(context)
    if not isinstance(proposed_equation, str):
        raise MathToolRejected()
    if call.name == VALIDATE_STEP_TOOL_NAME:
        return validate_step(context, proposed_equation)
    if call.name == CHECK_SOLUTION_TOOL_NAME:
        return check_solution(context, proposed_equation)
    raise MathToolRejected()


def execute_question_tool(
    call: LLMToolCall,
    context: MathToolContext,
) -> dict[str, object]:
    """Execute only the one tool approved for question turns."""
    return execute_math_tool(call, context, allowed_tools=QUESTION_TURN_TOOL_NAMES)


def _require_empty_arguments(arguments: str) -> None:
    if not isinstance(arguments, str):
        raise MathToolRejected()
    try:
        parsed = json.loads(arguments)
    except (json.JSONDecodeError, RecursionError, TypeError):
        raise MathToolRejected() from None
    if not isinstance(parsed, dict) or parsed:
        raise MathToolRejected()


def _step_verdict(context: MathToolContext, proposed_equation: str) -> str:
    try:
        verdict = check_step(context.exercise, context.current_equation, proposed_equation)
    except UnsupportedEquation:
        return "unsupported"
    if verdict.code not in STEP_VERDICTS:
        return "unsupported"
    return verdict.code


def _is_final_form_equation(equation: str) -> bool:
    try:
        tokens = parse_equation(equation).normalized_tokens
    except UnsupportedEquation:
        return False
    equals_index = tokens.index("=")
    left = tokens[:equals_index]
    right = tokens[equals_index + 1 :]
    return (left == ("x",) and _is_signed_literal_tokens(right)) or (
        right == ("x",) and _is_signed_literal_tokens(left)
    )


def _safe_category(tokens: tuple[str, ...]) -> str:
    if "(" in tokens and "/" in tokens:
        return "grouped_fraction"
    if "/" in tokens:
        return "fraction_term"
    equals_index = tokens.index("=")
    left = tokens[:equals_index]
    right = tokens[equals_index + 1 :]
    x_left = "x" in left
    x_right = "x" in right
    if x_left and x_right:
        return "variable_both_sides"
    if not x_left and not x_right:
        return "other_linear"
    x_side, constant_side = (left, right) if x_left else (right, left)
    if not _is_signed_literal_tokens(constant_side):
        return "other_linear"
    if x_side.count("x") != 1:
        return "other_linear"
    if "(" in x_side or ")" in x_side:
        return "two_step"
    if _is_one_step_add_sub(x_side):
        return "one_step_add_sub"
    if _is_one_step_mul_div(x_side):
        return "one_step_mul_div"
    if _is_two_step(x_side):
        return "two_step"
    return "other_linear"


def _is_signed_literal_tokens(tokens: tuple[str, ...]) -> bool:
    return bool(tokens) and tokens[-1].isdigit() and all(
        token in ("+", "-") for token in tokens[:-1]
    )


def _is_one_step_add_sub(tokens: tuple[str, ...]) -> bool:
    if len(tokens) >= 3 and tokens[0] == "x" and tokens[1] in ("+", "-"):
        return _is_signed_literal_tokens(tokens[2:])
    if len(tokens) >= 3 and tokens[-1] == "x" and tokens[-2] == "+":
        return _is_signed_literal_tokens(tokens[:-2])
    return False


def _is_one_step_mul_div(tokens: tuple[str, ...]) -> bool:
    if not tokens:
        return False
    if tokens in (("-", "x"), ("+", "x")):
        return True
    if tokens[-1] == "x" and _is_signed_literal_tokens(tokens[:-1]):
        return True
    if tokens[0] == "x" and len(tokens) >= 3 and tokens[1] == "*":
        return _is_signed_literal_tokens(tokens[2:])
    if (
        len(tokens) >= 3
        and tokens[-2] == "*"
        and tokens[-1] == "x"
        and _is_signed_literal_tokens(tokens[:-2])
    ):
        return True
    return False


def _is_two_step(tokens: tuple[str, ...]) -> bool:
    for index, token in enumerate(tokens):
        if index == 0 or token not in ("+", "-"):
            continue
        if tokens[index - 1] in ("+", "-", "*", "/"):
            continue
        left = tokens[:index]
        right = tokens[index + 1 :]
        if _is_coefficient_term(left) and _is_signed_literal_tokens(right):
            return True
        if token == "+" and _is_signed_literal_tokens(left) and _is_coefficient_term(right):
            return True
    return False


def _is_coefficient_term(tokens: tuple[str, ...]) -> bool:
    return bool(tokens) and "x" in tokens and _is_one_step_mul_div(tokens)
