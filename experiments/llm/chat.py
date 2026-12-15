"""Qualify the chosen LLM path with three short calls.

Run from the repository root:

    uv run --with openai python experiments/llm/chat.py

Settings come from `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` (environment or the local
`.env`); the key is never printed. This is a throwaway qualification script, not application
code: the `openai` package is provided by `uv run --with` and never enters `pyproject.toml`.
"""

import time

from _common import TIMEOUT_SECONDS, api_key, base_url, enable_utf8_output, model
from openai import OpenAI

MAX_TOKENS = 500

SYSTEM_PROMPT = (
    "You are a precise assistant. Answer in the language of the question. "
    "If the task is arithmetic, show the formula briefly."
)

TASKS = (
    ("en-question", "What is the highest mountain in Europe and how tall is it?"),
    (
        "ru-question",
        "Кто написал роман «Мастер и Маргарита» и в каком году он был впервые опубликован?",
    ),
    (
        "calculation",
        "A service handles 12 requests per second. How many requests does it handle in 3 days? "
        "Show the formula.",
    ),
)


def ask(client: OpenAI, label: str, question: str) -> None:
    """Send one call and print the observation that the report needs."""
    started = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model(),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question},
            ],
            max_tokens=MAX_TOKENS,
            temperature=0,
            timeout=TIMEOUT_SECONDS,
        )
    except Exception as error:  # the observed failure is the result of the experiment
        elapsed = time.perf_counter() - started
        print(f"[{label}] failed after {elapsed:.2f}s: {type(error).__name__}")
        print("-" * 72)
        return

    elapsed = time.perf_counter() - started
    choice = response.choices[0]
    usage = response.usage
    print(
        f"[{label}] {elapsed:.2f}s finish={choice.finish_reason} "
        f"tokens=prompt:{usage.prompt_tokens} completion:{usage.completion_tokens} "
        f"total:{usage.total_tokens}"
    )
    print(choice.message.content or "")
    print("-" * 72)


def main() -> None:
    enable_utf8_output()
    key = api_key()
    if not key:
        raise SystemExit("LLM_API_KEY is not set in the environment or in .env")

    print(f"endpoint: {base_url()}  model: {model()}")
    client = OpenAI(api_key=key, base_url=base_url())
    for label, question in TASKS:
        ask(client, label, question)


if __name__ == "__main__":
    main()
