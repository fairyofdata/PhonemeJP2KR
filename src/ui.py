"""HTML/CSS building blocks for the Streamlit UI.

Every function returns a string and does no Streamlit calls, so the markup
is testable without a running app. Any text that comes from the learner,
the ASR or the LLM is escaped here.
"""

import base64
import json
from html import escape

from .articulation import pose_data_uri
from .labels import describe_error, explain_error, tag_label

# design tokens, mirrored in .streamlit/config.toml
INK = "#1d2433"
MUTED = "#687085"
LINE = "#e3e6ee"
ACCENT = "#3b5bdb"
# System fonts only: a webfont adds an external fetch that breaks the page
# when it is blocked or partially cached (observed: mangled glyphs in the
# 700-weight title while 400-weight body text rendered fine).
FONT = ('"Noto Sans JP", "Yu Gothic UI", "Hiragino Kaku Gothic ProN", "Meiryo", '
        '"Malgun Gothic", "Apple SD Gothic Neo", system-ui, sans-serif')
FONT_KR = ('"Noto Sans KR", "Malgun Gothic", "Apple SD Gothic Neo", '
           '"Yu Gothic UI", system-ui, sans-serif')

BAND_COLORS = {
    "typical_faithful": "#2b8a3e",
    "indeterminate": "#d08c00",
    "rare_for_faithful": "#d9480f",
}

