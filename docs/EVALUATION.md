# Empirical Evaluation

Eight executed experiments validate the system's core claims — including
real Japanese-accented Korean speech (Exp 6) and a head-to-head against
the classic GOP baseline (Exp 6b) — and a recruited-rater study (Exp 5)
is fully designed and harness-ready.
All scripts live in [`experiments/`](../experiments/) and write raw
results to `experiments/results/*.json`. Every number below is
reproducible by re-running the scripts (Exp 1 requires a Gemini API key;
Exp 2/4/6/6b require the ASR models; Exp 6/6b additionally require a local
copy of the AI-Hub corpus, which its license forbids redistributing).

---

## Experiment 1 — Reproducibility: LLM-generated IPA scoring (v1) vs deterministic G2P (v2)

**Question.** The pre-refactor system asked the LLM to transcribe both
sentences to IPA and scored the Levenshtein distance between those strings.
Is that a valid measurement instrument?

**Method.** The identical input pair (target 감사합니다, ASR hypothesis
감사하무니다 — a typical epenthesis error) was scored 10 times by each
method. v1 yielded 9 valid runs out of 10 attempts: one attempt failed
all three API retries and left no result (its cause was not recorded). v1 replicates the original prompt logic verbatim, including
`temperature=0.2`. Script: [`exp1_reproducibility.py`](../experiments/exp1_reproducibility.py).

**Results.**

| Method | mean | sd | range | distinct IPA transcriptions of the *same* target |
|---|---|---|---|---|
| v1 — LLM-generated IPA | 91.9 | 1.45 | 89–93 | **4** (`[kamsahamnida]`, `kamsahamnida`, `kɐm.sɐ.ɦɐm.ni.dɐ`, `[kam.sa.ham.ni.da]`) |
| v2 — deterministic G2P | 92.0 | **0.0** | 92–92 | 1 |

**Interpretation.** v1's score fluctuates over a 5-point range on identical
input because the LLM freely varies bracketing, syllable delimiters, and
vowel symbols (ɐ vs a, ɦ vs h) between calls — the Levenshtein distance then
measures transcription-style noise, not pronunciation. A learner practicing
the same sentence twice could see their "score" move without any change in
their speech. This experiment is the quantitative justification for the
measure-deterministically/interpret-with-LLM architecture.

**In CI.** The deterministic half only: the same pair is scored 10 times
and must have sd 0 and match the recorded 92
([`tests/test_exp1_determinism.py`](../tests/test_exp1_determinism.py)).
The LLM half is not a pass/fail gate — its variation is what is being
measured (ADR 0016). It runs as a scheduled job instead
([`.github/workflows/llm-eval.yml`](../.github/workflows/llm-eval.yml),
weekly and on demand): 10 LLM scorings of the same input, saved as a CI
artifact, never written over the recorded result (ADR 0017). The model
is the first in the app's list that answers, kept for all 10 scorings
and named in the artifact (ADR 0021); the recorded result above
predates that and does not name its model.

---

## Experiment 2 — Discriminant validity via synthetic error injection

**Question.** Does the pipeline actually assign lower scores to speech
containing typical Japanese-L1 errors?

**Method.** For 10 target sentences, two clips were synthesized with the
same neural TTS voice: the correct sentence, and an error-injected version
encoding typical L1 patterns (vowel epenthesis, ㅓ→ㅗ, coda repair, …).
Both ran through the full pipeline (ffmpeg → Wav2Vec2 → G2P → jamo
alignment). Script: [`exp2_error_discrimination.py`](../experiments/exp2_error_discrimination.py).

**Results.**

| Metric | Value |
|---|---|
| Pairwise ranking accuracy (correct > error) | **8/10 (80%)** |
| Correct-audio score | 85.8 ± 23.5 |
| Error-audio score | 75.5 ± 17.3 |
| Mean gap | 10.3 points |

**Failure analysis (the interesting part).**

