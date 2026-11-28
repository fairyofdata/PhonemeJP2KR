# 0002. Score text similarity over ASR output, not model confidence

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Context.** The classic approach to pronunciation scoring is Goodness of
Pronunciation (Witt & Young, 2000) — a likelihood ratio from the acoustic
model.

**Decision.** Score 1 − PER between the G2P surface form of the target
and of the ASR hypothesis, at the jamo level.

**Why.** Experiment 6b, same 615 clips and same acoustic model: the
alignment score beat CTC-GOP on every axis (상/하 AUC 0.818 vs 0.606,
correlation with human level 0.473 vs 0.153, deviation detection 0.717 vs
0.635).

**Consequence.** The score inherits the ASR's blind spots. Anything that
does not change the transcript — rule application, voicing, intonation —
is invisible (see [L1_TAXONOMY.md](../L1_TAXONOMY.md)).
