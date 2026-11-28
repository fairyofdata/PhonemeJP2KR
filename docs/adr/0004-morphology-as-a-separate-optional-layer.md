# 0004. Morphology as a separate, optional layer

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Decision.** Context-free rules live in `src/g2p.py`; rules that need
morpheme boundaries live in `src/morphology.py` behind Kiwipiepy
(version-pinned), and the engine degrades to the context-free pipeline
when it is absent.

**Why.** Boundary detection is the only part that needs a tagger, and a
naive boundary turns 학생입니다 into \*[학쌩님니다].

**Consequence.** CI runs the full Experiment 3 regression gate with only pytest and
kiwipiepy installed — no torch, no models.
