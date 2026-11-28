"""Experiment 8 — How far apart two native readings' vowels measure.

The vowel chart (src/formants.py) gives a learner a direction ("open the
mouth more") when a vowel's scaled F1 or F2 differs from the reference
voice's by more than HINT_THRESHOLD in log ratio. That threshold has to
sit above the spread two *native* readings of the same sentence already
show — coarticulation, speaker style and measurement noise — or the chart
tells correct speakers to change.

Design. Every drill sentence (src/drills.py) read by the three Korean
reference voices; each ordered pair (one as "learner", one as reference)
is compared exactly as the app does, after the same vocal-tract scaling.
Both sides are placed by forced alignment on the known text, so the
spread here is measurement + speaker, not recognition error.

Reported: the distribution of max(|d1|, |d2|) per vowel token, and the
share of native tokens that would get a hint at each candidate threshold
(the false-hint rate). The app's threshold is the smallest candidate
keeping that rate at or below TARGET_FALSE_RATE.

Second, pooled over the whole sentence set, the median deviation per
(speaker pair, vowel): the size of a *systematic* difference between two
native speakers, against which a learner's tendency would have to stand
out. A Japanese voice reading the rule-based katakana of each sentence
(src/kana.py: ㅓ→オ, ㅡ→ウ, …) is the positive control — reported, not
used for any choice: TTS reading katakana is not L2 speech.

Result (2026-11-15, see docs/EVALUATION.md): no candidate threshold meets
the target — natives already differ by a median 0.16 per token — and the
pooled native differences (up to 0.20 in F1) are as large as the
katakana reading's ㅓ shift. The app therefore gives no vowel directions
(docs/adr/0018-mouth-shapes-for-what-the-model-heard-no-vowel.md).

Usage (local: TTS + Wav2Vec2):
  python experiments/exp8_vowel_hint_calibration.py
Writes experiments/data/exp8_vowel_tokens.json (measurements) and
experiments/results/exp8_vowel_hint_calibration.json.
  python experiments/exp8_vowel_hint_calibration.py --analyze
re-analyses the saved measurements (numpy only).
"""

import hashlib
import itertools
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

from src.drills import DRILLS  # noqa: E402
from src.formants import compare_vowels  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "data", "exp8_vowel_tokens.json")
OUT = os.path.join(os.path.dirname(__file__), "results", "exp8_vowel_hint_calibration.json")
VOICES = {"SunHi": "ko-KR-SunHiNeural", "InJoon": "ko-KR-InJoonNeural",
          "Hyunsu": "ko-KR-HyunsuMultilingualNeural"}
JP_VOICE = "ja-JP-NanamiNeural"
CANDIDATES = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
TARGET_FALSE_RATE = 0.10
MIN_POOLED = 8          # tokens of one vowel needed for a pooled median


def sentences():
    return [s for d in DRILLS for s in d["sentences"]]


