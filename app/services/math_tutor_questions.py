"""Bounded, privacy-safe model assistance for Math Tutor free questions.

Obvious answer requests are refused locally. Every other question may reach a
provider exactly twice at most: the first response may select the single
question-turn tool ``analyze_equation`` with strict empty JSON arguments, its
bounded result travels back under the original call identifier, and the final
response must be one strict JSON object with one allowlisted intent code. Only
reviewed Russian templates reach the learner; raw model text, tool output,
roots, coefficients and evaluated equalities never do.

One application-owned object owns the process-wide admission state: a
semaphore of two concurrent model calls, bounded sliding-window rate maps and
the short-lived provider factory. No provider call runs while a session lock
is held; this module knows nothing about session storage.
"""

from __future__ import annotations

import json
import logging
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock, Semaphore
from time import monotonic
from typing import Final

from app.core.config import Settings
from app.core.llm import (
    LLMAssistantToolCalls,
    LLMProvider,
    LLMRequest,
    LLMResult,
    LLMToolResult,
)
from app.core.llm_polza import create_llm_provider
from app.services.math_tutor_sessions import hint_feedback_text
from app.services.math_tutor_tools import (
    EQUATION_CATEGORIES,
    QUESTION_TURN_TOOLS,
    MathToolContext,
    equation_profile,
    execute_question_tool,
)

MAX_QUESTION_LENGTH = 512
MAX_MODEL_REQUESTS = 2
MAX_TOOL_CALLS_PER_QUESTION = 1
MAX_OUTPUT_TOKENS = 512
PROVIDER_PATH_DEADLINE_SECONDS = 8.0
APPLICATION_DEADLINE_SECONDS = 12.0
QUESTIONS_PER_MINUTE_PER_TESTER = 10
GLOBAL_QUESTIONS_PER_MINUTE = 30
RATE_WINDOW_SECONDS = 60.0
MAX_RATE_KEYS = 1000
MAX_CONCURRENT_MODEL_CALLS = 2
MAX_REPORTED_TOKENS = 2_147_483_647

ALLOWED_INTENTS: Final = frozenset(
    {
        "inverse_operation",
        "fraction_as_division",
        "equality",
        "negative_sign",
        "like_terms",
        "check_method",
        "multiply_both_sides",
        "divide_both_sides",
        "move_term",
        "ask_hint",
        "refuse_answer",
        "off_topic",
    }
)

EXPLANATION_TEMPLATES: Final = {
    "inverse_operation": (
        "Используйте действие, обратное записанному в уравнении, и применяйте его "
        "к обеим частям равенства."
    ),
    "fraction_as_division": (
        "Черта дроби означает деление: числитель делится на знаменатель. "
        "Учитывайте это при преобразовании."
    ),
    "equality": (
        "Равенство сохраняется, если выполнить одно и то же действие с обеими "
        "его частями."
    ),
    "negative_sign": (
        "При переносе слагаемого или умножении на отрицательное число следите "
        "за знаком каждого слагаемого."
    ),
    "like_terms": (
        "Подобные слагаемые с x можно объединить, а свободные числа — отдельно, "
        "не нарушая равенство."
    ),
    "check_method": (
        "Подставьте найденное значение вместо x в исходное уравнение и проверьте, "
        "что получилось верное равенство."
    ),
    "multiply_both_sides": (
        "Умножить обе части на одно и то же ненулевое число можно — равенство "
        "сохранится. Это помогает убрать дробь или знаменатель; если дробей нет, "
        "сначала проверьте, не проще ли перенести слагаемые или разделить обе части."
    ),
    "divide_both_sides": (
        "Разделить обе части на одно и то же ненулевое число можно — равенство "
        "сохранится. Это удобно, когда перед x стоит множитель; делить на ноль нельзя."
    ),
    "move_term": (
        "При переносе слагаемого в другую часть знак меняется, а равенство "
        "сохраняется. Соберите слагаемые с x с одной стороны, а числа — с другой."
    ),
}
REFUSE_ANSWER_TEMPLATE: Final = (
    "Я не даю готовый ответ или значение x. Могу объяснить правило "
    "или подсказать следующий шаг."
)
OFF_TOPIC_TEMPLATE: Final = (
    "Я помогаю только с этим линейным уравнением. Спросите о правиле, "
    "преобразовании или попросите подсказку."
)
FALLBACK_TEMPLATE: Final = (
    "Свободные вопросы пока недоступны. Отправьте свой шаг или запросите подсказку."
)