- **괜찮아요** (misranked): Wav2Vec2 transcribed even the *correct* native
  TTS clip as 근로아 (score 25). This is a direct instance of the documented
  confound — the acoustics channel cannot distinguish its own ASR error from
  a pronunciation error. Mitigation on the roadmap: fine-tuning on accented
  Korean and CTC-confidence gating.
- **맛있어요 → 마시소요** (tie): the ASR recognized the error-injected clip
  as the correct sentence, i.e. the acoustic model's implicit lexical bias
  "auto-corrected" the perturbation. Small segmental perturbations near
  high-frequency words can be absorbed by the recognizer.

**Threats to validity.** TTS renders segmental errors with native prosody,
so this is a controlled perturbation study of pipeline sensitivity — not an
evaluation on genuine L2 speech. The natural next step is a human-rater
correlation study (system score vs native-speaker ratings, Spearman ρ) on
recordings of Japanese learners; see Future Work.

---

## Experiment 3 — G2P regression set

**Question.** Does the engine keep handling the cases it was built and
fixed for?

**What this set is, and is not.** It was first written up as a held-out
generalization test. It is not one: the items were collected while the
engine was being built, items it failed were labelled out of scope, and 9
of the 17 morph items are the failures `src/morphology.py` was later
written to fix. 100% here means no regression, not that the engine
generalizes. The generalization estimate is **Experiment 3b**.

**Method.** A 73-item set with gold labels from 표준국어대사전
pronunciation fields, in three buckets: 51 items exercising the
context-free rule pipeline (disjoint from the unit-test examples),
17 items exercising the morphology-conditioned layer (added with
`src/morphology.py`; serves as its regression gate), and 5 items that are
out of scope by design (사잇소리 tensification in native compounds, which
needs semantic compound analysis). Data:
[`experiments/data/g2p_heldout.tsv`](../experiments/data/g2p_heldout.tsv).
The core and morph buckets run in CI as a regression gate (`--check`).

**Results.**

| Bucket | Accuracy |
|---|---|
| Core (context-free phonological rules) | **51/51 = 100%** |
| Morph (morphology-conditioned, Kiwipiepy layer) | **17/17 = 100%** |
| Out-of-scope (semantics-dependent 사잇소리) | 0/5 = 0% (expected) |

The morphology-conditioned bucket covers the categories that were
out-of-scope failures before the Kiwipiepy layer existed: ㄴ-insertion
(꽃잎→[꼰닙]), stem tensification with POS disambiguation in context
(신발을 신고→[신바를 신꼬] vs the noun 신고→[신고]), exceptional cluster
resolution (밟다→[밥따]), liaison blocking (맛없다→[마덥따]), and
Sino-Korean ㄴ+ㄹ→[ㄴㄴ] (의견란→[의견난]). Remaining out-of-scope items
(강가→[강까], 밤길→[밤낄]) require knowing whether a compound is a native
사잇소리 compound — information not present in POS tags.

**Note on library comparison.** A head-to-head with `g2pK` was attempted but
the library cannot be installed on Windows/Python 3.13 (its `python-mecab-ko`
dependency fails to build). A comparison on Linux CI is future work.

---

## Experiment 3b — G2P accuracy on words nobody picked

**Question.** On words chosen without looking at the engine, how often
does `to_surface` give the dictionary's standard pronunciation?

**Method.** The protocol
([`g2p_bench_protocol.md`](../experiments/data/g2p_bench_protocol.md))
was committed before the engine was run on any item, and the item list
and gold were committed before the scorer existed (git history:
`90506af` → `c4c9df8` → scorer).

* **Frame.** 국립국어원 「한국어 학습용 어휘 목록」 (2003, 5,965 rows;
  [`nikl_learner_vocab.tsv`](../experiments/data/nikl_learner_vocab.tsv)),
  minus proper nouns and contracted forms, as 5,470 unique spellings.
* **Rule environments** are tagged from spelling and POS alone (e.g. an
  obstruent coda before ㄴ/ㅁ/ㄹ is a nasalisation environment). The
  builder never imports the engine.
