# 0019. A timeout per model, and OpenAI when every Gemini model fails

- Status: accepted · recorded 2026-11-20 (git, the decision date itself is not recorded)

**Context.** On 2026-11-19 the free-tier Gemini Flash models were
overloaded: the first answered 503 at once, but the next accepted the
request and never replied. The client had no timeout, so the result view
showed 「分析しています」 for good — the analysis itself (score, phonemes)
was finished and only waited on the coaching. Pro models are outside the
free quota (429).

**Decision.** Every LLM request has a 60-second timeout per model; a
timeout or 504 moves on to the next model like 503/429 already did
(`src/llm.py`). When every Gemini model fails and `OPENAI_API_KEY` is
set (environment or `.env`), coaching and translation go to OpenAI's
Chat Completions with the same prompt (`OPENAI_MODELS`, newest first).
It is plain HTTP through `httpx`, which `google-genai` already installs,
so there is no new dependency. The coaching view names the model that
answered, as before.

**Why.** The LLM is the one part of the pipeline that is optional and
interchangeable (decision 1 keeps it to interpretation), so a second
provider costs nothing in what the app measures, and a hung call must
never hold the measured result hostage.

**Consequence.** Coaching can come from either provider; the stored
record and `demo_take.json` (`versions.coaching_llm`) say which. Without
an OpenAI key, behaviour is as before apart from the timeout.