GLOBAL_CSS = f"""
<style>
/* set on containers only: icon spans declare their own font and must keep it */
.stApp, .stApp button, .stApp input, .stApp textarea {{ font-family: {FONT}; }}
/* Streamlit's own stylesheet sets Source Sans (no CJK) on markdown content,
   and inheritance loses to it — so name the custom elements explicitly */
.stApp [class^="pc-"], .stApp [class*=" pc-"] {{ font-family: {FONT}; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp li, .stApp td, .stApp th,
.stApp [data-testid="stCaptionContainer"] {{ font-family: {FONT}; }}
.block-container {{ max-width: 1120px; padding-top: 2.2rem; padding-bottom: 4rem; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
.pc-header {{ display: flex; align-items: flex-end; justify-content: space-between;
  gap: 1rem; flex-wrap: wrap; margin-bottom: 1.2rem; }}
.pc-title {{ font-size: 1.65rem; font-weight: 700; color: {INK}; line-height: 1.2; }}
.pc-sub {{ color: {MUTED}; font-size: 0.92rem; margin-top: 0.25rem; }}
.pc-chips {{ display: flex; gap: 0.4rem; flex-wrap: wrap; }}
.pc-chip {{ font-size: 0.75rem; color: {MUTED}; border: 1px solid {LINE};
  border-radius: 999px; padding: 0.15rem 0.6rem; background: #fff; }}
.pc-eyebrow {{ font-size: 0.75rem; font-weight: 700; letter-spacing: 0.08em;
  text-transform: uppercase; color: {MUTED}; margin-bottom: 0.35rem; }}
.pc-target-kr {{ font-family: {FONT_KR}; font-size: 1.9rem;
  font-weight: 700; color: {INK}; line-height: 1.3; word-break: keep-all; }}
.pc-target-meta {{ display: grid; grid-template-columns: auto 1fr; gap: 0.2rem 0.8rem;
  margin-top: 0.6rem; font-size: 0.9rem; }}
.pc-target-meta dt {{ color: {MUTED}; }}
.pc-target-meta dd {{ margin: 0; color: {INK}; font-family: {FONT_KR}; }}
.pc-ipa {{ font-family: 'Charis SIL', 'Doulos SIL', 'Noto Sans', serif; }}

.pc-hero {{ border: 1px solid {LINE}; border-radius: 14px; background: #fff;
  padding: 1.3rem 1.5rem; display: grid; grid-template-columns: 1fr auto;
  gap: 0.6rem 1.5rem; align-items: center; }}
.pc-band {{ display: inline-flex; align-items: center; gap: 0.45rem; font-weight: 700;
  font-size: 1.15rem; color: var(--band); }}
.pc-band::before {{ content: ""; width: 0.7rem; height: 0.7rem; border-radius: 50%;
  background: var(--band); }}
.pc-band-text {{ color: {MUTED}; font-size: 0.9rem; margin-top: 0.3rem; line-height: 1.55; }}
.pc-score {{ text-align: right; }}
.pc-score .num {{ font-size: 3rem; font-weight: 700; color: {INK}; line-height: 1; }}
.pc-score .den {{ color: {MUTED}; font-size: 1rem; margin-left: 0.15rem; }}
.pc-delta {{ font-size: 0.85rem; margin-top: 0.35rem; color: {MUTED}; }}
.pc-delta b.up {{ color: #2b8a3e; }} .pc-delta b.down {{ color: #c92a2a; }}
.pc-meter {{ grid-column: 1 / -1; position: relative; height: 10px; border-radius: 6px;
  overflow: hidden; display: flex; margin-top: 0.4rem; }}
.pc-meter span {{ height: 100%; }}
.pc-meter-wrap {{ grid-column: 1 / -1; position: relative; }}
.pc-meter-marker {{ position: absolute; top: -4px; width: 3px; height: 18px;
  background: {INK}; border-radius: 2px; transform: translateX(-1px); }}
.pc-meter-scale {{ display: flex; justify-content: space-between; font-size: 0.72rem;
  color: {MUTED}; margin-top: 0.3rem; position: relative; height: 1rem; }}
.pc-meter-scale span {{ position: absolute; transform: translateX(-50%); }}

.pc-card {{ border: 1px solid {LINE}; border-radius: 12px; background: #fff;
  padding: 0.9rem 1rem; }}
.pc-card .kr {{ font-family: {FONT_KR}; font-size: 1.25rem;
  font-weight: 600; color: {INK}; margin: 0.25rem 0; word-break: keep-all; }}
.pc-card .note {{ color: {MUTED}; font-size: 0.8rem; line-height: 1.5; }}

.pc-chans {{ display: flex; flex-direction: column; gap: 0.6rem; }}
.pc-chan {{ border: 1px solid {LINE}; border-radius: 12px; background: #fff; padding: 0.75rem 1rem; }}
.pc-chan-head {{ display: flex; gap: 0.6rem; align-items: baseline; flex-wrap: wrap; }}
.pc-chan-head .pc-eyebrow {{ margin: 0; }}
.pc-chan .kr {{ font-family: {FONT_KR}; font-size: 1.15rem; font-weight: 600; color: {INK};
  margin: 0.2rem 0 0.1rem; word-break: keep-all; }}
.pc-chan .note, .pc-kana-note {{ color: {MUTED}; font-size: 0.8rem; line-height: 1.5; }}
.pc-kana {{ margin-top: 0.4rem; padding-top: 0.4rem; border-top: 1px dashed {LINE};
  font-size: 0.85rem; color: {INK}; }}
.pc-kana span {{ color: {MUTED}; font-size: 0.72rem; margin-right: 0.5rem; }}
.pc-kana-note {{ margin-top: 0.4rem; }}
.pc-words {{ display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.2rem 0 0.8rem; }}
.pc-wcol {{ display: flex; flex-direction: column; border: 1px solid {LINE}; border-radius: 10px;
  background: #fff; padding: 0.35rem 0.55rem; font-family: {FONT_KR}; font-size: 0.95rem;
  white-space: nowrap; }}
.pc-wcol > span.two {{ height: 2.75rem; display: flex; flex-direction: column;
  justify-content: center; line-height: 1.3; }}
.pc-wcol > span.one {{ height: 1.5rem; line-height: 1.5rem; }}
.pc-wcol i.pc-ipa {{ font-style: normal; font-size: 0.72rem; color: {MUTED}; }}
.pc-wcol s, .pc-wdetail s {{ color: #adb5bd; }}
.pc-wcol span.one.pc-ipa {{ font-size: 0.8rem; color: {INK}; }}
/* IPA differences: red phones, not the Hangul cell's background */
.pc-wcol .pc-ipa u, .pc-wcol.bad .pc-ipa u, .pc-wcol.heard .pc-ipa u,
.pc-wdetail .pc-ipa u {{ background: none; text-decoration: none;
  color: #c92a2a; font-weight: 700; }}
.pc-wcol .t {{ font-weight: 700; color: {INK}; }}
.pc-wcol .k {{ font-family: {FONT}; font-size: 0.75rem; color: {MUTED}; }}
.pc-wcol u {{ text-decoration: none; background: #fff3bf; border-radius: 3px; }}
.pc-wcol .gap {{ color: #adb5bd; }}
.pc-wcol.bad {{ border-color: #ffa8a8; background: #fff5f5; }}
.pc-wcol.bad u {{ background: #ffe3e3; }}
.pc-wcol.heard {{ border-color: #ffd43b; }}
.pc-wlabels {{ border-color: transparent; background: transparent; color: {MUTED};
  font-family: {FONT}; font-size: 0.72rem; padding-left: 0; }}
.pc-wdetail {{ display: grid; grid-template-columns: auto 1fr; gap: 0.25rem 0.9rem; margin: 0 0 0.8rem;
  font-size: 1.05rem; }}
.pc-wdetail dt {{ color: {MUTED}; font-size: 0.8rem; align-self: center; }}
.pc-wdetail dd {{ margin: 0; font-family: {FONT_KR}; color: {INK}; }}
.pc-wdetail small {{ color: {MUTED}; font-size: 0.8rem; }}
.pc-explain {{ list-style: none; padding: 0; margin: 0.2rem 0 0.8rem; }}
.pc-explain li {{ border-left: 3px solid #ff8787; padding: 0.2rem 0 0.2rem 0.7rem; margin-bottom: 0.5rem; }}
.pc-explain.heard li {{ border-left-color: #ffd43b; }}
.pc-explain.phone li {{ border-left-color: #9775fa; }}
.pc-wlink {{ align-self: center; color: {ACCENT}; font-size: 1.2rem; padding: 0 0.1rem;
  cursor: help; }}
.pc-linknote {{ color: {MUTED}; font-size: 0.82rem; margin: -0.4rem 0 0.7rem; }}
.pc-explain .ev {{ font-family: {FONT_KR}; color: {MUTED}; margin-left: 0.6rem; font-size: 0.85rem; }}
.pc-explain p {{ margin: 0.15rem 0 0; font-size: 0.88rem; color: {INK}; line-height: 1.6; }}

.pc-diff {{ display: flex; flex-wrap: wrap; gap: 0.45rem; padding: 0.4rem 0; }}
.pc-syl {{ display: inline-flex; gap: 2px; padding: 3px; border-radius: 10px;
  background: #eef0f6; align-items: flex-start; }}
.pc-syl.bad {{ background: #ffe3e3; }}
.pc-j {{ min-width: 2.1rem; text-align: center; border-radius: 8px; padding: 0.3rem 0.35rem;
  font-family: {FONT_KR}; font-size: 1.05rem; line-height: 1.15;
  border: 1px solid {LINE}; background: #fff; color: {INK}; }}
.pc-j small {{ display: block; font-size: 0.68rem; color: {MUTED}; }}
.pc-j.sub {{ background: #fff0f0; border-color: #ffc9c9; color: #c92a2a; }}
.pc-j.del {{ background: #f8f9fa; color: #adb5bd; text-decoration: line-through; }}
.pc-j.ins {{ background: #f3f0ff; border-color: #d0bfff; color: #6741d9; }}
.pc-legend {{ display: flex; gap: 1rem; font-size: 0.78rem; color: {MUTED}; flex-wrap: wrap; }}
.pc-legend i {{ display: inline-block; width: 0.7rem; height: 0.7rem; border-radius: 3px;
  margin-right: 0.3rem; vertical-align: -1px; border: 1px solid {LINE}; }}

.pc-errors {{ list-style: none; padding: 0; margin: 0.4rem 0 0; }}
.pc-errors li {{ display: flex; justify-content: space-between; gap: 1rem;
  border-bottom: 1px solid {LINE}; padding: 0.5rem 0; font-size: 0.92rem; }}
.pc-errors li:last-child {{ border-bottom: 0; }}
.pc-errors .ev {{ font-family: {FONT_KR}; color: {MUTED}; white-space: nowrap; }}

.pc-bars {{ display: flex; flex-direction: column; gap: 0.55rem; }}
.pc-bar-head {{ display: flex; justify-content: space-between; gap: 0.5rem;
  font-size: 0.86rem; margin-bottom: 0.25rem; }}
.pc-bar-head small {{ color: {MUTED}; font-size: 0.72rem; margin-left: 0.35rem; }}
.pc-bar {{ height: 8px; border-radius: 4px; background: #eef0f6; overflow: hidden; }}
.pc-bar span {{ display: block; height: 100%; background: {ACCENT}; border-radius: 4px; }}
.pc-bar-head .n {{ color: {MUTED}; }}
.pc-empty {{ color: {MUTED}; font-size: 0.9rem; padding: 0.6rem 0; }}

.pc-artic-intro {{ color: {MUTED}; font-size: 0.85rem; line-height: 1.6; margin: 0 0 0.7rem; }}
.pc-artic-intro b {{ color: {INK}; }}
.pc-artic {{ border: 1px solid {LINE}; border-radius: 12px; background: #fff;
  padding: 0.8rem 1rem; margin-bottom: 0.7rem; }}
.pc-artic-head {{ font-weight: 700; color: {INK}; font-size: 0.95rem; margin-bottom: 0.5rem; }}
.pc-artic-head .kr {{ font-family: {FONT_KR}; }}
.pc-artic-figs {{ display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  gap: 0.6rem; align-items: center; max-width: 600px; }}
.pc-artic figure {{ margin: 0; }}
.pc-artic img, .pc-artic-none {{ width: 100%; border-radius: 8px; display: block;
  aspect-ratio: 384 / 328; }}
.pc-artic img {{ background: #000; }}
.pc-artic-none {{ background: #f1f3f5; display: flex; align-items: center;
  justify-content: center; color: {MUTED}; font-size: 0.8rem; text-align: center; }}
.pc-artic figcaption {{ font-size: 0.75rem; color: {MUTED}; margin-bottom: 0.3rem; line-height: 1.4; }}
.pc-artic figcaption b {{ font-family: {FONT_KR}; font-size: 1rem; margin-left: 0.2rem; }}
.pc-artic .heard figcaption b {{ color: #c92a2a; }}
.pc-artic .target figcaption b {{ color: #2b8a3e; }}
.pc-artic-arrow {{ font-size: 1.3rem; color: {MUTED}; }}
.pc-artic .how {{ font-size: 0.9rem; line-height: 1.6; color: {INK}; margin: 0.6rem 0 0; }}
.pc-artic .note {{ font-size: 0.8rem; line-height: 1.5; color: {MUTED}; margin: 0.25rem 0 0; }}
.pc-artic-credit {{ font-size: 0.75rem; color: {MUTED}; line-height: 1.5; margin-top: 0.2rem; }}
.pc-vchart {{ border: 1px solid {LINE}; border-radius: 12px; background: #fff;
  padding: 0.6rem 0.8rem; max-width: 600px; }}
.pc-vchart svg {{ width: 100%; height: auto; display: block; }}
@media (max-width: 640px) {{
  .block-container {{ padding-top: 1.2rem; }}
  .pc-hero {{ grid-template-columns: 1fr; padding: 1.1rem; }}
  .pc-score {{ text-align: left; order: -1; }}
  .pc-target-kr {{ font-size: 1.5rem; }}
}}
</style>
"""


