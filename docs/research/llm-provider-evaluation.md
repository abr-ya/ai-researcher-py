# LLM provider evaluation — polza.ai gateway

Date: 2026-12-14. Change: `research-002-llm-provider-evaluation`.

Qualification of the path chosen for MVP 0.2: DeepSeek models through the **polza.ai**
OpenAI-compatible gateway, called with the **OpenAI Python SDK**. All numbers below come from
recorded calls made from a Windows 11 workstation with Python 3.13, `openai` supplied by
`uv run --with openai` (it is not a project dependency), endpoint `https://polza.ai/api/v1`.

Commands used (see `experiments/llm/`):

```bash
uv run --with openai python experiments/llm/models.py
uv run --with openai python experiments/llm/chat.py
uv run --with openai python experiments/llm/json_mode.py
uv run --with openai python experiments/llm/errors.py
# a different model for one run:
LLM_MODEL=deepseek/deepseek-chat uv run --with openai python experiments/llm/chat.py
```

The key is read from `LLM_API_KEY` (environment or the local `.env`) and never appears in this
document, in the scripts' output or in the repository.

## 1. Catalogue

`GET /models` answered in 1.09 s with **375 models**, of which **258** have `type = chat`
(the rest are image, video, embedding, audio and 3D). The endpoint also answers without a key,
which is why the catalogue contains no secret.

The DeepSeek family exposes 15 identifiers, including `deepseek/deepseek-chat` (V3) and
`deepseek/deepseek-v4.1-flash-1214` (V4.1 Flash, snapshot of 14 December). The model ids follow
`<vendor>/<model>`.

## 2. Price and limits (public price list, 2026-12-14)

| Model | Input, ₽ / 1M | Output, ₽ / 1M | Context | Max output | Source |
|---|---|---|---|---|---|
| `deepseek/deepseek-chat` | 31,10 | 86,49 | 164K | 147K | `/models/deepseek/deepseek-chat` |
| `deepseek/deepseek-v4.1-flash-1214` | **12,15** | **48,59** | 1M | 944K | `/models/deepseek/deepseek-v4.1-flash-1214` |
| `qwen/qwen3.8-flash` | 18,22 | 57,09 | 1M | 131K | `/models/qwen/qwen3.8-flash` |
| `openai/gpt-6-luna` | **6,28** | **31,41** | 1M | 128K | `/models/openai/gpt-6-luna` |

Prices are in roubles per million tokens, as the provider publishes them. For `gpt-6-luna` the
list adds a higher tier for requests longer than 272 000 tokens; nothing in this experiment
comes close.

## 3. Qualification matrix

Four tasks, identical prompts, `temperature = 0`, `max_tokens` 500 for the chat tasks and 300 for
the JSON task. Token columns are `prompt → completion`; latency is wall-clock time around the
call.

