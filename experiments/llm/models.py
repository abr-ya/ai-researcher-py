"""List the models the configured key can reach.

Run from the repository root:

    uv run --with openai python experiments/llm/models.py        # chat models only
    uv run --with openai python experiments/llm/models.py --all  # every model type

This is the first qualification step: the identifiers decide what `LLM_MODEL` can be set to,
and the ADR records the choice. The key is never printed.
"""

import sys
import time

from _common import api_key, base_url, enable_utf8_output
from openai import OpenAI


def main() -> None:
    enable_utf8_output()
    show_all = "--all" in sys.argv[1:]
    key = api_key()
    if not key:
        raise SystemExit("LLM_API_KEY is not set in the environment or in .env")

    endpoint = base_url()
    print(f"endpoint: {endpoint}")

    client = OpenAI(api_key=key, base_url=endpoint)
    started = time.perf_counter()
    try:
        page = client.models.list()
    except Exception as error:  # the observed failure is the result of the experiment
        elapsed = time.perf_counter() - started
        print(
            f"failed after {elapsed:.2f}s: {type(error).__name__} "
            f"status={getattr(error, 'status_code', None)} code={getattr(error, 'code', None)}"
        )
        if getattr(error, "status_code", None) == 401:
            print("hint: the key is rejected here; a key is valid only at its own provider")
        raise SystemExit(1) from None

    elapsed = time.perf_counter() - started
    models = sorted(page.data, key=lambda item: item.id)
    selected = models if show_all else [item for item in models if item_type(item) == "chat"]

    print(f"answered in {elapsed:.2f}s: {len(models)} model(s), {len(selected)} shown")
    for item in selected:
        details = [item.id]
        context = extra(item, "context_length")
        if context:
            details.append(f"ctx={context}")
        if show_all:
            details.append(f"type={item_type(item)}")
        owner = getattr(item, "owned_by", None)
        if owner:
            details.append(f"owner={owner}")
        print("  - " + "  ".join(details))


def extra(item: object, name: str) -> object:
    """Return a field the OpenAI SDK keeps as an extra attribute, if the provider sends it."""
    return getattr(item, name, None) or (getattr(item, "model_extra", None) or {}).get(name)


def item_type(item: object) -> str:
    """Return the model type, defaulting to `chat` because that is what the SDK assumes."""
    return str(extra(item, "type") or "chat")


if __name__ == "__main__":
    main()