* **Draw.** One shuffle with seed 20261121. Walking it gives a `random`
  stratum (first 150 spellings) and one stratum per rule (first 40
  carrying that environment; all of them for lateralisation, 41 in the
  frame, and palatalisation, 12). This gives 373 unique items.
* **Gold.** The 발음 field of the matching 표준국어대사전 entry, read
  automatically from kdict.korean.go.kr, with the entry number stored per
  item ([`g2p_benchmark.tsv`](../experiments/data/g2p_benchmark.tsv)).
  Entries are matched by Hanja where the list gives it, else by POS. Both
  readings are accepted where the dictionary gives two (사회 [사회/사훼]).
  Vowel length is dropped. Ten drawn spellings had no gold (not a
  headword, or no 발음 field) and were skipped by rule before scoring
  ([`g2p_benchmark_skipped.tsv`](../experiments/data/g2p_benchmark_skipped.tsv)).
  Ten items checked by hand against the dictionary text all matched.
* **No scope exclusions.** 사잇소리 and Sino-Korean tensification count
  like everything else.

Scripts: [`build_g2p_benchmark.py`](../experiments/build_g2p_benchmark.py)
(draw + gold, network once, then cached),
[`exp3b_g2p_benchmark.py`](../experiments/exp3b_g2p_benchmark.py)
(scoring, offline); results:
[`exp3b_g2p_benchmark.json`](../experiments/results/exp3b_g2p_benchmark.json).

**Results** (95% Wilson intervals; per-rule rows count every item with
that environment, whichever stratum drew it):

| | With morphology layer (app) | Rules only |
|---|---|---|
| **All items** | **355/373 = 95.2%** [92.5, 96.9] | 336/373 = 90.1% [86.6, 92.7] |
| **Random stratum** (unbiased for the frame) | **144/150 = 96.0%** [91.5, 98.2] | 141/150 = 94.0% [89.0, 96.8] |
| Liaison | 63/65 = 96.9% [89.5, 99.2] | 57/65 = 87.7% |
| Nasalisation | 40/40 = 100% [91.2, 100] | 39/40 = 97.5% |
| Tensification | 62/64 = 96.9% [89.3, 99.1] | 47/64 = 73.4% |
| Lateralisation | 37/39 = 94.9% [83.1, 98.6] | 37/39 = 94.9% |
| Aspiration | 52/57 = 91.2% [81.1, 96.2] | 52/57 = 91.2% |
| Palatalisation | **7/12 = 58.3%** [31.9, 80.7] | 7/12 = 58.3% |
| ㄴ-insertion | 43/45 = 95.6% [85.2, 98.8] | 39/45 = 86.7% |
| Cluster simplification | 39/40 = 97.5% [87.1, 99.6] | 26/40 = 65.0% |

**All 18 failures** (with the morphology layer), grouped by cause after
scoring. The grouping describes the failures and removes none of them:

| Cause | Items (gold → engine) |
|---|---|
| ㄷ + 히 gives [티], not [치] (표준발음법 제17항 붙임) | 묻히다 [무치다] → [무티다], 닫히다 [다치다] → [다티다], 굳히다 [구치다] → [구티다], 갇히다 [가치다] → [가티다] |
| Palatalisation applied where 이 is not a suffix | 곧이어 [고디어] → [고지어] |
| Tensification not visible in spelling: Sino-Korean ㄹ + ㄷ/ㅅ/ㅈ (제26항), Sino-Korean exceptions, 사잇소리 compounds | 발생 [발쌩], 결석하다 [결써카다], 다양성 [다양썽], 중요성 [중요썽], 평가하다 [평까하다], 대가 [대까], 산속 [산쏙], 물고기 [물꼬기], 발걸음 [발꺼름] (engine: no tensing) |
| Tensification after the adnominal ending -ㄹ (제27항) | 쓸데없다 [쓸떼업따] → [쓸데업따] |
| ㄴ + ㄹ read [ㄴㄴ] across a Sino-Korean morpheme boundary (제20항 다만) | 등산로 [등산노] → [등살로], 생산력 [생산녁] → [생살력] |
| A combination the dictionary does not print | 외갓집 [외가찝/웨갇찝] → [외갇찝] |