def header_html() -> str:
    chips = "".join(f'<span class="pc-chip">{c}</span>' for c in (
        "Whisper × Wav2Vec2", "標準発音法 G2P", "AI-Hub 615発話で検証済み"))
    return (
        '<div class="pc-header"><div>'
        '<div class="pc-title">韓国語 発音コーチ</div>'
        '<div class="pc-sub">日本語母語話者のための、音素レベルの発音分析とフィードバック</div>'
        f'</div><div class="pc-chips">{chips}</div></div>'
    )


def target_html(target: str, surface: str, ipa: str) -> str:
    return (
        '<div class="pc-eyebrow">発音ガイド</div>'
        f'<div class="pc-target-kr">{escape(target)}</div>'
        '<dl class="pc-target-meta">'
        f'<dt>標準発音</dt><dd>[{escape(surface)}]</dd>'
        f'<dt>IPA</dt><dd class="pc-ipa">/{escape(ipa)}/</dd>'
        '</dl>'
    )


def score_hero_html(score: int, band: dict, band_label: str, band_text: str,
                    ref: dict, previous: int = None) -> str:
    color = BAND_COLORS[band["band"]]
    p10, med = ref["p10"], ref["median"]
    meter = (
        f'<span style="width:{p10}%;background:#ffe8cc"></span>'
        f'<span style="width:{med - p10}%;background:#fff3bf"></span>'
        f'<span style="width:{100 - med}%;background:#d3f9d8"></span>'
    )
    delta = ""
    if previous is not None:
        diff = score - previous
        cls = "up" if diff > 0 else "down" if diff < 0 else ""
        delta = (f'<div class="pc-delta">この文の前回 {previous} 点から '
                 f'<b class="{cls}">{diff:+d}</b></div>')
    return (
        f'<div class="pc-hero" style="--band:{color}">'
        f'<div><div class="pc-band">{escape(band_label)}</div>'
        f'<div class="pc-band-text">参考範囲 {band["low"]}–{band["high"]} 点 · {escape(band_text)}</div></div>'
        f'<div class="pc-score"><span class="num">{score}</span><span class="den">/100</span>{delta}</div>'
        '<div class="pc-meter-wrap">'
        f'<div class="pc-meter">{meter}</div>'
        f'<div class="pc-meter-marker" style="left:{score}%"></div>'
        '<div class="pc-meter-scale">'
        f'<span style="left:0%;transform:none">0</span><span style="left:{p10}%">{p10}</span>'
        f'<span style="left:{med}%">{med}</span><span style="left:100%;transform:translateX(-100%)">100</span>'
        '</div></div></div>'
    )


