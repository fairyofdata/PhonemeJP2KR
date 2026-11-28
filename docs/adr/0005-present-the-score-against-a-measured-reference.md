# 0005. Present the score against a measured reference, not as an absolute

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Context.** Experiment 6 found the score ordinally valid but
uncalibrated: jamo-faithful readings by Japanese-L1 speakers average
79.6, median 81, p10 68.

**Decision.** The result view leads with where the score falls among
faithful readings (≥ median / p10–median / < p10), then shows the raw
score and the change since the previous attempt at the same sentence.
Cut points are read at runtime from `experiments/results/exp6_l2_validation.json`
(`src/reference.py`).

**Why.** Showing "83/100" implied 17 points of learner error that the
data does not support. The retry delta is the reading Experiments 1 and 4
support most directly.

**Consequence.** Re-running Exp 6 after fine-tuning moves the bands
automatically. The bottom band is deliberately not called "error":
P(score < p10 | faithful) = 10% is not P(error | score < p10), and the
deviation-detection AUC is 0.717 — informative, not diagnostic.
