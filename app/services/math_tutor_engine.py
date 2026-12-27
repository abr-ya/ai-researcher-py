"""Bounded, exact parser for Math Tutor's one-variable linear equalities.

Learner text is tokenized into a deliberately small AST. Only validated integer
literals reach SymPy's exact number constructors; no symbolic text parser runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random, SystemRandom

from sympy import Rational

MAX_INPUT_LENGTH = 256
MAX_TOKENS = 100
MAX_NESTING = 12
MAX_LITERAL_ABS = 10**6
MAX_INTERMEDIATE_ABS = 10**9

_NORMALIZE = str.maketrans({"−": "-", "×": "*", "х": "x"})
_DIGITS = frozenset("0123456789")
_OPERATORS = frozenset("+-*/()=")


class UnsupportedEquation(ValueError):
    """A fixed, safe failure for invalid or over-budget learner input."""

    code = "unsupported"

    def __init__(self) -> None:
        super().__init__("unsupported equation")


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    value: str


@dataclass(frozen=True, slots=True)
class _Literal:
    value: int


@dataclass(frozen=True, slots=True)
class _Variable:
    pass


@dataclass(frozen=True, slots=True)
class _Group:
    operand: _Expression


@dataclass(frozen=True, slots=True)
class _Unary:
    operator: str
    operand: _Expression


@dataclass(frozen=True, slots=True)
class _Binary:
    operator: str
    left: _Expression
    right: _Expression


type _Expression = _Literal | _Variable | _Group | _Unary | _Binary


@dataclass(frozen=True, slots=True)
class ParsedEquation:
    """Internal equation value; its exact root must never enter a learner DTO."""

    left: _Expression
    right: _Expression
    normalized_tokens: tuple[str, ...]
    coefficient: Rational
    constant: Rational
    root: Rational


@dataclass(frozen=True, slots=True)
class _Linear:
    coefficient: Rational
    constant: Rational
    depends_on_x: bool


def parse_equation(source: str) -> ParsedEquation:
    """Parse one uniquely solvable equality or raise a fixed safe error."""
    tokens = _tokenize(source)
    parser = _Parser(tokens)
    left, right = parser.parse()
    left_value = _evaluate(left)
    right_value = _evaluate(right)
    coefficient = left_value.coefficient - right_value.coefficient
    constant = left_value.constant - right_value.constant
    _check_number(coefficient)
    _check_number(constant)
    if coefficient == 0:
        raise UnsupportedEquation()
    root = -constant / coefficient
    _check_number(root)
    return ParsedEquation(
        left=left,
        right=right,
        normalized_tokens=tuple(token.value for token in tokens),
        coefficient=coefficient,
        constant=constant,
        root=root,
    )


def _tokenize(source: str) -> tuple[_Token, ...]:
    if not isinstance(source, str) or len(source) > MAX_INPUT_LENGTH:
        raise UnsupportedEquation()
    normalized = source.translate(_NORMALIZE)
    tokens: list[_Token] = []
    index = 0
    while index < len(normalized):
        char = normalized[index]
        if char in " \t":
            index += 1
            continue
        if char in _DIGITS:
            end = index + 1
            while end < len(normalized) and normalized[end] in _DIGITS:
                end += 1
            literal = int(normalized[index:end])
            if literal > MAX_LITERAL_ABS:
                raise UnsupportedEquation()
            tokens.append(_Token("integer", str(literal)))
            index = end
        elif char == "x":
            tokens.append(_Token("variable", char))
            index += 1
        elif char in _OPERATORS:
            tokens.append(_Token("operator", char))
            index += 1
        else:
            raise UnsupportedEquation()
        if len(tokens) > MAX_TOKENS:
            raise UnsupportedEquation()
    return tuple(tokens)


class _Parser:
    def __init__(self, tokens: tuple[_Token, ...]) -> None:
        self.tokens = tokens
        self.position = 0
        self.nesting = 0

    def parse(self) -> tuple[_Expression, _Expression]:
        left = self._sum()
        self._expect("=")
        right = self._sum()
        if self._peek() is not None:
            raise UnsupportedEquation()
        return left, right

    def _peek(self) -> _Token | None:
        if self.position >= len(self.tokens):
            return None
        return self.tokens[self.position]

    def _take(self) -> _Token:
        token = self._peek()
        if token is None:
            raise UnsupportedEquation()
        self.position += 1
        return token

    def _expect(self, value: str) -> None:
        if self._take().value != value:
            raise UnsupportedEquation()

    def _sum(self) -> _Expression:
        left = self._product()
        while (token := self._peek()) is not None and token.value in ("+", "-"):
            operator = self._take().value
            left = _Binary(operator, left, self._product())
        return left

    def _product(self) -> _Expression:
        left = self._unary()
        while (token := self._peek()) is not None:
            if token.value in ("*", "/"):
                operator = self._take().value
                left = _Binary(operator, left, self._unary())
            elif _is_signed_literal(left) and (token.kind == "variable" or token.value == "("):
                left = _Binary("*", left, self._unary())
            else:
                break
        return left

    def _unary(self) -> _Expression:
        token = self._peek()
        if token is not None and token.value in ("+", "-"):
            return _Unary(self._take().value, self._unary())
        return self._primary()

    def _primary(self) -> _Expression:
        token = self._take()
        if token.kind == "integer":
            return _Literal(int(token.value))
        if token.kind == "variable":
            return _Variable()
        if token.value == "(":
            if self.nesting >= MAX_NESTING:
                raise UnsupportedEquation()
            self.nesting += 1
            expression = self._sum()
            self._expect(")")
            self.nesting -= 1
            return _Group(expression)
        raise UnsupportedEquation()


def _is_signed_literal(expression: _Expression) -> bool:
    if isinstance(expression, _Literal):
        return True
    if isinstance(expression, _Unary):
        return _is_signed_literal(expression.operand)
    return False


def _evaluate(expression: _Expression) -> _Linear:
    if isinstance(expression, _Literal):
        result = _Linear(Rational(0), Rational(expression.value), False)
    elif isinstance(expression, _Variable):
        result = _Linear(Rational(1), Rational(0), True)
    elif isinstance(expression, _Group):
        result = _evaluate(expression.operand)
    elif isinstance(expression, _Unary):
        operand = _evaluate(expression.operand)
        sign = -1 if expression.operator == "-" else 1
        result = _Linear(
            sign * operand.coefficient, sign * operand.constant, operand.depends_on_x
        )
    else:
        left = _evaluate(expression.left)
        right = _evaluate(expression.right)
        if expression.operator == "+":
            result = _Linear(
                left.coefficient + right.coefficient,
                left.constant + right.constant,
                left.depends_on_x or right.depends_on_x,
            )
        elif expression.operator == "-":
            result = _Linear(
                left.coefficient - right.coefficient,
                left.constant - right.constant,
                left.depends_on_x or right.depends_on_x,
            )
        elif expression.operator == "*":
            if left.depends_on_x and right.depends_on_x:
                raise UnsupportedEquation()
            result = _Linear(
                left.coefficient * right.constant + right.coefficient * left.constant,
                left.constant * right.constant,
                left.depends_on_x or right.depends_on_x,
            )
        else:
            if right.depends_on_x or right.constant == 0:
                raise UnsupportedEquation()
            result = _Linear(
                left.coefficient / right.constant,
                left.constant / right.constant,
                left.depends_on_x,
            )
    _check_number(result.coefficient)
    _check_number(result.constant)
    return result


def _check_number(number: Rational) -> None:
    numerator, denominator = number.as_numer_denom()
    if abs(int(numerator)) > MAX_INTERMEDIATE_ABS or abs(int(denominator)) > MAX_INTERMEDIATE_ABS:
        raise UnsupportedEquation()


LEVELS = ("basic", "standard", "challenge")
_SMALL_NONZERO_COEFFICIENTS = (-5, -4, -3, -2, 2, 3, 4, 5)
_SMALL_NONZERO_OFFSETS = tuple(value for value in range(-9, 10) if value != 0)


@dataclass(frozen=True, slots=True)
class ExerciseView:
    """The only generated exercise fields intended for a learner response."""

    level: str
    equation: str


@dataclass(frozen=True, slots=True)
class GeneratedExercise:
    """Server-owned state; `_parsed` contains the private verified root."""

    view: ExerciseView
    _parsed: ParsedEquation = field(repr=False)


@dataclass(frozen=True, slots=True)
class StepVerdict:
    """Learner-safe result; a missing accepted equation keeps current state intact."""

    code: str
    accepted_equation: str | None = None
    completed: bool = False


def check_step(
    exercise: GeneratedExercise, current_equation: str, proposed_equation: str
) -> StepVerdict:
    """Judge a learner equality against the exercise's private exact solution."""
    try:
        proposed = parse_equation(proposed_equation)
    except UnsupportedEquation:
        return StepVerdict("unsupported")
    if proposed.root != exercise._parsed.root:
        return StepVerdict("incorrect")
    current = parse_equation(current_equation)
    if proposed.normalized_tokens == current.normalized_tokens:
        return StepVerdict("no_progress")
    if _is_final_form(proposed):
        return StepVerdict("solved", proposed_equation, True)
    return StepVerdict("accepted", proposed_equation)