def _jamo_chip(p) -> str:
    if p.op == "match":
        return f'<span class="pc-j">{escape(p.ref)}</span>'
    if p.op == "sub":
        return f'<span class="pc-j sub">{escape(p.hyp)}<small>{escape(p.ref)}</small></span>'
    if p.op == "del":
        return f'<span class="pc-j del">{escape(p.ref)}</span>'
    return f'<span class="pc-j ins">+{escape(p.hyp)}</span>'


def syllable_groups(pairs) -> list:
    """Split aligned pairs into target syllables (for display only).

    Onset ㅇ is absent from the jamo sequence, so on the target side a
    consonant followed by a vowel opens a syllable, and a vowel opens one
    when the current syllable already has a vowel. Insertions stay with
    the syllable they follow.
    """
    refs = [p.ref for p in pairs]
    groups, has_vowel = [], False
    for i, p in enumerate(pairs):
        opens = False
        if p.ref in _VOWEL_JAMO:
            opens = has_vowel or not groups
            has_vowel = True
        elif p.ref:
            nxt = next((r for r in refs[i + 1:] if r), "")
            if nxt in _VOWEL_JAMO:
                opens, has_vowel = True, False
        if opens or not groups:
            groups.append([])
        groups[-1].append(p)
    return groups


_VOWEL_JAMO = set("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")


def diff_html(pairs) -> str:
    chips = []
    for group in syllable_groups(pairs):
        bad = any(p.op != "match" for p in group)
        chips.append(f'<span class="pc-syl{" bad" if bad else ""}">'
                     + "".join(_jamo_chip(p) for p in group) + "</span>")
    legend = (
        '<div class="pc-legend">'
        f'<span><i style="background:#fff"></i>一致</span>'
        f'<span><i style="background:#fff0f0;border-color:#ffc9c9"></i>置き換え（下段 = 本来の音）</span>'
        f'<span><i style="background:#f8f9fa"></i>脱落</span>'
        f'<span><i style="background:#f3f0ff;border-color:#d0bfff"></i>挿入</span>'
        '</div>'
    )
    return f'<div class="pc-diff">{"".join(chips)}</div>{legend}'


def error_list_html(error_tags) -> str:
    if not error_tags:
        return '<div class="pc-empty">音素レベルの不一致は検出されませんでした。</div>'
    items = []
    for err in error_tags:
        label, _, evidence = describe_error(err).partition(" · ")
        when = f' · {err["timestamp"]:.2f}s' if "timestamp" in err else ""
        items.append(f'<li><span>{escape(label)}</span>'
                     f'<span class="ev">{escape(evidence)}{when}</span></li>')
    return f'<ul class="pc-errors">{"".join(items)}</ul>'


KANA_NOTE = ("カタカナは実際の音の結果を規則で日本語の音に置き換えた表記です。"
             "平音・激音・濃音や ㅓ/ㅗ などの区別は表せません。")


PHONE_NOTE = ("音素認識（IPA）は綴りを経由せずに目標の発音と比べるので、濃音化・鼻音化などの"
              "発音規則が起きたかどうかまで見えます（実験的なチャネルです）。")