The last item is arguably a notation artifact: 제30항 allows [ㄷ] for
사이시옷 and 제4항 allows [웨] for ㅚ, so [외갇찝] follows the rules,
but the dictionary prints only two of the four combinations, so by the
protocol it is a failure.

**Fixed after the measurement: ㄷ + 히.** The numbers above are the
engine as it was measured (scorer commit `d6ee07d`). The ㄷ + 히 bug was
then fixed in `src/g2p.py`: the ㅎ step now gives [ㅊ] when a coda ㄷ
meets 히, and only before ㅣ, as the standard words it, so 맏형 stays
[마텽]. With the fix, the results file the script writes now reads
359/373 = 96.2% [93.8, 97.8] overall and palatalisation 11/12. The
random stratum stays 144/150, since none of the four words were in it.
These four items are now development data for that rule, so the 96.0%
random-stratum figure remains the generalization claim. Not covered:
ㄷ + 혀 in inflected forms (닫혀 [다처] still comes out [다텨]). The
standard states the rule only for 히, and a context-free ㅕ rule would
break 맏형.

**Interpretation.**
1. On a random draw from the learner vocabulary the engine matches the
   dictionary **96.0%** of the time (lower bound 91.5%). That is the
   number to quote for generalization. All six random-stratum failures
   are tensification that the spelling does not show.
2. The per-rule strata found a **rule bug** that the regression set
   never exercised: ㄷ + 히 → [ㅊ] (묻히다, 닫히다). It is 4 of the 12
   palatalisation items, and a context-free fix, not a scope question.
   It was fixed only after this measurement was committed (see above),
   so the table stays a measurement of the engine as it was.
3. The morphology layer is worth 5 points overall. It accounts for most
   of the tensification (73% → 97%) and cluster (65% → 98%) gains: verb
   stems such as 앉다 [안따] and 넓다 [널따].
4. The 9 tensification misses are the known limitation (README:
   사잇소리 needs semantics). Exp 3 had labelled such items out of scope
   and left them out of the score. Here they are counted, and they are
   the largest single source of error.

**Threats to validity.** The gold is one dictionary's citation form of
the word in isolation. Sentence-level effects (linking across words) are
not tested. The frame is learner vocabulary, which leans toward common
and Sino-Korean words. The per-rule cells are small (12 to 65 items), so
their intervals are wide. Read the palatalisation cell for the bug it
exposes, not as an estimate.

---

## Experiment 4 — Graded severity monotonicity (human-rating surrogate)

**Question.** Without human ratings, can we still test whether the score
tracks error *severity*, not just error presence?

**Method.** For 5 base sentences, four TTS clips were synthesized at
severity 0–3, where severity *k* applies the first *k* cumulative error
injections (all attested Japanese-L1 patterns: epenthesis, ㅓ→ㅗ,
laryngeal confusion, coda repair, ŋ-loss). The injected error count is a
controlled ground-truth severity ordinal; a valid scorer must decrease
monotonically. 20 clips, full pipeline.
Script: [`exp4_severity_monotonicity.py`](../experiments/exp4_severity_monotonicity.py).

**Results.**

| Metric | Value |
|---|---|
| Spearman ρ (severity vs score) | **−0.702** [95% bootstrap CI −0.928, −0.325] |
| Mean score by severity 0→3 | 91.8 → 88.2 → 78.0 → 74.8 (strictly decreasing) |
| Monotonic step rate | 13/15 (87%) |
| Perfectly monotone sentences | 4/5 |