def _is_final_form(equation: ParsedEquation) -> bool:
    return (
        isinstance(equation.left, _Variable) and _is_signed_literal(equation.right)
    ) or (
        isinstance(equation.right, _Variable) and _is_signed_literal(equation.left)
    )


def generate_exercise(level: str = "standard") -> GeneratedExercise:
    """Create a fresh server-owned exercise without caller-controlled randomness."""
    return _generate_exercise_with_rng(level, SystemRandom())


def _generate_exercise_with_rng(level: str, rng: Random) -> GeneratedExercise:
    """Private deterministic seam for seed-driven tests."""
    if level not in LEVELS:
        raise ValueError("unsupported exercise level")
    root = rng.randint(-10, 10)
    form = rng.randrange(2)
    if level == "basic":
        if form == 0:
            offset = rng.choice(_SMALL_NONZERO_OFFSETS)
            equation = f"x{_format_offset(offset)} = {root + offset}"
        else:
            coefficient = rng.choice(_SMALL_NONZERO_COEFFICIENTS)
            equation = f"{coefficient}x = {coefficient * root}"
    elif level == "standard":
        offset = rng.choice(_SMALL_NONZERO_OFFSETS)
        if form == 0:
            coefficient = rng.choice(_SMALL_NONZERO_COEFFICIENTS)
            equation = f"{coefficient}x{_format_offset(offset)} = {coefficient * root + offset}"
        else:
            divisor = rng.randint(2, 5)
            root = divisor * rng.randint(-5, 5)
            equation = f"x/{divisor}{_format_offset(offset)} = {root // divisor + offset}"
    elif form == 0:
        left_coefficient = rng.randint(2, 5)
        right_coefficient = rng.choice((-3, -2, -1, 1))
        left_offset = rng.choice(_SMALL_NONZERO_OFFSETS)
        right_offset = (left_coefficient - right_coefficient) * root + left_offset
        equation = (
            f"{left_coefficient}x{_format_offset(left_offset)} = "
            f"{right_coefficient}x{_format_offset(right_offset)}"
        )
    else:
        divisor = rng.randint(2, 5)
        offset = (-root) % divisor + divisor
        equation = f"(x + {offset})/{divisor} = {(root + offset) // divisor}"
    parsed = parse_equation(equation)
    if parsed.root != Rational(root):
        raise RuntimeError("generated equation failed verification")
    return GeneratedExercise(view=ExerciseView(level=level, equation=equation), _parsed=parsed)


def _format_offset(offset: int) -> str:
    return f" + {offset}" if offset >= 0 else f" - {-offset}"