def channel_rows_html(res: dict, words: list, phone_score: int = None) -> str:
    """The measurement channels; katakana is a notation of the acoustic one."""
    kana = " ".join(w["katakana"] for w in words if w["katakana"])
    rows = [
        ("お手本", "標準発音法の規則から導いた発音", res["target"],
         f'[{res["target_surface"]}]　/{res["target_ipa"]}/', ""),
        ("聞こえ方 · Whisper", "言語モデルが文脈で補正した認識 — 採点には使いません",
         res["whisper_text"], f'/{res["whisper_ipa"]}/', ""),
        ("実際の音 · Wav2Vec2", "補正なしの音響認識 — スコアはこの結果から算出",
         res["wav2vec_text"], f'/{res["actual_ipa"]}/',
         f'<div class="pc-kana"><span>カタカナ表記</span>{escape(kana or "—")}</div>'),
    ]
    if any(w.get("phones") for w in words):
        phones = " ".join(w["phones"] for w in words if w.get("phones"))
        score = f" — 一致率 {phone_score}" if phone_score is not None else ""
        rows.append(("音素 · IPA", f"綴りを経由しない比較（実験的）{score}",
                     f"/{phones}/", "", ""))
    html = []
    for title, note, main, sub, extra in rows:
        main_cls = "kr pc-ipa" if title.startswith("音素") else "kr"
        sub_html = f'<div class="note pc-ipa">{escape(sub)}</div>' if sub else ""
        html.append(
            f'<div class="pc-chan"><div class="pc-chan-head"><span class="pc-eyebrow">{escape(title)}</span>'
            f'<span class="note">{escape(note)}</span></div>'
            f'<div class="{main_cls}">{escape(main or "—")}</div>{sub_html}{extra}</div>')
    notes = KANA_NOTE + (PHONE_NOTE if len(rows) > 3 else "")
    return (f'<div class="pc-chans">{"".join(html)}</div>'
            f'<div class="pc-kana-note">{escape(notes)}</div>')


def _mark_diff(text: str, *targets) -> str:
    """Escape ``text``; underline it when it matches none of ``targets``.

    A word scored as part of a linked phrase is compared with its surface
    form too (밥 먹어 → [밤머거]): 밤 is the right reading there, not an error.
    """
    if not text:
        return '<span class="gap">—</span>'
    plain = text.replace(" ", "")
    same = any(plain == t.replace(" ", "") for t in targets if t)
    return escape(text) if same else f"<u>{escape(text)}</u>"


def ipa_diff_html(diff) -> str:
    """[ref, hyp, op] segments → IPA with substituted/inserted segments marked."""
    if not diff:
        return '<span class="gap">—</span>'
    out = []
    for ref, hyp, op in diff:
        if op == "match":
            out.append(escape(hyp))
        elif op == "del":
            out.append(f'<s>{escape(ref)}</s>')
        else:
            out.append(f"<u>{escape(hyp)}</u>")
    return "".join(out)


def _cell(kr: str, ipa: str) -> str:
    return f'<span class="two">{kr}<i class="pc-ipa">{ipa}</i></span>'


def word_grid_html(words: list) -> str:
    """One column per target word: every channel in Hangul + IPA, then katakana."""
    with_phones = any(w.get("phones") for w in words)
    labels = ['<span class="two">お手本</span>', '<span class="two">聞こえ方</span>',
              '<span class="two">実際の音</span>']
    if with_phones:
        labels.append('<span class="one">音素 IPA</span>')
    labels.append('<span class="one">カタカナ</span>')
    cols = [f'<div class="pc-wcol pc-wlabels">{"".join(labels)}</div>']
    for prev, w in zip([None] + words[:-1], words):
        if prev is not None and prev.get("linked_next"):
            cols.append(f'<span class="pc-wlink" title="{escape(LINK_TITLE)}'
                        f'（[{escape(prev["linked_surface"])}]）">‿</span>')
        bad = w["acoustic_errors"] or w.get("phone_errors")
        cls = " bad" if bad else " heard" if w["heard_errors"] else ""
        cells = [
            _cell(f'<b>{escape(w["target"])}</b>', f'/{escape(w["target_ipa"])}/'),
            _cell(_mark_diff(w["heard"], w["target"], _linked_surface(w)),
                  escape(w["heard_ipa"])),
            _cell(_mark_diff(w["acoustic"], w["target"], _linked_surface(w)),
                  ipa_diff_html(w["acoustic_ipa_diff"])),
        ]
        if with_phones:
            cells.append(f'<span class="one pc-ipa">{ipa_diff_html(w.get("phones_diff"))}</span>')
        cells.append(f'<span class="one k">{escape(w["katakana"] or "—")}</span>')
        cols.append(f'<div class="pc-wcol{cls}">{"".join(cells)}</div>')
    return f'<div class="pc-words">{"".join(cols)}</div>'


LINK_TITLE = "この境界は続けて読む発音で採点しました"


def _linked_surface(w: dict) -> str:
    """The word's surface form, when a linked boundary made it differ."""
    return w["surface"] if w.get("linked_next") or w.get("linked_prev") else ""


def _error_items(errors: list) -> str:
    return "".join(
        f'<li><b>{escape(tag_label(e["tag"]))}</b>'
        f'<span class="ev">{escape(describe_error(e).partition(" · ")[2])}</span>'
        f'<p>{escape(explain_error(e))}</p></li>' for e in errors)


