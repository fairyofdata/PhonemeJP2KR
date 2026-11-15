"""Vowel formant measurement on synthetic vowels, and the two-take comparison."""

import numpy as np

from src.formants import compare_vowels, frame_formants, segment_formants, vowel_tokens
from src.scoring import AlignedPair
from src.ui import vowel_chart_html, vowel_chart_note

SR = 16000


def _resonate(x, f, bw):
    """Second-order resonator, written out so the test needs numpy only."""
    r = np.exp(-np.pi * bw / SR)
    c1, c2 = 2 * r * np.cos(2 * np.pi * f / SR), -r * r
    y = np.zeros_like(x)
    for n in range(len(x)):
        y[n] = (1 - r) * x[n] + c1 * (y[n - 1] if n else 0) + c2 * (y[n - 2] if n > 1 else 0)
    return y


def _vowel(f1, f2, f3=2500, f0=120, dur=0.3):
    x = np.zeros(int(SR * dur))
    x[::int(SR / f0)] = 1.0
    for f, bw in ((f1, 80), (f2, 90), (f3, 120)):
        x = _resonate(x, f, bw)
    return x


def test_open_and_mid_vowels_measure_within_twelve_percent():
    # LPC is pulled toward the nearest harmonic of f0 (here 120 Hz: 450 Hz
    # reads ≈ 495 Hz, the 4th harmonic is 480), hence 12 % and not tighter
    for f1, f2 in ((730, 1090), (600, 1000), (450, 800)):
        m1, m2 = segment_formants(_vowel(f1, f2), SR, 0, 0.3)
        assert abs(m1 / f1 - 1) < 0.12 and abs(m2 / f2 - 1) < 0.12


def test_close_vowels_keep_their_place():
    i1, i2 = segment_formants(_vowel(270, 2290, 3010), SR, 0, 0.3)
    u1, u2 = segment_formants(_vowel(300, 870, 2240), SR, 0, 0.3)
    assert i1 < 400 and u1 < 400                 # close
    assert abs(i2 / 2290 - 1) < 0.10 and abs(u2 / 870 - 1) < 0.10
    assert i2 > 2 * u2                           # front vs back


def test_silence_and_short_input_give_none():
    assert segment_formants(np.zeros(SR), SR, 0, 0.3) is None
    assert segment_formants(_vowel(700, 1100), SR, 0, 0.01) is None
    assert frame_formants(np.zeros(400), SR) is None


def test_vowel_tokens_measure_each_syllable_until_the_next():
    wave = np.concatenate([_vowel(730, 1090), _vowel(300, 870)])
    pairs = [AlignedPair("match", "ㅏ", "ㅏ", 0.0, 0.02, 0, 0),
             AlignedPair("sub", "ㅗ", "ㅜ", 0.3, 0.32, 1, 1),
             AlignedPair("match", "ㄴ", "ㄴ", 0.3, 0.32, 1, 1)]
    tokens = vowel_tokens(pairs, wave, SR, "아오")
    assert [(t["pos"], t["ref"], t["hyp"], t["syllable"]) for t in tokens] == [
        (0, "ㅏ", "ㅏ", "아"), (1, "ㅗ", "ㅜ", "오")]
    assert tokens[0]["f1"] > 600 and tokens[1]["f1"] < 400


def _tok(pos, ref, f1, f2, hyp=None):
    return {"pos": pos, "ref": ref, "hyp": hyp or ref, "syllable": "", "f1": f1, "f2": f2, "t": 0}


def test_scaling_removes_a_uniform_vocal_tract_difference():
    ref = [_tok(0, "ㅏ", 700, 1200), _tok(1, "ㅣ", 300, 2200), _tok(2, "ㅜ", 330, 800)]
    learner = [{**t, "f1": t["f1"] * 1.2, "f2": t["f2"] * 1.2} for t in ref]
    chart = compare_vowels(learner, ref, "SunHi")
    assert chart["scaled"] and abs(chart["scale"] - 1 / 1.2) < 0.01
    assert all(abs(t["d1"]) < 0.01 and abs(t["d2"]) < 0.01 for t in chart["tokens"])


def test_deviations_are_signed_log_ratios():
    ref = [_tok(0, "ㅏ", 700, 1200), _tok(1, "ㅣ", 300, 2200), _tok(2, "ㅓ", 600, 1100),
           _tok(3, "ㅡ", 350, 1500)]
    learner = [dict(t) for t in ref]
    learner[2] = _tok(2, "ㅓ", 450, 800, hyp="ㅗ")      # ㅓ said like ㅗ: closer, rounder
    chart = compare_vowels(learner, ref)
    eo = next(t for t in chart["tokens"] if t["pos"] == 2)
    assert eo["d1"] < -0.15 and eo["d2"] < -0.15   # closer and backer/rounder than the reference
    assert "hints" not in eo                        # measured, never turned into advice


def test_too_few_shared_vowels_are_not_scaled():
    chart = compare_vowels([_tok(0, "ㅏ", 800, 1300)], [_tok(0, "ㅏ", 700, 1200), _tok(5, "ㅣ", 300, 2200)])
    assert not chart["scaled"] and chart["scale"] == 1.0 and len(chart["tokens"]) == 1
    assert "補正していません" in vowel_chart_note(chart)
    assert "指示を出しません" in vowel_chart_note(chart)


def test_chart_html_draws_both_takes_and_escapes():
    ref = [_tok(0, "ㅏ", 700, 1200), _tok(1, "ㅣ", 300, 2200), _tok(2, "ㅓ", 600, 1100)]
    learner = [dict(t) for t in ref]
    learner[2] = {**_tok(2, "ㅓ", 450, 800, hyp="ㅗ"), "syllable": "<b>"}
    html = vowel_chart_html(compare_vowels(learner, ref, "<i>"))
    assert html.count("<circle") == 2 * 3 + 2      # two per vowel + legend
    assert "<b>" not in html and "<i>" not in html
    assert "測定できませんでした" in vowel_chart_html({"tokens": []})
