# 0017. The LLM half of Experiment 1 as a scheduled evaluation

- Status: accepted · recorded 2026-10-01 (git, the decision date itself is not recorded)

**Context.** Decision 16 keeps the LLM scorer out of the per-push gate.
But an LLM-based component still needs to be watched: the provider can
change a model behind the same name, and the claim "LLM IPA is not a
reliable scorer" was measured once.

**Decision.** A separate workflow (`llm-eval.yml`) runs Experiment 1's
LLM half weekly and on demand, with the API key from a repository
secret. It is not a gate — it never fails the build on the numbers — and
it writes to an artifact (`--out`), never over the recorded result.
Without the secret it skips.

**Why.** This is how LLM-dependent parts are usually evaluated: on a
schedule or when the prompt or model changes, against a fixed input,
with the result kept for comparison — not on every push, where a
non-deterministic check either fails at random or tests nothing.