def word_detail_html(w: dict) -> str:
    """One word: every reading side by side, then its tags explained."""
    lines = (
        f'<dt>お手本</dt><dd>{escape(w["target"])} <small>[{escape(w["surface"])}]</small>'
        f' <small class="pc-ipa">/{escape(w["target_ipa"])}/</small></dd>'
        f'<dt>聞こえ方</dt><dd>{escape(w["heard"] or "—")}'
        f' <small class="pc-ipa">/{escape(w["heard_ipa"])}/</small></dd>'
        f'<dt>実際の音</dt><dd>{escape(w["acoustic"] or "—")}'
        f' <small class="pc-ipa">/{ipa_diff_html(w["acoustic_ipa_diff"])}/</small>'
        f' <small class="pc-kana-inline">{escape(w["katakana"])}</small></dd>'
    )
    if w.get("phones") is not None:
        lines += (f'<dt>音素 IPA</dt><dd class="pc-ipa">/{ipa_diff_html(w["phones_diff"])}/</dd>')
    parts = [f'<dl class="pc-wdetail">{lines}</dl>']
    if w.get("linked_surface"):
        parts.append(f'<div class="pc-linknote">‿ {escape(LINK_TITLE)}'
                     f'（[{escape(w["linked_surface"])}]）。'
                     "区切って読む発音でも正しいので、境界ごとに近いほうで採点します。</div>")
    if w["acoustic_errors"]:
        parts.append('<div class="pc-eyebrow">採点の根拠（実際の音）</div>'
                     f'<ul class="pc-explain">{_error_items(w["acoustic_errors"])}</ul>')
    if w.get("phone_errors"):
        parts.append('<div class="pc-eyebrow">音素の比較（IPA・綴りを経由しない）</div>'
                     f'<ul class="pc-explain phone">{_error_items(w["phone_errors"])}</ul>')
    if w["heard_errors"]:
        parts.append('<div class="pc-eyebrow">聞こえ方の差（参考・採点外）</div>'
                     f'<ul class="pc-explain heard">{_error_items(w["heard_errors"])}</ul>')
    parts.append('<div class="pc-kana-note">説明は検出された誤りの種類から定型文で作成しています'
                 '（LLM は使っていません）。</div>')
    return f'<div class="pc-card">{"".join(parts)}</div>'


def weak_points_html(weak_points, drill_by_tag, limit: int = 6) -> str:
    if not weak_points:
        return '<div class="pc-empty">まだデータがありません。発音を分析すると、よく出る誤りがここに集計されます。</div>'
    top = weak_points[:limit]
    peak = max(n for _, n in top)
    rows = []
    for tag, n in top:
        drill = "<small>ドリルあり</small>" if tag in drill_by_tag else ""
        rows.append(
            f'<div><div class="pc-bar-head"><span>{escape(tag_label(tag))}{drill}</span>'
            f'<span class="n">{n}</span></div>'
            f'<div class="pc-bar"><span style="width:{100 * n / peak:.0f}%"></span></div></div>')
    return f'<div class="pc-bars">{"".join(rows)}</div>'


# --- mouth shapes: what the model heard vs how the target is made -------------

ARTIC_INTRO = (
    "<b>左</b>は、音響認識モデルがあなたの発音を聞き取った音を出すときの典型的な口の形です。"
    "あなたの実際の舌や唇の動きを測ったものではないので、一致しないこともあります。"
    "<b>右</b>が、目標の音の作り方です。"
)
ARTIC_CREDIT = (
    "断面図は CHIMERA（MIT License）の調音モデルで作った模式図です。"
    "緑 = 舌、ピンク = 唇、赤 = あご、白 = 軟口蓋（下がると息が鼻へ抜けます）。"
)


def _sound(jamo: str, ipa: str) -> str:
    return escape(jamo) + (f' <span class="pc-ipa">[{escape(ipa)}]</span>' if ipa else "")


def _figure(cls: str, caption: str, pose: str, empty: str) -> str:
    img = (f'<img src="{pose_data_uri(pose)}" alt="">' if pose
           else f'<div class="pc-artic-none">{escape(empty)}</div>')
    return f'<figure class="{cls}"><figcaption>{caption}</figcaption>{img}</figure>'


def articulation_html(contrasts: list) -> str:
    """Side-by-side mouth shapes per detected error (src/articulation.py)."""
    if not contrasts:
        return ('<div class="pc-empty">断面図で比べられる誤り（母音・パッチム・平音/激音/濃音）は'
                '検出されませんでした。</div>')
    cards = []
    for c in contrasts:
        syl = f'「<span class="kr">{escape(c["syllable"])}</span>」' if c.get("syllable") else ""
        head = f'<div class="pc-artic-head">{syl}{escape(tag_label(c["tag"]))}</div>'
        figs = ""
        if c.get("target_pose") or c.get("heard_pose"):
            heard = (_sound(c["hyp"], c.get("hyp_ipa", "")) if c.get("hyp")
                     else "（聞き取れず）")
            figs = (
                '<div class="pc-artic-figs">'
                + _figure("heard", f"モデルにはこう聞こえました<br><b>{heard}</b>",
                          c.get("heard_pose"),
                          "音が聞き取れませんでした" if not c.get("hyp") else "図なし")
                + '<span class="pc-artic-arrow">→</span>'
                + _figure("target", f"目標の発音<br><b>{_sound(c['ref'], c.get('ref_ipa', ''))}</b>",
                          c.get("target_pose"), "図なし")
                + "</div>"
            )
        else:
            heard = (f'モデルには <b class="kr">{escape(c["hyp"])}</b> に聞こえました' if c.get("hyp")
                     else "モデルには聞き取れませんでした")
            figs = f'<p class="note">{heard}（目標は <b class="kr">{escape(c["ref"])}</b>）。</p>'
        how = f'<p class="how">{escape(c["how"])}</p>' if c.get("how") else ""
        note = f'<p class="note">{escape(c["note"])}</p>' if c.get("note") else ""
        cards.append(f'<div class="pc-artic">{head}{figs}{how}{note}</div>')
    return (f'<p class="pc-artic-intro">{ARTIC_INTRO}</p>{"".join(cards)}'
            f'<div class="pc-artic-credit">{ARTIC_CREDIT}</div>')


def _ticks(lo: float, hi: float, candidates) -> list:
    return [v for v in candidates if lo <= v <= hi]


