# 0003. Both sides pass the same G2P

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Decision.** Target and hypothesis are converted to surface form before
alignment, so 감사합니다 and 감사함니다 are the same string.

**Consequence (intended).** Orthographic variation in ASR output stops
being an error.

**Consequence (unintended).** Rule non-application by the learner is
erased as well: a learner who says [합니다] without nasalisation is
transcribed `합니다`, which the G2P maps to [함니다]. This is the single
biggest structural limitation of the current design, and it needs a
pronunciation-faithful (phone-level) recogniser to fix, not more rules.