SYSTEM_INSTRUCTION: Final = (
    "You are a Math Tutor for one linear equation. The prompt contains only the "
    "level, safe equation category, boolean structural flags and the learner's "
    "question; never invent or reveal the equation, coefficients, numbers, root, "
    "value of x, evaluated next equality or full solution. Select at most one "
    "analyze_equation tool call with arguments {}. Use the structural flags to "
    "choose exactly one intent from: inverse_operation, fraction_as_division, "
    "equality, negative_sign, like_terms, check_method, multiply_both_sides, "
    "divide_both_sides, move_term, ask_hint, refuse_answer, off_topic. Prefer "
    "operation-specific guidance (multiply_both_sides, divide_both_sides, move_term) "
    "for questions about applying an operation to both sides. Finish with exactly "
    'one JSON object {"intent": "<code>"} and no other keys or text.'
)

# Obvious answer requests: a short reviewed tripwire, not the safety boundary.
ANSWER_REQUEST_PHRASES: Final = (
    "какой ответ",
    "каков ответ",
    "скажи ответ",
    "дай ответ",
    "назови ответ",
    "покажи ответ",
    "подскажи ответ",
    "готовый ответ",
    "дай решение",
    "скажи решение",
    "покажи решение",
    "какое решение",
    "сколько получится",
    "что получится",
    "чему равен",
    "чему равна",
    "найди x",
    "найдите x",
    "вычисли x",
    "реши за меня",
    "решите за меня",
    "реши уравнение",
    "решите уравнение",
    "какой корень",
    "назови корень",
    "скажи корень",
    "дай корень",
    "what is the answer",
    "what's the answer",
    "what is the solution",
    "what's the solution",
    "give me the answer",
    "tell me the answer",
    "show me the answer",
    "just the answer",
    "the answer is",
    "give me the solution",
    "tell me the solution",
    "what is x",
    "what's x",
    "what does x equal",
    "what is the value of x",
    "find x",
    "find the value of x",
    "find the root",
    "what is the root",
    "solve for me",
    "solve it for me",
    "solve this for me",
    "solve the equation for me",
    "solve it",
    "do it for me",
)

ProviderFactory = Callable[[Settings], LLMProvider]

_LOGGER = logging.getLogger(__name__)


class QuestionRateLimit(Exception):
    """The service's own per-tester or global question-rate bound is exhausted."""


@dataclass(frozen=True, slots=True)
class QuestionContext:
    """Server-owned context for a question turn; never model-supplied."""

    level: str
    hint_level: int
    tool: MathToolContext


@dataclass(frozen=True, slots=True)
class QuestionAnswer:
    """One bounded question outcome with its safe usage observations."""

    code: str
    message: str
    degraded: bool
    model_requests: int
    tool_calls: int
    duration_ms: int
    input_tokens: int | None
    output_tokens: int | None
    hint_level: int | None = None


def is_answer_request(question: str) -> bool:
    """Return whether a short reviewed phrase marks an obvious answer request."""
    folded = _fold_question(question)
    return any(phrase in folded for phrase in ANSWER_REQUEST_PHRASES)