**Failure analysis.** The one non-monotone ladder (비빔밥을 먹었어요) had
its *severity-0* clip scored 71 — Wav2Vec2 misrecognized the correct
native TTS audio, the same ASR-error confound documented in Experiment 2.
One ladder (서울에서 만나요) plateaued at 85 for severities 1–3: the
recognizer absorbed the later perturbations, compressing ordinal
resolution at high error densities.

**In CI.** The scoring half only. The ASR hypotheses of the 20 clips are
saved once, locally, to `experiments/data/exp4_asr_fixture.json`;
`--check` re-scores them with the current scorer and fails if ρ weakens
by more than 0.05, or more than one extra step of 15 breaks, relative to
the fixture's own baseline. TTS and ASR do not run in CI.

**Re-run (2026-10-01).** Generating the fixture meant synthesizing the
20 clips again with the same TTS voice. The recognized text changed, 3 of
the 20 clips scored differently, and the same scorer gave
ρ = −0.599 [95% CI −0.871, −0.175], monotonic steps 80% (12/15), mean
score by severity 91.8 → 82.6 → 78.0 → 69.8. The recorded run above is
kept as it is; both are reported. The fixture's baseline is the re-run,
because the gate checks the scorer on fixed input, not the TTS.
The CI still excludes zero in the re-run.

**Interpretation.** The CI excludes zero: the score is a statistically
significant monotone function of controlled error severity. Combined with
Exp 2 this establishes ordinal sensitivity; absolute calibration against
human judgment remains for Exp 5.

---

## Experiment 5 — Human-rater correlation study (designed; awaiting recordings)

The decisive validity test — system score vs native listeners' ratings of
genuine Japanese-accented Korean — cannot run until recordings exist.
Everything except the data is done:

- **Protocol** (materials, ≥5 speakers × 10 sentences, ≥3 native raters,
  anchored 1–5 intelligibility rubric, blinding, consent, pre-registered
  threshold ρ ≥ 0.6 and interpretation rules):
  [docs/HUMAN_EVAL_PROTOCOL.md](HUMAN_EVAL_PROTOCOL.md)
- **Analysis harness** (Spearman/Pearson + bootstrap CIs, inter-rater
  reliability, per-speaker breakdown; CSV in → JSON report out):
  [`exp5_human_correlation.py`](../experiments/exp5_human_correlation.py)
- **Harness verified** end-to-end via `--selftest` (synthesizes 5 TTS
  clips + dummy ratings and runs the identical code path).

The corpus-label route documented in the protocol (§9) has since been
executed as **Experiment 6** below: it validates the score against AI-Hub
human signals at scale, but its labels rate overall speech level and its
transcriptions are orthographic — the anchored pronunciation-specific
ratings of this protocol remain the missing precision axis.

---

## Experiment 6 — Validation on real Japanese-accented Korean speech (AI-Hub L2 corpus)

**Question.** Everything up to Exp 4 used synthetic (TTS-perturbed) audio.
Does the score carry signal on *genuine* L2 speech — and how much of it is
drowned by the ASR-error confound that Exp 2/4 identified?

**Data.** AI-Hub dataset 131 (외국인 한국어 발화 음성 데이터, Japanese-L1
subset), Validation split: 16,435 read-aloud utterances with three human
signals per clip — the script the learner read (`Reading`), what native
transcribers actually heard (`ReadingLabelText`, deviating from the script
in ~20% of clips), and a per-utterance speech-level rating
(`SentenceSpeechLV` 상/중/하). A stratified sample of **615 clips from 198
speakers** (all 215 하-rated read-aloud clips + 200 each of 상/중, fixed
seed) ran through the full acoustics pipeline (Wav2Vec2-CTC → G2P → jamo
alignment). Script: [`exp6_l2_validation.py`](../experiments/exp6_l2_validation.py);
the corpus itself is license-restricted and stays local (gitignored).

**Results.**

