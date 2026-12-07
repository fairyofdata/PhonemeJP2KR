# 0021. Experiment 1 takes the first model that answers, then keeps it

- Status: accepted · 2026-12-07

**Context.** The scheduled LLM half of Experiment 1 (decision 17) called
one model id, the head of `GEMINI_MODELS`. That list is newest-first on
purpose, because previews get overloaded and old versions get retired
(decision 19); the app falls through it, the experiment did not. On
2026-12-07 `gemini-3.8-flash` answered 503 "high demand" to every
attempt (reproduced locally the same day, when 3.7 was busy too), so
all 30 attempts failed and the script crashed on the mean of an empty
list after 22 minutes. The two runs before had failed on a missing
`httpx`, which hid this.

**Decision.** The first scoring goes through the app's fallback
(`src/llm.py` `_generate`); the model that answers is used for every
other scoring of the run, and the artifact names it (`v1_llm_ipa.model`).
A run with no result at all exits with the last error instead of a
statistics error. `GEMINI_MODEL_ID` is gone, so nothing pins a single id.

**Why.** The quantity measured is one model's run-to-run variation, so
the model must not change inside a run — but which model it is matters
less than the run happening at all. Switching models mid-run would mix
two models' variation into one number.

**Consequence.** Weekly results can come from different models; compare
them only where `model` matches. A scoring whose pinned model fails all
three retries is lost (as before), not moved to another model.