def vowel_chart_html(chart: dict) -> str:
    """F2 × F1 chart of the learner's vowels against the reference voice's
    (src/formants.py). A research view: positions only, no advice — two
    native voices already differ this much (Experiment 8)."""
    import math

    tokens = (chart or {}).get("tokens") or []
    if not tokens:
        return ('<div class="pc-empty">母音の位置を測定できませんでした'
                '（録音が短い・お手本の声が生成できなかった、などの場合に表示されません）。</div>')
    W, H, L, R, T, B = 560, 360, 52, 18, 18, 46
    f1s = [v for t in tokens for v in (t["f1"], t["ref_f1"])]
    f2s = [v for t in tokens for v in (t["f2"], t["ref_f2"])]
    f1_lo, f1_hi = min(f1s) / 1.15, max(f1s) * 1.15
    f2_lo, f2_hi = min(f2s) / 1.12, max(f2s) * 1.12

    def x(f2):   # high F2 (front) on the left
        return L + (math.log(f2_hi) - math.log(f2)) / (math.log(f2_hi) - math.log(f2_lo)) * (W - L - R)

    def y(f1):   # low F1 (close) at the top
        return T + (math.log(f1) - math.log(f1_lo)) / (math.log(f1_hi) - math.log(f1_lo)) * (H - T - B)

    parts = [f'<rect x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="#fafbfd" stroke="{LINE}"/>']
    for v in _ticks(f2_lo, f2_hi, range(600, 3400, 400)):
        parts.append(f'<line x1="{x(v):.1f}" y1="{T}" x2="{x(v):.1f}" y2="{H - B}" stroke="{LINE}"/>'
                     f'<text x="{x(v):.1f}" y="{H - B + 14}" font-size="10" fill="{MUTED}" '
                     f'text-anchor="middle">{v}</text>')
    for v in _ticks(f1_lo, f1_hi, (200, 300, 400, 500, 600, 800, 1000, 1200)):
        parts.append(f'<line x1="{L}" y1="{y(v):.1f}" x2="{W - R}" y2="{y(v):.1f}" stroke="{LINE}"/>'
                     f'<text x="{L - 6}" y="{y(v) + 3:.1f}" font-size="10" fill="{MUTED}" '
                     f'text-anchor="end">{v}</text>')
    parts.append(f'<text x="{(L + W - R) / 2}" y="{H - 8}" font-size="11" fill="{MUTED}" '
                 'text-anchor="middle">← 舌が前　　F2 (Hz)　　舌が奥・唇が丸い →</text>')
    parts.append(f'<text transform="translate(13 {(T + H - B) / 2}) rotate(-90)" font-size="11" '
                 f'fill="{MUTED}" text-anchor="middle">↑ 口が狭い　F1 (Hz)　口が広い ↓</text>')
    for t in tokens:
        color = "#e03131" if t["ref"] != t["hyp"] else ACCENT
        lx, ly, rx, ry = x(t["f2"]), y(t["f1"]), x(t["ref_f2"]), y(t["ref_f1"])
        label = escape(f'{t["syllable"]} {t["ref"]}' if t.get("syllable") else t["ref"])
        parts.append(
            f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{color}" '
            'stroke-width="1" stroke-dasharray="2 3" opacity="0.5"/>'
            f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="5" fill="#fff" stroke="#868e96" stroke-width="1.5"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="{color}"/>'
            f'<text x="{lx + 7:.1f}" y="{ly - 6:.1f}" font-size="12" fill="{color}" '
            f'font-family=\'{FONT_KR}\'>{label}</text>')
    legend = (f'<circle cx="{L + 8}" cy="{T + 12}" r="5" fill="{ACCENT}"/>'
              f'<text x="{L + 18}" y="{T + 16}" font-size="11" fill="{INK}">あなた</text>'
              f'<circle cx="{L + 76}" cy="{T + 12}" r="5" fill="#fff" stroke="#868e96" stroke-width="1.5"/>'
              f'<text x="{L + 86}" y="{T + 16}" font-size="11" fill="{INK}">'
              f'お手本（{escape(chart.get("voice") or "TTS")}）</text>')
    svg = (f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" '
           f'aria-label="母音の位置">{"".join(parts)}{legend}</svg>')

    return f'<div class="pc-vchart">{svg}</div>'


def vowel_chart_note(chart: dict) -> str:
    """What the chart's positions mean and why it gives no advice."""
    scaled = ("声道の長さの違いは、両方に共通する母音から補正しています。" if (chart or {}).get("scaled")
              else "共通する母音が少ないため、声道の長さは補正していません。")
    return ("研究用の表示です（管理者のみ）。● が録音から測った母音の位置、○ がお手本の声の同じ語の母音で、"
            "赤はモデルの聞き取りが目標と違った母音です。" + scaled
            + "ネイティブの声どうしでも母音1つあたり中央値で約16%ずれ、文全体で集計しても"
            "日本語の読み方の影響と同じくらいの差が残るため（実験8）、ここからは発音の指示を出しません。")


# --- waveform player (runs in a components iframe, so it carries its own CSS) --

def envelope(waveform, bins: int = 280) -> list:
    """Peak-amplitude envelope in [0, 1], one value per display bar."""
    import numpy as np  # app-only dependency; keeps the rest importable in CI

    wave = np.abs(np.asarray(waveform, dtype=float))
    if wave.size == 0:
        return []
    chunks = np.array_split(wave, min(bins, wave.size))
    peaks = np.array([c.max() for c in chunks])
    top = peaks.max() or 1.0
    return [round(float(v), 3) for v in peaks / top]


