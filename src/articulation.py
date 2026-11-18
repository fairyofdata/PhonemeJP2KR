"""Mouth-shape contrasts: the sound the model heard vs how the target is made.

For each detected error that a midsagittal picture can show, the result
view puts two figures side by side:

  - left: the typical articulation of the sound the acoustic channel
    (Wav2Vec2) recognised, and
  - right: the articulation of the target sound,

with a fixed instruction for getting to the right one. The left figure is
*not* a measurement of the learner's tongue or lips — it is the textbook
shape of the category the model picked. The UI says so; the measured side
of the story is the vowel chart (src/formants.py).

The figures are stills of CHIMERA's articulatory model, rendered once by
tools/capture_articulation.mjs from assets/articulation/poses.json; the
instructions are a table here. Nothing in this view is decided by a model
or the LLM: the (target, heard) pair comes straight from the alignment.

Laryngeal contrasts (lenis/aspirated/tense) differ in the glottis and in
breath, not in the shape of the mouth, so they get the instruction without
figures.
"""

import base64
import json
from functools import lru_cache
from pathlib import Path

from .scoring import classify_pair

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "articulation"

VOWEL_POSES = {
    "ㅓ": "vowel_eo", "ㅕ": "vowel_eo",
    "ㅗ": "vowel_o", "ㅛ": "vowel_o",
    "ㅡ": "vowel_eu", "ㅢ": "vowel_eu",   # ㅢ starts from the ㅡ shape
    "ㅜ": "vowel_u",
    "ㅣ": "vowel_i",
}
CODA_POSES = {
    "ㄴ": "coda_n", "ㅁ": "coda_m", "ㅇ": "coda_ng",
    "ㄷ": "coda_t", "ㅂ": "coda_p", "ㄱ": "coda_k",
}

# how to make the target sound, keyed by the target jamo
VOWEL_HOW = {
    "ㅓ": "唇は丸めず、力を抜いて開いたままにします。あごを「オ」より下げて、口の中を縦に広く保ちます。",
    "ㅗ": "唇を小さくすぼめて前へ突き出します。あごはあまり下げません（日本語の「オ」より唇を丸く、狭く）。",
    "ㅕ": "「ㅣ」の構えから始めて ㅓ に移ります。ㅓ の部分は唇を丸めず、あごを下げて口の中を縦に広く。",
    "ㅛ": "「ㅣ」の構えから始めて ㅗ に移ります。ㅗ の部分は唇を小さくすぼめて前へ。",
    "ㅡ": "唇は丸めずに横へ引いたまま（「イ」の唇）、舌を奥へ引きます。",
    "ㅜ": "唇をしっかりすぼめて前へ突き出します。日本語の「ウ」より唇を丸く、前に出します。",
    "ㅢ": "唇を横に引いた ㅡ の口から始めて、すばやく ㅣ へ移ります。最初の ㅡ を省かないようにします。",
}
CODA_HOW = {
    "ㄴ": "舌先を上の前歯の裏の歯ぐきに付けて止めます。唇は開いたまま、息は鼻へ抜けます。",
    "ㅁ": "上下の唇を閉じて止めます。舌はどこにも付けず、息は鼻へ抜けます。",
    "ㅇ": "舌先は下の歯の裏に置いたまま、舌の奥を上あごの奥（軟口蓋）に付けて止めます。口は開いたまま、息は鼻へ抜けます。",
    "ㄱ": "舌の奥を上あごの奥（軟口蓋）に付けて止め、離さずに終えます（破裂させません）。",
    "ㄷ": "舌先を上の歯ぐきに付けて止め、離さずに終えます（破裂させません）。",
    "ㅂ": "上下の唇を閉じて止め、開かずに終えます（破裂させません）。",
    "ㄹ": "舌先を上の歯ぐきに軽く付けたまま、舌の両脇から息を流して終えます。",
}
CODA_NOTE = ("日本語の「ん」「っ」は後ろの音に合わせて位置が変わりますが、"
             "韓国語のパッチムはそれぞれ決まった位置で止めます。")

_LENIS = set("ㄱㄷㅂㅈㅅ")
_ASPIRATED = set("ㅋㅌㅍㅊ")
_TENSE = set("ㄲㄸㅃㅉㅆ")
LARYNGEAL_HOW = {
    "lenis": "軽い息を伴って柔らかく出します。文頭では、続く母音を低めの音程で始めます。",
    "aspirated": "強い息を一気に出します（口の前に手をかざすと息が当たるくらい）。続く母音は高めの音程で始めます。",
    "tense": "喉を締め、息をほとんど出さずに硬く短く出します（小さな「っ」の直後のように）。続く母音は高めの音程で始めます。",
}
LARYNGEAL_NOTE = ("平音・激音・濃音の違いは舌や唇の形ではなく、喉（声門）の緊張と息の量の違いなので、"
                  "断面図では示せません。")