| Axis | Metric | Value |
|---|---|---|
| A. Agreement with human transcribers | Spearman ρ, system score vs jamo deviation transcribers heard | **0.322** [95% CI 0.246, 0.391] |
| | AUC detecting transcriber-noted reading deviations | **0.717** [0.665, 0.764] |
| B. Proficiency association | Spearman ρ, system score vs speech-level rating | **0.473** [0.409, 0.535] |
| | AUC 상 vs 하 / 상 vs 중 / 중 vs 하 | **0.818** / 0.637 / 0.720 |
| | Speaker-level ρ vs TOPIK grade (n=55 speakers) | 0.317 |
| | Mean system score by level 상/중/하 | 83.1 / 79.2 / 71.8 (monotone) |
| ASR noise floor | Mean system-vs-heard score on faithful readings (n=483) | **79.6** (median 81, p10 68) |

**Interpretation.**

1. **The ordinal signal is real.** On genuine accented speech the score
   separates 상 from 하 speech-level ratings at AUC 0.818 and decreases
   monotonically across levels. This is the first evidence on real L2
   audio, not synthetic perturbations.
2. **Absolute scores are not calibrated.** Even when transcribers heard a
   faithful reading, the acoustics channel scored it 79.6 on average —
   the ASR-error confound of Exp 2/4, now quantified on real data. A
   learner-facing absolute score ("your pronunciation is 80/100") is not
   defensible with the current off-the-shelf acoustic model; rankings and
   within-learner progress deltas are.
3. **The floor is partly signal, not noise.** 하-rated speakers also read
   faithfully (mean heard-score 98.8 vs 99.7 for 상) — the transcription
   channel is ceiling-limited — yet the system still separates the levels.
   The acoustics channel is responding systematically to accent strength,
   which is exactly the property a pronunciation scorer needs; fine-tuning
   should convert this raw sensitivity into calibrated measurement.

**Threats to validity.** `SentenceSpeechLV` rates overall speech level
(fluency included), not pronunciation alone, and speakers skew proficient
(TOPIK 5–6) — both attenuate correlations (range restriction), so the
reported values are conservative lower bounds. `ReadingLabelText` is
orthographic: transcribers normalise phone-level accent into standard
spelling, so axis A validates *deviation detection*, not fine phonetic
scoring. Axis-A ρ is further attenuated by the ceiling in heard scores
(median 100 at every level).