def audio_mime(audio_bytes: bytes) -> str:
    head = audio_bytes[:12]
    if head[:4] == b"RIFF":
        return "audio/wav"
    if head[:4] == b"fLaC":
        return "audio/flac"
    if head[:4] == b"OggS":
        return "audio/ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "audio/webm"
    if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    return "audio/wav"


AUDIO_SUFFIXES = {"audio/wav": ".wav", "audio/mpeg": ".mp3", "audio/flac": ".flac",
                  "audio/ogg": ".ogg", "audio/webm": ".webm"}


def audio_suffix(audio_bytes: bytes) -> str:
    """File extension matching the sniffed container, for stored clips."""
    return AUDIO_SUFFIXES.get(audio_mime(audio_bytes), ".wav")


def player_height(n_markers: int) -> int:
    return 150 + (46 if n_markers else 0)


def waveform_player_html(audio_bytes: bytes, peaks: list, duration: float,
                         error_tags) -> str:
    markers = [
        {"t": float(e["timestamp"]), "label": describe_error(e)}
        for e in error_tags if "timestamp" in e
    ]
    src = f"data:{audio_mime(audio_bytes)};base64,{base64.b64encode(audio_bytes).decode()}"
    data = json.dumps({"peaks": peaks, "duration": duration, "markers": markers},
                      ensure_ascii=False).replace("</", "<\\/")
    return f"""
<style>
  body {{ margin:0; font-family:{FONT}; color:{INK}; }}
  .wrap {{ border:1px solid {LINE}; border-radius:12px; padding:12px 14px; background:#fff; }}
  .row {{ display:flex; align-items:center; gap:12px; }}
  button.play {{ width:40px; height:40px; border-radius:50%; border:0; background:{ACCENT};
    color:#fff; font-size:15px; cursor:pointer; flex:none; }}
  canvas {{ flex:1; min-width:0; height:72px; cursor:pointer; display:block; }}
  .time {{ font-size:12px; color:{MUTED}; font-variant-numeric:tabular-nums; flex:none; width:78px; text-align:right; }}
  .marks {{ display:flex; gap:6px; flex-wrap:nowrap; overflow-x:auto; margin-top:10px; padding-bottom:4px; }}
  .mk {{ border:1px solid #ffc9c9; background:#fff5f5; color:#c92a2a; border-radius:999px;
    padding:4px 10px; font-size:12px; cursor:pointer; white-space:nowrap; font-family:inherit; }}
  .mk:hover {{ background:#ffe3e3; }}
  .hint {{ font-size:11px; color:{MUTED}; margin-top:6px; }}
</style>
<div class="wrap">
  <div class="row">
    <button class="play" id="play" aria-label="再生">▶</button>
    <canvas id="wave"></canvas>
    <span class="time" id="time">0.00 / 0.00s</span>
  </div>
  <div class="marks" id="marks"></div>
  <div class="hint" id="hint"></div>
</div>
<audio id="audio" src="{src}" preload="auto"></audio>
<script>
const D = {data};
const audio = document.getElementById('audio');
const canvas = document.getElementById('wave');
const ctx = canvas.getContext('2d');
const playBtn = document.getElementById('play');
const timeEl = document.getElementById('time');
let dur = D.duration || 0;
audio.addEventListener('loadedmetadata', () => {{ if (isFinite(audio.duration)) dur = audio.duration; draw(); }});

function draw() {{
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = w * dpr; canvas.height = h * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const n = D.peaks.length, gap = 1, bw = Math.max(1, w / n - gap);
  const played = dur ? audio.currentTime / dur : 0;
  D.peaks.forEach((p, i) => {{
    const x = i * (w / n), bh = Math.max(2, p * (h - 8));
    ctx.fillStyle = (i / n) < played ? '{ACCENT}' : '#c5cbe0';
    ctx.fillRect(x, (h - bh) / 2, bw, bh);
  }});
  D.markers.forEach(m => {{
    if (!dur) return;
    const x = (m.t / dur) * w;
    ctx.fillStyle = '#e03131'; ctx.fillRect(x - 1, 0, 2, h);
    ctx.beginPath(); ctx.arc(x, 4, 4, 0, 2 * Math.PI); ctx.fill();
  }});
  timeEl.textContent = audio.currentTime.toFixed(2) + ' / ' + (dur || 0).toFixed(2) + 's';
}}
function seek(t) {{ audio.currentTime = Math.max(0, t); audio.play(); }}
playBtn.onclick = () => audio.paused ? audio.play() : audio.pause();
audio.onplay = () => {{ playBtn.textContent = '❚❚'; tick(); }};
audio.onpause = audio.onended = () => {{ playBtn.textContent = '▶'; draw(); }};
function tick() {{ draw(); if (!audio.paused) requestAnimationFrame(tick); }}
canvas.onclick = e => {{ if (dur) seek((e.offsetX / canvas.clientWidth) * dur); }};
const marks = document.getElementById('marks');
D.markers.forEach(m => {{
  const b = document.createElement('button');
  b.className = 'mk'; b.textContent = m.t.toFixed(2) + 's  ' + m.label;
  b.onclick = () => seek(m.t - 0.1);
  marks.appendChild(b);
}});
document.getElementById('hint').textContent = D.markers.length
  ? '赤い線 = 誤りが検出された位置。ボタンでその直前から再生します。'
  : '波形をクリックすると、その位置から再生します。';
window.addEventListener('resize', draw);
draw();
</script>
"""
