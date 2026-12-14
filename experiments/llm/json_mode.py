"""Check whether the chosen model answers in a strict JSON shape.

Run from the repository root:

    uv run --with openai python experiments/llm/json_mode.py

Settings come from `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL`; the key is never printed.
A throwaway qualification script, not application code.
"""

import json
import time

from _common import TIMEOUT_SECONDS, api_key, base_url, enable_utf8_output, model
from openai import OpenAI

SYSTEM_PROMPT = (
    "You answer with a single JSON object and nothing else. "
    'The object has exactly two keys: "answer" (a string) and "confidence" (a number from 0 to 1).'
)

QUESTION = (
    "Which city is the capital of Australia, and roughly how many people live in it? "
    "Use the JSON object described in the system message."
)


def main() -> None:
    enable_utf8_output()
    key = api_key()
    if not key:
        raise SystemExit("LLM_API_KEY is not set in the environment or in .env")

    client = OpenAI(api_key=key, base_url=base_url())
    started = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model(),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": QUESTION},
            ],
            response_format={"type": "json_object"},
            max_tokens=300,
            temperature=0,
            timeout=TIMEOUT_SECONDS,
        )
    except Exception as error:  # the observed failure is the result of the experiment
        elapsed = time.perf_counter() - started
        print(f"request failed after {elapsed:.2f}s: {type(error).__name__}")
        print(f"error code: {getattr(error, 'code', None)}")
        return

    elapsed = time.perf_counter() - started
    choice = response.choices[0]
    text = choice.message.content or ""
    usage = response.usage
    print(
        f"{elapsed:.2f}s finish={choice.finish_reason} "
        f"tokens=prompt:{usage.prompt_tokens} completion:{usage.completion_tokens} "
        f"total:{usage.total_tokens}"
    )
    print("raw text:")
    print(text)

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as error:
        print(f"json: invalid ({error.msg} at position {error.pos})")
        return

    expected = {"answer", "confidence"}
    print(f"json: valid, keys={sorted(parsed)}")
    print(f"json: keys match the contract: {set(parsed) == expected}")
    print(f"json: confidence is a number: {isinstance(parsed.get('confidence'), (int, float))}")


if __name__ == "__main__":
    main()
