"""Observe how the chosen path fails: a bad key, an unknown model, a tight timeout.

Run from the repository root:

    uv run --with openai python experiments/llm/errors.py

Only the exception class (and the upstream error code where it exists) is printed — never a
key, never an upstream body. A throwaway qualification script, not application code.
"""

import time

from _common import TIMEOUT_SECONDS, api_key, base_url, enable_utf8_output, model
from openai import OpenAI

# A deliberately invalid value, not a secret: it must not look like a real key.
BAD_KEY = "invalid-key-for-the-experiment"
TIGHT_TIMEOUT_SECONDS = 0.001


def probe(label: str, client: OpenAI, model_name: str, timeout: float) -> None:
    """Send one call that is expected to fail and print what came back."""
    started = time.perf_counter()
    try:
        client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": "Say ok."}],
            max_tokens=5,
            timeout=timeout,
        )
    except Exception as error:  # the observed failure is the result of the experiment
        elapsed = time.perf_counter() - started
        status = getattr(error, "status_code", None)
        code = getattr(error, "code", None)
        print(f"[{label}] {elapsed:.2f}s {type(error).__name__} status={status} code={code}")
        return

    print(f"[{label}] unexpectedly succeeded")


def main() -> None:
    enable_utf8_output()
    real_key = api_key()
    if not real_key:
        raise SystemExit("LLM_API_KEY is not set in the environment or in .env")

    bad_client = OpenAI(api_key=BAD_KEY, base_url=base_url())
    probe("bad-key", bad_client, model(), TIMEOUT_SECONDS)

    good_client = OpenAI(api_key=real_key, base_url=base_url())
    probe("unknown-model", good_client, "no-such-model-for-the-experiment", TIMEOUT_SECONDS)
    probe("tight-timeout", good_client, model(), TIGHT_TIMEOUT_SECONDS)


if __name__ == "__main__":
    main()
