"""Vowel formants (F1, F2) measured from the learner's audio.

The mouth-shape figures (src/articulation.py) show the sound the acoustic
model *heard*. This module measures what was *said*: the first two
formants follow the mouth closely enough to give a direction —

  - F1 rises as the mouth opens (jaw lower, tongue lower),
  - F2 falls as the tongue moves back or the lips round.

Where. Each vowel's syllable runs from its CTC timestamp to the next
syllable's; inside it, the nucleus is the voiced frames whose
pre-emphasised energy is within 60 % of the strongest voiced frame. The
pre-emphasis matters: a nasal murmur (the ㄴ of 만) is as loud as the
vowel but has almost nothing above 500 Hz, and without it the nucleus of
만 measured as the [n] (F1 ≈ 210 Hz). Voicing is checked first, so the
burst of ㅊ or ㅎ does not set the threshold either. The y-diphthongs
ㅕ/ㅛ are measured in the second half of the nucleus, after the glide.

How. Autocorrelation LPC per 25 ms Hamming frame (pre-emphasis 0.97,
order 2 + kHz), formants from the roots (bandwidth < 400 Hz), median over
the nucleus.

Against what. The same sentence read by the reference TTS voice and
placed on its audio by forced alignment, so each vowel is compared with
the same vowel in the same word. Two speakers' formants also differ by
vocal-tract length; one log-mean scale over the vowels both takes share
removes that (Nearey 1978). It is valid here because both takes say the
same vowels, so the mean is not biased by which vowels the sentence has.

What it is not. A directional instruction ("open the mouth more") per
vowel. Experiment 8 compared native TTS voices with each other exactly
this way: one vowel token already differs by a median 0.16 in log ratio,
and pooled over 26 sentences two native voices still differ by up to
0.20 in F1 for one vowel — as much as a Japanese voice reading katakana
shifts ㅓ. A single reference voice cannot say which way a learner should
move, so the chart is a research view (admin only) and gives no advice
(docs/adr/0018-mouth-shapes-for-what-the-model-heard-no-vowel.md).

Measurement only: numpy, deterministic, and nothing here touches the score.
"""

import numpy as np

MEASURED = set("ㅏㅐㅓㅔㅗㅜㅡㅣㅕㅛ")
_GLIDE_FIRST = set("ㅕㅛ")
_VOWELS = set("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")

FRAME_S = 0.025
HOP_S = 0.010
MIN_FORMANT, MAX_FORMANT, MAX_BANDWIDTH = 180.0, 5000.0, 400.0
DEFAULT_SEGMENT_S = 0.30     # last syllable: no next timestamp to end it
MAX_SEGMENT_S = 0.40
MIN_SHARED_FOR_SCALE = 3


def _lpc(x, order: int):
    """Autocorrelation LPC by Levinson–Durbin → [1, a1, …, a_order]."""
    r = np.correlate(x, x, mode="full")[len(x) - 1:len(x) + order]
    if r[0] <= 0:
        return None
    a = np.zeros(order + 1)
    a[0], err = 1.0, r[0]
    for i in range(1, order + 1):
        k = -(r[i] + np.dot(a[1:i], r[i - 1:0:-1])) / err
        a[1:i] = a[1:i] + k * a[i - 1:0:-1]
        a[i] = k
        err *= 1 - k * k
        if err <= 0:
            return None
    return a