FIGURE_TAGS = {
    "vowel_ʌ_o_confusion", "vowel_jʌ_jo_confusion", "vowel_ɯ_u_confusion",
    "diphthong_ɰi_monophthongization", "nasal_coda_confusion", "stop_coda_confusion",
    "vowel_epenthesis", "coda_deletion", "laryngeal_confusion",
}


@lru_cache(maxsize=None)
def poses() -> dict:
    with open(ASSET_DIR / "poses.json", encoding="utf-8") as f:
        return json.load(f)["poses"]


@lru_cache(maxsize=None)
def pose_data_uri(name: str) -> str:
    """The figure as a data: URI (Streamlit markdown cannot reference files)."""
    data = (ASSET_DIR / f"{name}.webp").read_bytes()
    return "data:image/webp;base64," + base64.b64encode(data).decode()


def _laryngeal_class(jamo: str) -> str:
    if jamo in _ASPIRATED:
        return "aspirated"
    if jamo in _TENSE:
        return "tense"
    return "lenis"


def _syllable(target_text: str, pos) -> str:
    if pos is None or not (0 <= pos < len(target_text)):
        return ""
    return target_text[pos]


def _contrast(pairs, idx: int, tag: str, target_text: str):
    """One contrast for pairs[idx], or None when the tag has no figure/instruction."""
    p = pairs[idx]
    item = {"tag": tag, "ref": p.ref, "hyp": p.hyp, "ref_ipa": p.ref_ipa,
            "hyp_ipa": p.hyp_ipa, "syllable": _syllable(target_text, p.ref_pos),
            "target_pose": None, "heard_pose": None, "how": "", "note": ""}
    if tag in ("vowel_ʌ_o_confusion", "vowel_jʌ_jo_confusion", "vowel_ɯ_u_confusion",
               "diphthong_ɰi_monophthongization"):
        if p.ref not in VOWEL_HOW:
            return None
        item.update(target_pose=VOWEL_POSES.get(p.ref), heard_pose=VOWEL_POSES.get(p.hyp),
                    how=VOWEL_HOW[p.ref])
    elif tag in ("nasal_coda_confusion", "stop_coda_confusion"):
        item.update(target_pose=CODA_POSES.get(p.ref), heard_pose=CODA_POSES.get(p.hyp),
                    how=CODA_HOW.get(p.ref, ""), note=CODA_NOTE)
    elif tag == "coda_deletion":
        item.update(target_pose=CODA_POSES.get(p.ref),
                    how=f"パッチム {p.ref} が聞き取れませんでした。" + CODA_HOW.get(p.ref, ""))
    elif tag == "vowel_epenthesis":
        # the coda the vowel was added after: the nearest target jamo before it
        prev = next((pairs[j] for j in range(idx - 1, -1, -1) if pairs[j].op != "ins"), None)
        coda = prev.ref if prev else ""
        item.update(ref=coda, ref_ipa=prev.ref_ipa if prev else "",
                    syllable=_syllable(target_text, prev.ref_pos if prev else None),
                    target_pose=CODA_POSES.get(coda), heard_pose=VOWEL_POSES.get(p.hyp),
                    how=(f"パッチム {coda} の形で止めたまま音を終えます。止めた形を開くと、"
                         f"後ろに母音 {p.hyp} が付いて聞こえます。" if coda else
                         "パッチムの形で止めたまま音を終えます。") + CODA_HOW.get(coda, ""))
    elif tag == "laryngeal_confusion":
        item.update(how=LARYNGEAL_HOW[_laryngeal_class(p.ref)], note=LARYNGEAL_NOTE)
    else:
        return None
    return item


def contrasts(pairs, target_text: str, limit: int = 8) -> list:
    """Mouth-shape contrasts for the errors in an alignment, one per
    (tag, target, heard) — a repeated error is shown once.

    When there are more than ``limit``, every error type gets a card before
    any type gets a second one, and within a type a card with both figures
    comes first; the chosen cards keep their order in the sentence.
    """
    found, seen = [], set()
    for i, p in enumerate(pairs):
        if p.op == "match":
            continue
        tag = (classify_pair(pairs, i) or {}).get("tag")
        if tag not in FIGURE_TAGS:
            continue
        item = _contrast(pairs, i, tag, target_text)
        if not item:
            continue
        key = (item["tag"], item["ref"], item["hyp"])
        if key not in seen:
            seen.add(key)
            found.append(item)
    if len(found) <= limit:
        return found

    def both_figures(item):
        return bool(item["target_pose"] and item["heard_pose"])

    order = {id(c): n for n, c in enumerate(found)}
    firsts, rest, tags = [], [], set()
    for c in sorted(found, key=lambda c: (not both_figures(c), order[id(c)])):
        (rest if c["tag"] in tags else firsts).append(c)
        tags.add(c["tag"])
    chosen = (firsts + rest)[:limit]
    return sorted(chosen, key=lambda c: order[id(c)])