**Implication for the demo.** Because the absolute score is uncalibrated,
the app no longer presents it as one: it reports where the score falls in
this faithful-reading distribution (≥ median 81 / 68–80 / < p10 68) and the
change since the learner's previous attempt at the same sentence
([`src/reference.py`](../src/reference.py) reads the cut points from this
experiment's results file).

**Reproducibility note.** The numbers above were computed from the scores
cached in `run_results.jsonl` at run time. Since then the G2P gained
표준발음법 §5 (ㅢ/져 realization) and the scorer reads word boundaries as
one phrase where that fits the speech better (ADR 0014), which can
only raise a score at such a boundary. `analyze` (and 6b, 7 and the plots)
now re-score the cached texts with the current scorer and print how many
clips changed, so a re-run on the data machine updates the table without
re-running the ASR. Until then the table and the app's reference band
(p10 68, median 81) reflect the earlier scorer.

---

## Experiment 6b — GOP baseline: three-way comparison on the same sample

**Question.** The field's classic pronunciation scorer is Goodness of
Pronunciation (Witt & Young, 2000) — a likelihood-ratio statistic from the
acoustic model, no text decoding involved. Does this project's
decode-then-align approach actually beat it, or merely differ from it?

**Method.** A CTC variant of GOP was computed for the same 615 clips from
the same Wav2Vec2 model the pipeline already uses:
`GOP = (ll_forced − ll_free) / n_frames`, where `ll_forced` is the CTC
log-likelihood of the target transcript (summed over all valid alignments)
and `ll_free` is the unconstrained greedy-path log-likelihood — the
standard denominator that cancels audio-quality and duration effects. The
CTC target is the orthographic script (the model's own training-transcript
convention; 0.27% of target tokens are out-of-vocabulary and dropped,
touching 77/615 clips). Script:
[`exp6b_gop_baseline.py`](../experiments/exp6b_gop_baseline.py); raw
results: [`exp6b_gop_threeway.json`](../experiments/results/exp6b_gop_threeway.json).

**Results — System (jamo alignment) vs GOP against every human signal:**

| Metric | System | GOP |
|---|---|---|
| Spearman ρ vs transcriber-heard deviation | **0.322** [0.246, 0.391] | 0.197 [0.120, 0.266] |
| Deviation-detection AUC | **0.717** [0.665, 0.764] | 0.635 [0.582, 0.683] |
| Spearman ρ vs speech-level rating | **0.473** [0.409, 0.535] | 0.153 [0.073, 0.228] |
| AUC 상 vs 하 / 상 vs 중 / 중 vs 하 | **0.818** / 0.637 / 0.720 | 0.606 / 0.541 / 0.568 |
| Speaker-level ρ vs TOPIK | **0.317** | 0.144 |

Scorer agreement: ρ(System, GOP) = 0.666 — correlated but far from
redundant.

![Score distributions by speech level](assets/exp6_score_by_level.png)

![ROC curves: System vs GOP](assets/exp6_roc.png)

**Interpretation.** The alignment-based score dominates the GOP baseline
on every axis, and the margin is largest exactly where it matters for a
CAPT product (상/하 discrimination: 0.818 vs 0.606). A plausible
mechanism: the likelihood ratio absorbs everything that makes the audio
unlike the model's training distribution — channel, speaking rate,
accent-global effects — while decoding-then-aligning quantises frame-level
uncertainty into a discrete hypothesis before comparison, discarding
nuisance variance but keeping segmental errors. This is independent,
real-data support for the project's core architectural bet (score text-level
similarity over ASR output rather than raw model confidences), consistent
with the morpheme-similarity findings of the 발음평가 개선 literature cited
in the README.

**Threats to validity.** This GOP is utterance-level and uses the same
non-adapted acoustic model as the system — it is a fair same-budget
baseline, not the strongest possible GOP (phone-level GOP over a
fine-tuned, phoneme-output model would be stronger, and is exactly what
the fine-tuning roadmap enables). Both scorers share one acoustic model,
so their errors are not independent.

## Experiment 8 — Can a vowel chart against one reference voice tell a learner which way to move?