| Model | Task | Latency | Tokens | Result |
|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash-1214` | EN question | 2.46 s | 68 → 200 | correct (Elbrus 5 642 m, Mont Blanc caveat) |
| | RU question | 2.20 s | 83 → 214 | correct (Bulgakov, «Москва», 1966–1967) |
| | arithmetic | 1.39 s | 79 → 146 | correct (3 110 400) |
| | JSON mode | 2.43 s | 118 → 101 | valid JSON, exact keys |
| `deepseek/deepseek-chat` | EN question | 2.66 s | 42 → 91 | correct |
| | RU question | 2.56 s | 56 → 47 | correct |
| | arithmetic | 3.48 s | 53 → 203 | correct |
| | JSON mode | 3.95 s | 70 → 37 | valid JSON, exact keys |
| `qwen/qwen3.8-flash` | EN question | 6.36 s | 91 → 470 | correct, very verbose |
| | RU question | 4.84 s | 102 → 392 | correct |
| | arithmetic | 3.21 s | 103 → 206 | correct |
| | JSON mode | 7.07 s | 121 → 165 | valid JSON, exact keys |
| `openai/gpt-6-luna` | EN question | 4.39 s | 48 → 125 | correct |
| | RU question | 3.98 s | 57 → 142 | correct |
| | arithmetic | 2.99 s | 59 → 99 | correct |
| | JSON mode | 3.07 s | 76 → 96 | valid JSON, exact keys |

Every call finished with `finish_reason = stop`; no truncation, no refusal, no empty answer.
Answers were checked by reading them, not by an automated grader — this is a qualification, not
a benchmark.

Quality notes from reading the outputs:

- **All four models answered all four tasks correctly**, including the arithmetic (12 requests/s
  over 3 days = 12 × 259 200 = 3 110 400) and the Russian question (Bulgakov, first published in
  the magazine «Москва» in 1966, continued in 1967).
- **Formatting differs a lot.** V3 is the tersest (37–203 completion tokens); V4.1 Flash and
  Luna explain briefly; Qwen writes the most (up to 470 tokens on a one-line question).
- **Russian output is correct and natural in all four**, including proper names and quotation
  marks; no transliteration or language switching was observed.
- **JSON mode works** on every model through `response_format={"type": "json_object"}`: the text
  parses, contains exactly `answer` and `confidence`, and `confidence` is a number.

## 4. Errors and timeouts

Probed against `deepseek-chat`; the behaviour is the gateway's, not the model's.

| Case | Exception | Status | `error.code` | Latency |
|---|---|---|---|---|
| Deliberately invalid key | `AuthenticationError` | 401 | `UNAUTHORIZED` | 0.91 s |
| Nonexistent model name | `BadRequestError` | 400 | `BAD_REQUEST` | 0.76 s |
| `timeout = 0.001 s` | `APITimeoutError` | — | — | 1.19 s |

**The `error.code` values are not OpenAI's** (`UNAUTHORIZED`, `BAD_REQUEST` instead of
`invalid_api_key`, `model_not_found`), so the MVP 0.2 adapter must map failures by **exception
type** and use the code only as a hint. A real 429 was not provoked on purpose.

## 5. Cost of the experiment

| Model | Prompt tokens | Completion tokens | Cost, ₽ |
|---|---|---|---|
| `deepseek/deepseek-v4.1-flash-1214` | 348 | 661 | **0,0363** |
| `deepseek/deepseek-chat` | 221 | 378 | **0,0396** |
| `qwen/qwen3.8-flash` | 417 | 1233 | **0,0780** |
| `openai/gpt-6-luna` | 240 | 462 | **0,0160** |

Total across the four models ≈ **0,17 ₽** by token arithmetic, 0,18 ₽ if the aborted first run is
included — well under one cent of a dollar, against the $5 cap. The provider dashboard billed
0,24 ₽ for the same period; §6 records the difference.

One earlier `chat.py` run on V3 aborted while printing Cyrillic to a legacy Windows console; its
two calls (98 prompt, 136 completion) are not in the table and cost about 0,01 ₽ more. The console
problem was fixed in the scripts with a UTF-8 stdout reconfigure — it
was a client-side issue, not a provider issue.

Cost per task is dominated by how much the model writes, not by the price per token: Luna is the
cheapest model *and* the most concise, while Flash is the fastest model and still cheaper than V3.

## 6. Actual billing verification

The provider dashboard was checked after the run.

| Item | Value |
|---|---|
| Estimated cost, from the recorded usage | ≈ 0,18 ₽ |
| Actual billed cost | 0,24 ₽ |
| Recorded model calls | 18 |
| Requests shown in the provider dashboard | 19 |
| Difference | +0,06 ₽ (+33,3 %) |

The reasons for both differences have **not been verified**. Candidates, none confirmed:

- **The extra request.** Requests the provider rejects — the deliberately bad key, the unknown
  model, the aborted first run — do not appear in the recorded usage table, but the dashboard may
  still count them.
- **The cost gap.** Local cost is token arithmetic on the numbers the API reports; the dashboard
  may count prompt tokens differently, include provider-side formatting, or round per request.

Consequences for planning: `feature-013` and `feature-017` must reconcile spend against the
provider dashboard, not only against local token arithmetic. A 33 % gap is tolerable on a fraction
of a kopeck; it scales linearly with real traffic, so the cost model needs a correction factor or
a dashboard-based source of truth.

## 7. What the numbers support

- **Primary model: `deepseek/deepseek-v4.1-flash-1214`.** Fastest on every task (1.4–2.5 s), input
  price 2.6× and output price 1.8× below V3, 1M context, correct and well-behaved in Russian and
  in JSON mode.
- **Cheap option for long-form work: `openai/gpt-6-luna`.** Half the cost per task of Flash in
  this sample, concise answers, 1M context; slower (3.0–4.4 s) and with a smaller maximum answer.
- **Fallback inside the DeepSeek family: `deepseek/deepseek-chat`.** Cheapest per token of the
  DeepSeek pair and a non-snapshot id, but slower and more expensive per task than Flash.
- **`qwen/qwen3.8-flash` is not chosen for this role**: slowest (3.2–7.1 s) and the most
  expensive per task in this sample, because it writes the longest answers.

Limits of these findings:

- one call per task per model: latency varies visibly between calls on the same model (V3's
  English task took 5.10 s on the first run and 2.66 s on the second), so treat latency as an
  order of magnitude, not a constant;
- the sample is tiny and synthetic; quality here means "followed the instruction and was
  factually right on four known-answer tasks";
- prices are the provider's public page in roubles on 2026-12-14 and can change without notice;
- the gateway is an aggregator: any provider-side incident affects the API even when the model
  vendor is healthy.

## 8. Deferred options (considered, not tested)

| Option | Why it was not tested |
|---|---|
| Direct DeepSeek endpoint (`https://api.deepseek.com/v1`) | The stage works through polza.ai for now; the swap is one `LLM_BASE_URL` value plus the model id, so it can be verified later without new code |
| Raw `httpx` instead of the OpenAI SDK | The SDK already speaks the protocol; a hand-written client is more code to maintain and gives nothing at this stage |
| LiteLLM | Adds a dependency for provider routing that MVP 0.2 does not need |
| Ollama / self-hosted models | No hardware for a comparable model; out of scope for the stage |
| OpenRouter | A second aggregator with the same role as polza.ai; comparing two gateways was not the question |

## 9. Reproduction

```bash
# catalogue and ids
uv run --with openai python experiments/llm/models.py

# the recorded matrix, primary model
uv run --with openai python experiments/llm/chat.py
uv run --with openai python experiments/llm/json_mode.py

# comparison runs
LLM_MODEL=deepseek/deepseek-chat        uv run --with openai python experiments/llm/chat.py
LLM_MODEL=qwen/qwen3.8-flash            uv run --with openai python experiments/llm/chat.py
LLM_MODEL=openai/gpt-6-luna             uv run --with openai python experiments/llm/chat.py

# failure shapes
uv run --with openai python experiments/llm/errors.py
```

Settings `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` are documented in `.env.example`.
