"""Mouth-shape contrasts: which figures and instructions an error gets."""

import json

from src.articulation import (
    ASSET_DIR, CODA_POSES, FIGURE_TAGS, LARYNGEAL_NOTE, VOWEL_POSES, contrasts, pose_data_uri,
    poses,
)
from src.scoring import score_pronunciation
from src.ui import ARTIC_INTRO, articulation_html


def _contrasts(target, hyp):
    return contrasts(score_pronunciation(target, hyp).pairs, target)


def test_vowel_confusion_shows_heard_and_target_shapes():
    [c] = _contrasts("서울", "소울")
    assert (c["tag"], c["ref"], c["hyp"]) == ("vowel_ʌ_o_confusion", "ㅓ", "ㅗ")
    assert (c["heard_pose"], c["target_pose"]) == ("vowel_o", "vowel_eo")
    assert c["syllable"] == "서"
    assert "唇は丸めず" in c["how"]


def test_direction_matters_for_the_instruction():
    [c] = _contrasts("소리", "서리")
    assert (c["heard_pose"], c["target_pose"]) == ("vowel_eo", "vowel_o")
    assert "すぼめて" in c["how"]


def test_nasal_and_stop_codas_show_place():
    [c] = _contrasts("산", "상")
    assert (c["heard_pose"], c["target_pose"]) == ("coda_ng", "coda_n")
    assert "舌先" in c["how"] and "「ん」" in c["note"]
    [c] = _contrasts("밥", "박")
    assert (c["heard_pose"], c["target_pose"]) == ("coda_k", "coda_p")


def test_epenthesis_contrasts_the_held_coda_with_the_added_vowel():
    [c] = _contrasts("밥", "바브")
    assert c["tag"] == "vowel_epenthesis"
    assert (c["ref"], c["hyp"]) == ("ㅂ", "ㅡ")
    assert (c["heard_pose"], c["target_pose"]) == ("vowel_eu", "coda_p")
    assert c["syllable"] == "밥"


def test_coda_deletion_has_no_heard_figure():
    [c] = _contrasts("밥", "바")
    assert c["target_pose"] == "coda_p" and c["heard_pose"] is None


def test_laryngeal_gets_instruction_but_no_figures():
    [c] = _contrasts("딸", "달")
    assert c["target_pose"] is None and c["heard_pose"] is None
    assert c["note"] == LARYNGEAL_NOTE and "喉" in c["how"]
    [c] = _contrasts("탈", "달")
    assert "強い息" in c["how"]


def test_repeated_errors_are_shown_once():
    cs = _contrasts("서서", "소소")
    assert len(cs) == 1


def test_every_referenced_pose_has_a_figure():
    defined = poses()
    for name in set(VOWEL_POSES.values()) | set(CODA_POSES.values()):
        assert name in defined
        assert (ASSET_DIR / f"{name}.webp").exists()
        assert pose_data_uri(name).startswith("data:image/webp;base64,")
    with open(ASSET_DIR / "poses.json", encoding="utf-8") as f:
        assert "MIT" in json.load(f)["source"]


def test_html_states_that_the_left_figure_is_not_a_measurement():
    html = articulation_html(_contrasts("서울", "소울"))
    assert ARTIC_INTRO in html
    assert "測ったものではない" in html
    assert html.count("<img ") == 2
    assert "CHIMERA" in html


def test_html_escapes_and_handles_empty():
    assert "検出されませんでした" in articulation_html([])
    evil = "<script>x</script>"
    html = articulation_html([{"tag": evil, "ref": evil, "hyp": evil, "ref_ipa": evil,
                               "hyp_ipa": evil, "syllable": evil, "target_pose": None,
                               "heard_pose": None, "how": evil, "note": evil}])
    assert "<script>" not in html


def test_every_error_type_gets_a_card_before_repeats():
    # the README demo take (record 13): two epentheses come first in the
    # sentence, but the ㅓ/ㅗ and both coda cards must still be shown
    target = "화려한 도시를 그리며 찾아왔네 그 곳은 춥고도 험한 곳"
    hyp = "하료한 도시를 그리며 차즈아와네 그 고순 추부고도 호망 곡"
    pairs = score_pronunciation(target, hyp).pairs
    every = contrasts(pairs, target, limit=99)
    cs = contrasts(pairs, target, limit=6)
    tags = [c["tag"] for c in cs]
    assert len(every) > 6 and len(cs) == 6
    assert {"vowel_ʌ_o_confusion", "nasal_coda_confusion", "stop_coda_confusion"} <= set(tags)
    assert len(set(tags)) == 6                     # six types, no repeat yet
    assert cs == [c for c in every if c in cs]      # still in sentence order
    # at the default limit the take shows every figure type but ㅢ, once each
    shown = [c["tag"] for c in contrasts(pairs, target)]
    assert sorted(shown) == sorted(FIGURE_TAGS - {"diphthong_ɰi_monophthongization"})
