# Decision Record

Load-bearing choices, why they were made, and what they cost. Newest last.
One decision per file (`NNNN-short-title.md`, next number). Each entry is meant to be enough to re-open the
decision later without re-deriving the context. Experiment numbers refer to
[EVALUATION.md](../EVALUATION.md). A reversed decision is not deleted; its status
becomes `superseded by NNNN`.

| No. | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-the-llm-never-measures.md) | The LLM never measures | accepted | recorded 2026-09-21 |
| [0002](0002-score-text-similarity-over-asr-output-not-model.md) | Score text similarity over ASR output, not model confidence | accepted | recorded 2026-09-21 |
| [0003](0003-both-sides-pass-the-same-g2p.md) | Both sides pass the same G2P | accepted | recorded 2026-09-21 |
| [0004](0004-morphology-as-a-separate-optional-layer.md) | Morphology as a separate, optional layer | accepted | recorded 2026-09-21 |
| [0005](0005-present-the-score-against-a-measured-reference.md) | Present the score against a measured reference, not as an absolute | accepted | recorded 2026-09-21 |
| [0006](0006-error-tags-are-literature-grounded-and-audited.md) | Error tags are literature-grounded, and audited for detectability | accepted | recorded 2026-09-21 |
| [0007](0007-drop-edge-noise-by-timing-never-by-shape.md) | Drop edge noise by timing, never by shape | accepted | recorded 2026-09-21 |
| [0008](0008-history-stores-the-whole-analysis-and-the-clip.md) | History stores the whole analysis, and the clip | accepted | recorded 2026-09-21 |
| [0009](0009-system-fonts-no-webfont.md) | System fonts, no webfont | accepted | recorded 2026-09-21 |
| [0010](0010-ascii-only-launcher.md) | ASCII-only launcher | accepted | recorded 2026-09-21 |
| [0011](0011-three-channels-plus-one-notation-word-view-from.md) | Three channels plus one notation; word view from the scorer's alignment | accepted | recorded 2026-09-21 |
| [0012](0012-admin-text-input-scripted-audio-a-given.md) | Admin text input: scripted audio, a given transcript, forced alignment | accepted | recorded 2026-09-22 |
| [0013](0013-ipa-beside-every-reading-and-a-phone-channel.md) | IPA beside every reading, and a phone channel compared without the G2P | accepted | recorded 2026-09-22 |
| [0014](0014-two-readings-of-the-target-chosen-per-word.md) | Two readings of the target, chosen per word boundary | accepted | recorded 2026-09-24 |
| [0015](0015-admin-takes-are-labelled-and-kept-out-of-the.md) | Admin takes are labelled and kept out of the learner's statistics | accepted | recorded 2026-09-30 |
| [0016](0016-what-of-experiments-1-and-4-runs-in-ci.md) | What of Experiments 1 and 4 runs in CI | accepted | recorded 2026-10-01 |
| [0017](0017-the-llm-half-of-experiment-1-as-a-scheduled.md) | The LLM half of Experiment 1 as a scheduled evaluation | accepted | recorded 2026-10-01 |
| [0018](0018-mouth-shapes-for-what-the-model-heard-no-vowel.md) | Mouth shapes for what the model heard; no vowel instructions | accepted | recorded 2026-11-15 |
| [0019](0019-a-timeout-per-model-and-openai-when-every-gemini.md) | A timeout per model, and OpenAI when every Gemini model fails | accepted | recorded 2026-11-20 |
| [0020](0020-readme-names-and-record-dates.md) | README file names README_KR.md and README_JP.md; record dates for undated decisions | accepted | 2026-11-28 |
| [0021](0021-experiment-1-takes-the-first-model-that-answers.md) | Experiment 1 takes the first model that answers, then keeps it | accepted | 2026-12-07 |

Old numbers: moved from `docs/DECISIONS.md` on 2026-11-28. Decision 1-19 there is 0001-0019 here (same number), so older references such as "DECISIONS 16" mean 0016.
