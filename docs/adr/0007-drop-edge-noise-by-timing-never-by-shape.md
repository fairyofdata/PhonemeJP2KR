# 0007. Drop edge noise by timing, never by shape

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Context.** Recorder clicks and throat clears are decoded by the
LM-free channel into syllables and scored as insertions.

**Decision.** `src/preprocess.py` removes a leading/trailing chunk only
when it is separated from the speech by ≥ 0.35 s in the CTC character
offsets *and* removing it raises the score. At most two characters per
edge.

**Why.** An epenthetic vowel (밥 → 바브) looks like a stray syllable but
is continuous with the speech and is a real L1 error. Timing separates
the two; shape does not.

**Consequence.** Noise overlapping the speech is not removable this way.
The UI says what was excluded and a checkbox turns it off.
