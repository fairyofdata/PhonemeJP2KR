# Exp 3b — G2P benchmark: sampling and scoring protocol

Written and committed **before** the engine was run on any benchmark item.
The git history shows this file, the frame, and the sampler landing in a
commit that precedes the scorer and its results. Nothing below may be
changed after scoring except to fix a typo; any change to the rules means
a new benchmark version with its own seed.

## Why a second set

`g2p_heldout.tsv` (Exp 3) was assembled while the engine was being built.
Items that failed were labelled out of scope, and most of the morph bucket
is the failures `src/morphology.py` was written to fix. It stays as the CI
regression gate. It cannot estimate how the engine does on words nobody
chose, which is what this set is for.

## Sampling frame

`nikl_learner_vocab.tsv`: 국립국어원 「한국어 학습용 어휘 목록」 (2003),
5,965 rows, the standard vocabulary list for learners of Korean. It was
chosen because the app's users are learners, and because nobody working on
this engine picked its words.

Frame rules, fixed in advance:

1. Drop rows with POS `고` (proper nouns, 63 rows) and `불` (contracted
   forms such as 걔, 그래서, 14 rows).
2. Strip the two-digit homograph number from the word (`가격03` → `가격`).
   Drop the row if what is left is not all Hangul syllables
   (`도쿄(동경)`, `베이징(북경)`).
3. The unit is the **unique spelling**. Rows sharing a spelling (the same
   word as a noun and an adverb, or two homographs) collapse into one item
   whose gold is the union over all of them (rule 3 under *Gold*).

## Rule environments (spelling + POS only, never engine output)

For each pair of adjacent syllables in a word, with C1 the coda of the
first and O2/V2 the onset/vowel of the second:

| tag | environment |
|---|---|
| `liaison` | C1 is any coda except ㅇ, and O2 = ㅇ (includes ㅎ-deletion, 좋아) |
| `nasalisation` | C1 ∈ obstruent codas (below) and O2 ∈ {ㄴ, ㅁ, ㄹ}; or C1 ∈ {ㅁ, ㅇ} and O2 = ㄹ |
| `tensification` | C1 ∈ obstruent codas ∪ {ㄾ} and O2 ∈ {ㄱ, ㄷ, ㅂ, ㅅ, ㅈ}; or the POS is a verb/adjective (`동`, `형`, `보`), the last syllable is 다 and the coda before it is ㄴ, ㄵ, ㅁ or ㄻ |
| `lateralisation` | C1 = ㄴ and O2 = ㄹ; or C1 ∈ {ㄹ, ㄾ, ㅀ} and O2 = ㄴ |
| `aspiration` | C1 ∈ {ㅎ, ㄶ, ㅀ} and O2 ∈ {ㄱ, ㄷ, ㅈ, ㅅ}; or C1 ∈ obstruent codas and O2 = ㅎ |
| `palatalisation` | C1 ∈ {ㄷ, ㅌ, ㄾ}, O2 ∈ {ㅇ, ㅎ} and V2 = ㅣ |
| `n_insertion` | C1 is any coda (ㅇ included), O2 = ㅇ and V2 ∈ {ㅣ, ㅑ, ㅕ, ㅛ, ㅠ} |
| `cluster` | a double coda (ㄳ ㄵ ㄶ ㄺ ㄻ ㄼ ㄽ ㄾ ㄿ ㅀ ㅄ) that is word-final or followed by an onset other than ㅇ |

Obstruent codas = 표준발음법 제23항's set: ㄱ ㄲ ㅋ ㄳ ㄺ ㄷ ㅅ ㅆ ㅈ ㅊ ㅌ ㅂ ㅍ ㄼ ㄿ ㅄ.

A tag marks only that the rule *could* apply. Whether it does (같이 has a
`n_insertion` environment, but no ㄴ is inserted) is for the dictionary to
say. A word can carry several tags.

## Draw

* Seed `20261121`. Sort the frame's unique spellings by code point, then
  shuffle once with `random.Random(20261121).shuffle`. Every stratum walks
  this one permutation from the start.
* `random` stratum: the first **150** spellings that have gold.
* One stratum per tag: the first **40** spellings carrying that tag that
  have gold; all of them if fewer than 40 exist.
* A spelling drawn into several strata is one item, scored once.
* The only reason a drawn spelling may be skipped is that the dictionary
  gives no gold (below). Skips are logged with their reason and position
  in the permutation, and the walk continues to the next spelling. This
  depends on the dictionary alone and is settled before the engine runs.

## Gold

Source: 표준국어대사전 web edition (kdict.korean.go.kr/standard), read by
`experiments/build_g2p_benchmark.py`, which stores the entry numbers.

1. Search the spelling. Candidates are the entries whose headword, with
   `-`, `^`, spaces and the homograph superscript removed, equals it.
2. For each frame row with that spelling: if its gloss column starts with
   Hanja, keep the candidates whose original-language field equals that
   Hanja. Otherwise (or if no candidate matched the Hanja) keep the
   candidates whose part of speech includes the row's POS
   (명→명사, 동→동사, 형→형용사, 부→부사, 의→의존 명사, 관→관형사,
   대→대명사, 수→수사, 감→감탄사, 보→보조 동사 or 보조 형용사).
3. Gold is every reading in the 발음 field of every kept entry. A field
   such as `[사회/사훼]` gives two accepted readings. Readings in the 활용
   field (inflected forms) are not used.
4. Normalise each reading by deleting the vowel-length mark `ː` and any
   spaces or hyphens. The engine does not model vowel length.
5. No gold if no candidate is kept or no kept entry has a 발음 field.

## Scoring

* Prediction = `src.g2p.to_surface(spelling)`, stripped. Correct if it
  equals any accepted reading.
* Scored twice: with the morphology layer as installed (the app's
  configuration) and with it disabled (rules only). The first is the
  headline.
* Reported: accuracy over all items, accuracy on the `random` stratum (an
  unbiased estimate for the frame, since the per-rule strata over-sample
  rule environments), and accuracy per tag over every item carrying that
  tag. Each with a 95% Wilson interval.
* **No scope exclusions.** Every item with gold is in the denominator,
  including 사잇소리 compounds and Sino-Korean ㄹ+ㄷ/ㅅ/ㅈ tensification,
  which the engine is known not to model. Failures are listed in full.
  Labelling a failure's cause afterwards is description; it never removes
  the item from any count.
