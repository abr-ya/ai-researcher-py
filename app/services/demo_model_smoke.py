"""One bounded real model call for the invited technical demo."""

import logging
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager

from app.core.config import Settings
from app.core.llm import LLMProvider, LLMRequest
from app.core.llm_polza import create_llm_provider
from app.models.demo_model_interaction import DemoModelInteraction
from app.repositories.demo_model_interactions import (
    DemoModelInteractionRepository,
    UsageTotals,
)

logger = logging.getLogger(__name__)

QUESTION_ID = "equality-v1"
QUESTION_TEXT = (
    "Что означает знак равенства в уравнении? Ответь одним коротким предложением."
)
SYSTEM_PROMPT = "Answer the fixed educational question briefly and safely in Russian."
MAX_ANSWER_LENGTH = 1000
MAX_REPORTED_TOKENS = 2_147_483_647


class SmokeUnavailable(Exception):
    """A fixed safe failure, with no upstream or database detail."""


class SmokeLimitReached(Exception):
    """The durable tester/global lifetime budget is exhausted."""


class SmokeBusy(Exception):
    """Another bounded demo model call is already in flight."""


ProviderFactory = Callable[[Settings], AbstractContextManager[LLMProvider]]


class DemoModelSmokeService:
    """Own admission and the provider call; SQL belongs to its repository."""

    def __init__(
        self,
        repository: DemoModelInteractionRepository,
        settings: Settings,
        provider_factory: ProviderFactory | None = None,
    ) -> None:
        self._repository = repository
        self._settings = settings
        self._provider_factory = provider_factory or create_llm_provider

    def run(self, tester_id: uuid.UUID) -> DemoModelInteraction:
        """Reserve first, call once, then persist before exposing an answer."""
        if not self._settings.llm_enabled:
            raise SmokeUnavailable
        try:
            admission = self._repository.reserve(
                tester_id=tester_id,
                question_id=QUESTION_ID,
                per_tester_limit=self._settings.demo_model_smoke_per_tester_limit,
                global_limit=self._settings.demo_model_smoke_global_limit,
            )
        except Exception:
            raise SmokeUnavailable from None
        if admission.reason == "limit":
            raise SmokeLimitReached
        if admission.reason == "busy":
            raise SmokeBusy
        interaction = admission.interaction
        if interaction is None:
            raise SmokeUnavailable
        effective = self._settings.model_copy(
            update={
                "llm_timeout_seconds": self._settings.demo_model_smoke_timeout_seconds,
                "llm_max_output_tokens": self._settings.demo_model_smoke_max_output_tokens,
            }
        )
        request = LLMRequest(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=QUESTION_TEXT,
            model=effective.llm_model,
            max_output_tokens=effective.llm_max_output_tokens,
            temperature=effective.llm_temperature,
        )
        try:
            with self._provider_factory(effective) as provider:
                result = provider.generate(request)
            answer = result.content.strip()
            if not answer or len(answer) > MAX_ANSWER_LENGTH or result.tool_calls:
                raise SmokeUnavailable
            usage = result.usage
            input_tokens = usage.input_tokens if usage else None
            output_tokens = usage.output_tokens if usage else None
            if any(
                count is not None and (count < 0 or count > MAX_REPORTED_TOKENS)
                for count in (input_tokens, output_tokens)
            ):
                raise SmokeUnavailable
        except Exception:
            self._finish_failed(interaction.id)
            logger.info("event=demo_model_smoke outcome=failed")
            raise SmokeUnavailable from None
        try:
            recorded = self._repository.finish(
                interaction_id=interaction.id,
                outcome="succeeded",
                answer=answer,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        except Exception:
            raise SmokeUnavailable from None
        if recorded is None:
            raise SmokeUnavailable
        logger.info(
            "event=demo_model_smoke outcome=succeeded duration_ms=%s "
            "input_tokens=%s output_tokens=%s",
            recorded.duration_ms,
            input_tokens,
            output_tokens,
        )
        return recorded

    def history(
        self, tester_id: uuid.UUID
    ) -> tuple[list[DemoModelInteraction], UsageTotals]:
        """Get only the verified tester's bounded history."""
        try:
            return (
                self._repository.list_for_tester(
                    tester_id,
                    limit=self._settings.demo_model_smoke_per_tester_limit,
                ),
                self._repository.totals_for_tester(tester_id),
            )
        except Exception:
            raise SmokeUnavailable from None

    def _finish_failed(self, interaction_id: uuid.UUID) -> None:
        try:
            self._repository.finish(interaction_id=interaction_id, outcome="failed")
        except Exception:
            # The durable reservation still consumes budget and is reconciled later.
            pass