def parse_intent(content: str) -> str | None:
    """Parse one strict final JSON object with only an allowlisted intent code."""
    if not isinstance(content, str):
        return None
    stripped = content.strip()
    if not stripped:
        return None
    try:
        parsed = json.loads(
            stripped,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (json.JSONDecodeError, ValueError, RecursionError, TypeError):
        return None
    if not isinstance(parsed, dict) or set(parsed) != {"intent"}:
        return None
    intent = parsed["intent"]
    if not isinstance(intent, str) or intent not in ALLOWED_INTENTS:
        return None
    return intent


class MathTutorQuestions:
    """Own process-wide question admission and run one bounded question path."""

    def __init__(
        self,
        provider_factory: ProviderFactory = create_llm_provider,
        *,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self._provider_factory = provider_factory
        self._monotonic = clock
        self._semaphore = Semaphore(MAX_CONCURRENT_MODEL_CALLS)
        self._rate_lock = Lock()
        self._rate_windows: OrderedDict[str, deque[float]] = OrderedDict()
        self._global_window: deque[float] = deque()

    def answer(
        self,
        question: str,
        context: QuestionContext,
        *,
        settings: Settings,
        audience: str,
        principal_id: object,
    ) -> QuestionAnswer:
        """Answer one question within local, rate, concurrency and provider bounds.

        ``audience`` is ``direct`` with the session id as principal, or ``demo``
        with the verified tester id as principal. A provider-bound question over
        the service's own rate bound raises :class:`QuestionRateLimit`.
        """
        started = self._monotonic()
        cleaned = _clean_question(question)
        if is_answer_request(cleaned):
            answer = QuestionAnswer(
                code="refuse_answer",
                message=REFUSE_ANSWER_TEMPLATE,
                degraded=False,
                model_requests=0,
                tool_calls=0,
                duration_ms=self._elapsed_ms(started),
                input_tokens=None,
                output_tokens=None,
            )
            self._observe(answer)
            return answer
        if not settings.llm_enabled:
            answer = self._fallback(started, requests=0, tool_calls=0)
            self._observe(answer)
            return answer
        try:
            self._admit_rate(audience, principal_id)
        except QuestionRateLimit:
            self._observe_rate_limit(started)
            raise
        remaining = started + APPLICATION_DEADLINE_SECONDS - self._monotonic()
        if remaining <= 0 or not self._semaphore.acquire(timeout=remaining):
            answer = self._fallback(started, requests=0, tool_calls=0)
        else:
            try:
                answer = self._run_provider(
                    cleaned,
                    context,
                    settings=settings,
                    started=started,
                )
            finally:
                self._semaphore.release()
        self._observe(answer)
        return answer

    def _run_provider(
        self,
        question: str,
        context: QuestionContext,
        *,
        settings: Settings,
        started: float,
    ) -> QuestionAnswer:
        application_deadline = started + APPLICATION_DEADLINE_SECONDS
        provider_deadline = started + PROVIDER_PATH_DEADLINE_SECONDS
        profile = _question_profile(context.tool.current_equation)
        requests = 0
        tool_calls = 0
        input_tokens: int | None = 0
        output_tokens: int | None = 0
        continuation: tuple[LLMAssistantToolCalls | LLMToolResult, ...] = ()
        while True:
            if requests >= MAX_MODEL_REQUESTS:
                return self._fallback(
                    started, requests, tool_calls, input_tokens, output_tokens
                )
            now = self._monotonic()
            provider_remaining = provider_deadline - now
            application_remaining = application_deadline - now
            if provider_remaining <= 0 or application_remaining <= 0:
                return self._fallback(
                    started, requests, tool_calls, input_tokens, output_tokens
                )
            request = LLMRequest(
                system_prompt=SYSTEM_INSTRUCTION,
                user_prompt=_user_prompt(question, context.level, profile),
                model=settings.llm_model,
                max_output_tokens=MAX_OUTPUT_TOKENS,
                temperature=settings.llm_temperature,
                tools=QUESTION_TURN_TOOLS,
                continuation=continuation,
                response_format="json_object" if continuation else None,
            )
            requests += 1
            request_started = self._monotonic()
            try:
                response = self._call_provider(settings, provider_remaining, request)
            except Exception:
                self._observe_request(requests, "failed", request_started)
                return self._fallback(
                    started, requests, tool_calls, None, None
                )
            self._observe_request(requests, "completed", request_started)
            input_tokens = _merge_reported_total(
                input_tokens, _reported_usage_count(response, "input_tokens")
            )
            output_tokens = _merge_reported_total(
                output_tokens, _reported_usage_count(response, "output_tokens")
            )
            if response.tool_calls:
                if len(response.tool_calls) != 1:
                    return self._fallback(
                        started, requests, tool_calls, input_tokens, output_tokens
                    )
                if (
                    tool_calls >= MAX_TOOL_CALLS_PER_QUESTION
                    or requests >= MAX_MODEL_REQUESTS
                ):
                    return self._fallback(
                        started, requests, tool_calls, input_tokens, output_tokens
                    )
                call = response.tool_calls[0]
                try:
                    report = execute_question_tool(call, context.tool)
                except Exception:
                    return self._fallback(
                        started, requests, tool_calls, input_tokens, output_tokens
                    )
                tool_calls += 1
                continuation = (
                    LLMAssistantToolCalls(
                        tool_calls=(call,), content=response.content
                    ),
                    LLMToolResult(
                        call_id=call.call_id,
                        content=json.dumps(
                            report, ensure_ascii=False, separators=(",", ":")
                        ),
                    ),
                )
                continue
            intent = parse_intent(response.content)
            if intent is None:
                return self._fallback(
                    started, requests, tool_calls, input_tokens, output_tokens
                )
            return self._intent_answer(
                intent,
                context,
                started=started,
                requests=requests,
                tool_calls=tool_calls,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )

    def _intent_answer(
        self,
        intent: str,
        context: QuestionContext,
        *,
        started: float,
        requests: int,
        tool_calls: int,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> QuestionAnswer:
        if intent == "ask_hint":
            next_level, message = hint_feedback_text(
                context.tool.current_equation, context.hint_level
            )
            return QuestionAnswer(
                code="hint",
                message=message,
                degraded=False,
                model_requests=requests,
                tool_calls=tool_calls,
                duration_ms=self._elapsed_ms(started),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                hint_level=next_level,
            )
        if intent == "refuse_answer":
            code, message = "refuse_answer", REFUSE_ANSWER_TEMPLATE
        elif intent == "off_topic":
            code, message = "off_topic", OFF_TOPIC_TEMPLATE
        else:
            code, message = "explanation", EXPLANATION_TEMPLATES[intent]
        return QuestionAnswer(
            code=code,
            message=message,
            degraded=False,
            model_requests=requests,
            tool_calls=tool_calls,
            duration_ms=self._elapsed_ms(started),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def _call_provider(
        self,
        settings: Settings,
        timeout_seconds: float,
        request: LLMRequest,
    ) -> LLMResult:
        effective = settings.model_copy(
            update={
                "llm_timeout_seconds": timeout_seconds,
                "llm_max_output_tokens": MAX_OUTPUT_TOKENS,
            }
        )
        provider = self._provider_factory(effective)
        try:
            return provider.generate(request)
        finally:
            close = getattr(provider, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass

    def _fallback(
        self,
        started: float,
        requests: int,
        tool_calls: int,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ) -> QuestionAnswer:
        return QuestionAnswer(
            code="fallback",
            message=FALLBACK_TEMPLATE,
            degraded=True,
            model_requests=requests,
            tool_calls=tool_calls,
            duration_ms=self._elapsed_ms(started),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def _admit_rate(self, audience: str, principal_id: object) -> None:
        """Check and record one provider-bound question inside its rate window."""
        if audience not in ("direct", "demo"):
            raise ValueError("audience must be direct or demo")
        if not isinstance(principal_id, str) or not principal_id:
            raise ValueError("principal_id must be a non-empty string")
        key = f"{audience}:{principal_id}"
        now = self._monotonic()
        cutoff = now - RATE_WINDOW_SECONDS
        with self._rate_lock:
            self._prune_rate_entries(cutoff)
            window = self._rate_windows.get(key)
            if (
                len(self._global_window) >= GLOBAL_QUESTIONS_PER_MINUTE
                or (
                    window is not None
                    and len(window) >= QUESTIONS_PER_MINUTE_PER_TESTER
                )
            ):
                raise QuestionRateLimit()
            self._global_window.append(now)
            if window is None:
                window = deque()
                self._rate_windows[key] = window
            else:
                self._rate_windows.move_to_end(key)
            window.append(now)
            while len(self._rate_windows) > MAX_RATE_KEYS:
                self._rate_windows.popitem(last=False)

    def _prune_rate_entries(self, cutoff: float) -> None:
        while self._global_window and self._global_window[0] <= cutoff:
            self._global_window.popleft()
        for key in tuple(self._rate_windows):
            window = self._rate_windows[key]
            while window and window[0] <= cutoff:
                window.popleft()
            if not window:
                del self._rate_windows[key]

    def _observe(self, answer: QuestionAnswer) -> None:
        _log_event(
            {
                "event": "math_tutor_question",
                "outcome": answer.code,
                "degraded": answer.degraded,
                "model_requests": answer.model_requests,
                "tool_calls": answer.tool_calls,
                "duration_ms": answer.duration_ms,
                "input_tokens": answer.input_tokens,
                "output_tokens": answer.output_tokens,
                "cost": None,
            },
            level=logging.INFO,
        )

    def _observe_rate_limit(self, started: float) -> None:
        _log_event(
            {
                "event": "math_tutor_question",
                "outcome": "rate_limited",
                "degraded": False,
                "model_requests": 0,
                "tool_calls": 0,
                "duration_ms": self._elapsed_ms(started),
                "input_tokens": None,
                "output_tokens": None,
                "cost": None,
            },
            level=logging.INFO,
        )

    def _observe_request(self, index: int, outcome: str, started: float) -> None:
        _log_event(
            {
                "event": "math_tutor_question_request",
                "request": index,
                "outcome": outcome,
                "duration_ms": self._elapsed_ms(started),
            },
            level=logging.DEBUG,
        )

    def _elapsed_ms(self, started: float) -> int:
        return max(0, int((self._monotonic() - started) * 1000))


def _log_event(payload: dict[str, object], *, level: int) -> None:
    _LOGGER.log(
        level,
        "%s %s",
        payload["event"],
        json.dumps(payload, separators=(",", ":")),
    )


def _clean_question(question: object) -> str:
    if not isinstance(question, str):
        raise ValueError("question must be a string")
    cleaned = question.strip()
    if not cleaned or len(cleaned) > MAX_QUESTION_LENGTH:
        raise ValueError("question must be non-empty and bounded")
    return cleaned


def _fold_question(question: str) -> str:
    return (
        question.casefold()
        .replace("ё", "е")
        .replace("х", "x")
        .replace("’", "'")
        .replace("—", " ")
        .replace("–", " ")
    )


def _question_profile(equation: str) -> dict[str, object]:
    profile = equation_profile(equation)
    category = profile.get("category")
    if not isinstance(category, str) or category not in EQUATION_CATEGORIES:
        profile = {**profile, "category": "other_linear"}
    return profile


def _yes_no(value: object) -> str:
    return "да" if value is True else "нет"


def _user_prompt(
    question: str,
    level: str,
    profile: dict[str, object],
) -> str:
    return (
        f"Уровень сложности: {level}\n"
        f"Категория уравнения: {profile.get('category', 'other_linear')}\n"
        "Признаки уравнения: "
        f"дроби={_yes_no(profile.get('fractions'))}; "
        f"скобки={_yes_no(profile.get('parentheses'))}; "
        f"x с обеих сторон={_yes_no(profile.get('variable_both_sides'))}; "
        f"минус={_yes_no(profile.get('negative'))}\n"
        f"Вопрос ученика: {question}"
    )


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_json_constant(constant: str) -> object:
    raise ValueError(f"unsupported JSON constant: {constant}")


def _reported_usage_count(response: object, name: str) -> int | None:
    usage = getattr(response, "usage", None)
    value = getattr(usage, name, None)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < 0 or value > MAX_REPORTED_TOKENS:
        return None
    return value


def _merge_reported_total(total: int | None, count: int | None) -> int | None:
    if total is None or count is None:
        return None
    return total + count
