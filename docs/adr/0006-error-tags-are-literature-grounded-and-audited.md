# 0006. Error tags are literature-grounded, and audited for detectability

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Decision.** `src/scoring.py` tags Japanese-L1 interference patterns
drawn from contrastive studies; [L1_TAXONOMY.md](../L1_TAXONOMY.md) maps them
against Lee (2022)'s eleven-category inventory and states, per category,
whether this architecture can detect it.

**Why.** An inventory taken from the literature says what *should* occur;
it does not say what this pipeline can *see*. Publishing the gap is
stronger than implying full coverage.

**Consequence.** 8 of 11 categories are implemented. Experiment 7 (script
ready, run pending) will say which of them actually separate proficiency
in real speech rather than firing on ASR noise.