def frame_formants(frame, sr: int):
    """(F1, F2) of one frame, or None."""
    x = np.asarray(frame, dtype=float)
    if x.size < 32 or not np.any(x):
        return None
    x = np.append(x[0], x[1:] - 0.97 * x[:-1]) * np.hamming(x.size)
    a = _lpc(x, 2 + sr // 1000)
    if a is None:
        return None
    roots = [z for z in np.roots(a) if z.imag > 0]
    cands = []
    for z in roots:
        f = np.angle(z) * sr / (2 * np.pi)
        bw = -sr / np.pi * np.log(abs(z))
        if MIN_FORMANT < f < MAX_FORMANT and bw < MAX_BANDWIDTH:
            cands.append(f)
    cands.sort()
    return (cands[0], cands[1]) if len(cands) >= 2 else None


def _voiced(frame, sr: int) -> bool:
    """A clear periodicity between 60 and 400 Hz."""
    x = frame - frame.mean()
    r = np.correlate(x, x, mode="full")[x.size - 1:]
    if r[0] <= 0:
        return False
    lo, hi = int(sr / 400), min(int(sr / 60), r.size - 1)
    return hi > lo and r[lo:hi].max() / r[0] > 0.3


def segment_formants(wave, sr: int, start: float, end: float, late: bool = False):
    """Median (F1, F2) over the vowel nucleus of [start, end), or None."""
    wave = np.asarray(wave, dtype=float)
    a, b = int(max(0.0, start) * sr), int(min(end, start + MAX_SEGMENT_S) * sr)
    seg = wave[a:min(b, wave.size)]
    n, hop = int(FRAME_S * sr), int(HOP_S * sr)
    if seg.size < n:
        return None
    frames = [seg[i:i + n] for i in range(0, seg.size - n + 1, hop)]
    frames = [f for f in frames if _voiced(f, sr)]
    if not frames:
        return None
    energy = np.array([np.sqrt(np.mean(np.diff(f, prepend=f[0]) ** 2)) for f in frames])
    if energy.max() <= 0:
        return None
    nucleus = [f for f, e in zip(frames, energy) if e >= 0.6 * energy.max()]
    if late:
        nucleus = nucleus[len(nucleus) // 2:]
    found = [ff for ff in (frame_formants(f, sr) for f in nucleus) if ff]
    if len(found) < 2:
        return None
    f1, f2 = np.median(np.array(found), axis=0)
    return float(f1), float(f2)


def vowel_tokens(pairs, wave, sr: int, target_text: str = "") -> list:
    """Measure every measurable vowel of an alignment that has timestamps.

    Returns [{"pos", "syllable", "ref", "hyp", "f1", "f2", "t"}], keyed by
    the target character index ``pos`` so two takes of one sentence can be
    joined.
    """
    timed = [(p.hyp_pos, p.start_time) for p in pairs
             if p.start_time is not None and p.hyp_pos is not None]
    tokens = []
    for p in pairs:
        if (p.op not in ("match", "sub") or p.ref not in MEASURED or p.hyp not in _VOWELS
                or p.start_time is None or p.ref_pos is None):
            continue
        later = [t for pos, t in timed if pos > p.hyp_pos and t > p.start_time]
        end = min(later) if later else p.start_time + DEFAULT_SEGMENT_S
        ff = segment_formants(wave, sr, p.start_time, end, late=p.ref in _GLIDE_FIRST)
        if ff:
            tokens.append({"pos": p.ref_pos, "ref": p.ref, "hyp": p.hyp,
                           "syllable": target_text[p.ref_pos] if p.ref_pos < len(target_text) else "",
                           "f1": round(ff[0]), "f2": round(ff[1]), "t": round(p.start_time, 2)})
    return tokens


def compare_vowels(learner: list, reference: list, voice: str = "") -> dict:
    """Join the two takes vowel by vowel and put the learner on the
    reference speaker's scale.

    Returns {"voice", "scale", "scaled", "tokens": [{… learner token …,
    "f1", "f2" (scaled), "ref_f1", "ref_f2", "d1", "d2"}]}, where d1/d2 are
    log ratios learner / reference.
    """
    ref_by_key = {(t["pos"], t["ref"]): t for t in reference}
    shared = [(t, ref_by_key[(t["pos"], t["ref"])]) for t in learner
              if (t["pos"], t["ref"]) in ref_by_key]
    scaled = len(shared) >= MIN_SHARED_FOR_SCALE
    scale = 1.0
    if scaled:
        logs_l = [np.log([t["f1"], t["f2"]]) for t, _ in shared]
        logs_r = [np.log([r["f1"], r["f2"]]) for _, r in shared]
        scale = float(np.exp(np.mean(logs_r) - np.mean(logs_l)))
    tokens = []
    for t, r in shared:
        f1, f2 = t["f1"] * scale, t["f2"] * scale
        d1, d2 = float(np.log(f1 / r["f1"])), float(np.log(f2 / r["f2"]))
        tokens.append({**t, "f1": round(f1), "f2": round(f2),
                       "ref_f1": r["f1"], "ref_f2": r["f2"],
                       "d1": round(d1, 3), "d2": round(d2, 3)})
    return {"voice": voice, "scale": round(scale, 3), "scaled": scaled, "tokens": tokens}