def measure():
    import imageio_ffmpeg
    import librosa

    from src.asr import align_text, load_wav2vec_model
    from src.formants import vowel_tokens
    from src.g2p import is_hangul_syllable
    from src.kana import to_kana
    from src.scoring import score_pronunciation
    from src.tts import synthesize

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    proc, model = load_wav2vec_model()
    vocab = proc.tokenizer.get_vocab()
    out = {"voices": list(VOICES) + ["jp_kana"], "sentences": {}, "skipped": {}}
    for sent in sentences():
        text = "".join(c for c in sent if is_hangul_syllable(c) or c == " ").strip()
        # forced alignment needs every syllable in the model's vocabulary
        # (숟 of 숟가락 is not); the app's chart is likewise absent there
        missing = sorted({c for c in text if c != " " and c not in vocab})
        if missing:
            out["skipped"][sent] = missing
            print(f"{sent:<22} skipped: not in the Wav2Vec2 vocabulary: {' '.join(missing)}")
            continue
        out["sentences"][sent] = {}
        readings = {name: (vid, sent) for name, vid in VOICES.items()}
        readings["jp_kana"] = (JP_VOICE, to_kana(sent))
        for name, (vid, script) in readings.items():
            mp3 = os.path.join(tempfile.gettempdir(), f"exp8_{hashlib.md5((vid + script).encode()).hexdigest()}.mp3")
            if not (os.path.exists(mp3) or synthesize(script, vid, mp3)):
                raise RuntimeError(f"TTS failed: {name} {sent}")
            wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav").name
            subprocess.run([ff, "-y", "-i", mp3, "-ar", "16000", "-ac", "1", wav], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                ts = align_text(wav, text, proc, model)
                wave, _ = librosa.load(wav, sr=16000)
            finally:
                os.unlink(wav)
            pairs = score_pronunciation(sent, text, ts).pairs
            out["sentences"][sent][name] = vowel_tokens(pairs, wave, 16000, sent)
            print(f"{sent:<22} {name:<8} {len(out['sentences'][sent][name])} vowels")
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return out


def analyze(data):
    native = [v for v in data["voices"] if v in VOICES]
    spread, per_pair = [], {}
    for learner, ref in itertools.permutations(native, 2):
        vals = []
        for sent, takes in data["sentences"].items():
            chart = compare_vowels(takes[learner], takes[ref])
            vals += [max(abs(t["d1"]), abs(t["d2"])) for t in chart["tokens"]]
        per_pair[f"{learner}->{ref}"] = {"n": len(vals), "p50": round(float(np.median(vals)), 3),
                                         "p90": round(float(np.percentile(vals, 90)), 3)}
        spread += vals
    spread = np.array(spread)
    rates = {f"{c:.2f}": round(float(np.mean(spread > c)), 3) for c in CANDIDATES}
    chosen = next((c for c in CANDIDATES if np.mean(spread > c) <= TARGET_FALSE_RATE), None)

    # Pooled over a whole sentence set: per (learner, reference, vowel) the
    # median deviation. Natives give the size of a *systematic* speaker
    # difference; the katakana reading is the positive control.
    def medians(pairs):
        rows = []
        for learner, ref in pairs:
            by_vowel = {}
            for takes in data["sentences"].values():
                for t in compare_vowels(takes[learner], takes[ref])["tokens"]:
                    by_vowel.setdefault(t["ref"], []).append((t["d1"], t["d2"]))
            for v, ds in sorted(by_vowel.items()):
                if len(ds) >= MIN_POOLED:
                    m1, m2 = np.median(np.array(ds), axis=0)
                    rows.append({"learner": learner, "ref": ref, "vowel": v, "n": len(ds),
                                 "median_d1": round(float(m1), 3), "median_d2": round(float(m2), 3)})
        return rows

    native_rows = medians(itertools.permutations(native, 2))
    jp_rows = medians([("jp_kana", r) for r in native])

    result = {
        "n_sentences": len(data["sentences"]),
        "skipped_sentences": data.get("skipped", {}),
        "native_tokens": int(spread.size),
        "native_spread": {"p50": round(float(np.median(spread)), 3),
                          "p90": round(float(np.percentile(spread, 90)), 3),
                          "p95": round(float(np.percentile(spread, 95)), 3)},
        "per_pair": per_pair,
        "false_hint_rate": rates,
        "target_false_rate": TARGET_FALSE_RATE,
        "chosen_threshold": chosen,
        "pooled_min_tokens": MIN_POOLED,
        "native_systematic_max": {
            "d1": max(abs(r["median_d1"]) for r in native_rows),
            "d2": max(abs(r["median_d2"]) for r in native_rows)},
        "native_systematic": native_rows,
        "jp_kana_systematic": jp_rows,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    if "--analyze" in sys.argv:
        with open(DATA, encoding="utf-8") as f:
            analyze(json.load(f))
    else:
        analyze(measure())
