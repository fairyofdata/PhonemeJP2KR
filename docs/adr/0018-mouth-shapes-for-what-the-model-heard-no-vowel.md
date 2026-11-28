# 0018. Mouth shapes for what the model heard; no vowel instructions

- Status: accepted · recorded 2026-11-15 (git, the decision date itself is not recorded)

**Context.** Learners asked to be shown, not told: "you said it like
this, the target is made like that". A midsagittal picture is the usual
way to show it. [CHIMERA](https://github.com/jamesondh/chimera-vocal-synth)
(MIT) draws a live head whose tongue, lips, jaw and soft palate follow an
articulator state, and it ships calibrated targets for vowels and
consonant places. It is a synthesizer, though: it cannot infer
articulation from a recording, and its own speech is not intelligible
enough to replace the reference TTS.

**Decision.** A 「口の形」 tab with two figures per error: the typical
articulation of the sound the acoustic channel recognised, and that of
the target, with a fixed instruction per phone pair
(`src/articulation.py`). The figures are stills of CHIMERA's head at its
own targets, rendered once by `tools/capture_articulation.mjs` and
committed; the app never runs CHIMERA. The left figure is labelled as
what the *model heard*, not a measurement of the learner's mouth.
Laryngeal contrasts get the instruction without figures — the difference
is in the glottis and breath. The (heard, target) pair comes from the
alignment, so the view adds no model and no LLM; it is re-derived from
the stored transcript, so older records get it too.

The measured counterpart — F1/F2 per vowel against the reference voice
(`src/formants.py`) — is kept, but only as an admin research view with
no advice.

**Why.** Experiment 8: two native voices already differ by a median
0.16 log ratio per vowel token; no threshold up to 0.40 keeps false
instructions below 10 % (at 0.15: 54 %). Pooled over 26 sentences, two
natives still differ by up to 0.20 in F1 for one vowel — as much as a
Japanese voice reading katakana shifts ㅓ (−0.15 to −0.23). An instruction
from one reference voice would tell correct speakers to change. The same
rule as the drills: no feedback the system cannot back with evidence.

**Consequence.** The figures cannot be wrong about the learner, because
they claim nothing about the learner — but they are only as good as the
acoustic channel's category. Re-rendering them depends on CHIMERA's
internals (the store's actions found through React's fiber tree); if the
site changes, the committed figures stay valid and only the generator
needs updating. Vowel instructions wait for a native distribution
(EVALUATION Future Work 5).
