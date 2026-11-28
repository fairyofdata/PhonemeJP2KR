# 0001. The LLM never measures

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Context.** v1 asked the LLM to transcribe both the target and the
learner's speech into IPA and scored the edit distance between the two
strings.

**Decision.** Measurement (G2P, alignment, scoring, error tagging) is
deterministic Python. The LLM receives the finished evidence and only
interprets it: coaching text. (It also rendered the katakana line until
decision 11 moved that to a rule table.)

**Why.** Experiment 1: on identical input, the v1 scorer moved over a
5-point range (sd 1.45) and produced 4 different IPA transcriptions of
the same target. The deterministic scorer has sd 0.0.

**Consequence.** The quantitative half of the app works with no API key
at all, which the UI states. Feedback quality now depends on the tags we
can produce, not on what the LLM can guess.