**Question.** The mouth-shape view (decision 18) shows what the acoustic
model *heard*; a vowel chart would add what was *said*: F1/F2 of each
vowel in the learner's recording against the same vowel in the same word
read by the reference TTS voice, after one log-mean vocal-tract scale
(Nearey 1978). Turning a difference into an instruction ("lower the
jaw") is only honest if two *native* readings do not already differ by
that much.

**Method.** The 27 drill sentences, each read by the three Korean
reference voices (SunHi, InJoon, Hyunsu) and placed by forced alignment
on the known text — so the spread below is speaker + measurement, not
recognition error. 「숟가락 주세요」 was skipped: 숟 is not in the
Wav2Vec2 vocabulary, so it cannot be aligned. Every ordered voice pair is
compared exactly as the app would (`compare_vowels`), giving 710 vowel
tokens. A Japanese voice (Nanami) reading the rule-based katakana of each
sentence is the positive control. Script:
[`exp8_vowel_hint_calibration.py`](../experiments/exp8_vowel_hint_calibration.py);
measurements: [`exp8_vowel_tokens.json`](../experiments/data/exp8_vowel_tokens.json);
results: [`exp8_vowel_hint_calibration.json`](../experiments/results/exp8_vowel_hint_calibration.json).

**Results — per token.** max(|d1|, |d2|) between two native voices
(log ratio, 0.16 ≈ 17 %):

| | p50 | p90 | p95 |
|---|---|---|---|
| Native vs native, 710 tokens | 0.164 | 0.496 | 0.637 |

Share of native tokens that would get an instruction:

| Threshold | 0.10 | 0.15 | 0.20 | 0.25 | 0.30 | 0.35 | 0.40 |
|---|---|---|---|---|---|---|---|
| False-instruction rate | 71.5 % | 54.1 % | 40.3 % | 31.0 % | 22.5 % | 18.6 % | 15.5 % |

No candidate reaches the 10 % target.

**Results — pooled over the sentence set.** Median deviation per (voice
pair, vowel) with at least 8 tokens. Between natives it reaches 0.202 in
F1 (ㅡ, InJoon vs Hyunsu) and 0.101 in F2. The katakana reading's ㅓ —
the Japanese-L1 shift the chart would most want to show — sits at
−0.229 / −0.147 / −0.151 in F1 against the three voices: the expected
direction (オ is closer than ㅓ), but no larger than two native voices
differ from each other.

**Interpretation.** The measurement works — a native-vs-katakana shift
shows up in the expected direction once pooled — but against one
reference voice it cannot separate a learner's error from ordinary
speaker difference, per token or pooled. The app therefore gives no
vowel instructions; the chart stays as an admin-only research view
(decision 18).

**Threats to validity.** All "speakers" are neural TTS voices, and the
control is TTS reading katakana, not L2 speech. Natural native speakers
probably differ *more* than three voices from one TTS vendor, which only
strengthens the negative result. A usable version would compare against
a native *distribution* (many speakers per vowel and context), not one
voice — see Future Work.

---

## Future Work (evaluation)

1. **Execute Experiment 5** — collect recordings per
   [HUMAN_EVAL_PROTOCOL.md](HUMAN_EVAL_PROTOCOL.md) with anchored 1–5
   *pronunciation* ratings; Exp 6 covered the scale axis with corpus
   labels, Exp 5 covers the precision axis that those labels cannot
   (speech-level ratings conflate fluency; transcriptions are
   orthographic).
2. ~~GOP baseline~~ — **done as Experiment 6b** (utterance-level CTC-GOP;
   the alignment-based method wins on every axis). The remaining stronger
   variant — phone-level GOP over a fine-tuned phoneme-output model — folds
   into item 3.
3. **Accent-aware acoustic model** — fine-tune Wav2Vec2 on the AI-Hub
   Japanese-L1 training split (131k read-aloud utterances, 255 speakers,
   607 h, acquired locally and CRC-verified via `tools/verify_aihub131.py`).
   Success criterion is now concrete, thanks to Exp 6: raise the
   faithful-reading noise floor (79.6) toward the high 90s while keeping
   or improving the 상/하 AUC (0.818), then re-run the Exp 6b three-way
   comparison including phone-level GOP. Caveat from the taxonomy audit
   ([L1_TAXONOMY.md](L1_TAXONOMY.md)): AI-Hub labels are orthographic, so
   this lowers noise but cannot expose phonological-rule errors; those
   need pronunciation-faithful (phone-level) targets.
4. **Execute Experiment 7** — per-tag proficiency signal on the Exp 6
   sample ([`exp7_error_profile.py`](../experiments/exp7_error_profile.py));
   needs only the cached ASR output, no re-run.
5. **A native vowel distribution instead of one voice** — Experiment 8
   shows one reference voice cannot ground a vowel instruction. Measuring
   F1/F2 per vowel and context over many native speakers would give a
   region to compare against; a learner's pooled tendency outside that
   region (across their own takes) could then be named. Re-run
   Experiment 8's comparison against the region before showing it.
6. **Act on the remaining Exp 3b failures, then draw a fresh benchmark.**
   ㄷ + 히 → [ㅊ] is done. Still to decide: whether 제20항 다만 (등산로
   [등산노]) and 제27항 (-ㄹ + lenis) belong in the morphology layer, and
   whether ㄷ + 혀 (닫혀 [다처]) can be handled there. Once fixes are
   made against these 373 items, they become a development set too.
   Measure the next generalization claim on a new draw (a new seed, or
   items not yet drawn from the same permutation).
