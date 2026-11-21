"""Deterministic Korean grapheme-to-phoneme (G2P) conversion.

Implements the major phonological rules of Standard Korean (표준발음법)
as a pure-Python rule pipeline, then maps the resulting surface form to
IPA with basic allophony. Being rule-based, the output is fully
deterministic and reproducible — unlike LLM-generated transcriptions.

Pipeline order:
    0. Morphology-conditioned rewrite (src/morphology.py, optional)
       ㄴ-insertion §29, stem tensification §24-25, coda overrides
       §10-11 단서, liaison blocking §15, ㄴ+ㄹ→[ㄴㄴ] §20 다만
    1. ㅎ-cluster rules      (aspiration, ㅎ-deletion)        표준발음법 12항
       incl. ㄷ + 히 → [치]  (닫히다 → 다치다)                  표준발음법 17항 붙임
    2. Palatalization        (굳이 → 구지, 같이 → 가치)        표준발음법 17항
    3. Liaison               (한국어 → 한구거)                 표준발음법 13-14항
    4. Coda neutralization   (7종성: 꽃 → 꼳)                  표준발음법 8-11항
    5. Post-obstruent tensification (학교 → 학꾜)              표준발음법 23항
    6. Nasal/liquid assimilation (합니다 → 함니다, 신라 → 실라) 표준발음법 18-20항
    7. Vowel realization     (희망 → 히망, 가져 → 가저, 회의 → 회이) 표준발음법 5항

Steps 1-7 are pure, dependency-free, context-free rules. Step 0 needs
the Kiwipiepy POS tagger; without it the engine degrades gracefully to
the context-free pipeline (see src/morphology.py for the rule split).

Remaining known limitations (need semantics, not just morphology):
    - 사잇소리 tensification in native compounds (강가 → [강까])
"""

CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNGSEONG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONGSEONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ",
             "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ",
             "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]

HANGUL_BASE = 0xAC00

# --- rule tables -----------------------------------------------------------

ASPIRATE = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}
TENSE = {"ㄱ": "ㄲ", "ㄷ": "ㄸ", "ㅂ": "ㅃ", "ㅅ": "ㅆ", "ㅈ": "ㅉ"}

# coda → (remaining coda, onset released on liaison)
CODA_SPLIT = {
    "ㄳ": ("ㄱ", "ㅆ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("ㄴ", ""),
    "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"), "ㄼ": ("ㄹ", "ㅂ"),
    "ㄽ": ("ㄹ", "ㅆ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"),
    "ㅀ": ("ㄹ", ""), "ㅄ": ("ㅂ", "ㅆ"),
}

# 7-coda neutralization (평파열음화 + 자음군 단순화)
CODA_NEUTRAL = {
    "ㄱ": "ㄱ", "ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ",
    "ㄴ": "ㄴ", "ㄵ": "ㄴ", "ㄶ": "ㄴ",
    "ㄷ": "ㄷ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ",
    "ㄹ": "ㄹ", "ㄼ": "ㄹ", "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ",
    "ㅁ": "ㅁ", "ㄻ": "ㅁ",
    "ㅂ": "ㅂ", "ㅍ": "ㅂ", "ㄿ": "ㅂ", "ㅄ": "ㅂ",
    "ㅇ": "ㅇ", "": "",
}

# codas whose obstruent element aspirates a following ㅎ (입학 → 이팍)
CODA_H_FUSION = {
    "ㄱ": ("", "ㅋ"), "ㄺ": ("ㄹ", "ㅋ"),
    "ㄷ": ("", "ㅌ"), "ㅅ": ("", "ㅌ"), "ㅆ": ("", "ㅌ"), "ㅊ": ("", "ㅌ"), "ㅌ": ("", "ㅌ"),
    "ㅈ": ("", "ㅊ"), "ㄵ": ("ㄴ", "ㅊ"),
    "ㅂ": ("", "ㅍ"), "ㄼ": ("ㄹ", "ㅍ"),
}

_IPA_ONSET = {
    "ㄱ": "k", "ㄲ": "k͈", "ㄴ": "n", "ㄷ": "t", "ㄸ": "t͈", "ㄹ": "ɾ",
    "ㅁ": "m", "ㅂ": "p", "ㅃ": "p͈", "ㅅ": "s", "ㅆ": "s͈", "ㅇ": "",
    "ㅈ": "tɕ", "ㅉ": "tɕ͈", "ㅊ": "tɕʰ", "ㅋ": "kʰ", "ㅌ": "tʰ",
    "ㅍ": "pʰ", "ㅎ": "h",
}
_IPA_VOICED = {"ㄱ": "ɡ", "ㄷ": "d", "ㅂ": "b", "ㅈ": "dʑ"}
_IPA_VOWEL = {
    "ㅏ": "a", "ㅐ": "ɛ", "ㅑ": "ja", "ㅒ": "jɛ", "ㅓ": "ʌ", "ㅔ": "e",
    "ㅕ": "jʌ", "ㅖ": "je", "ㅗ": "o", "ㅘ": "wa", "ㅙ": "wɛ", "ㅚ": "we",
    "ㅛ": "jo", "ㅜ": "u", "ㅝ": "wʌ", "ㅞ": "we", "ㅟ": "wi", "ㅠ": "ju",
    "ㅡ": "ɯ", "ㅢ": "ɰi", "ㅣ": "i",
}
_IPA_CODA = {"ㄱ": "k̚", "ㄴ": "n", "ㄷ": "t̚", "ㄹ": "ɭ", "ㅁ": "m",
             "ㅂ": "p̚", "ㅇ": "ŋ", "": ""}
_FRONT_GLIDE_VOWELS = {"ㅣ", "ㅑ", "ㅕ", "ㅛ", "ㅠ", "ㅖ", "ㅒ", "ㅟ"}
_SONORANT_CODAS = {"ㄴ", "ㄹ", "ㅁ", "ㅇ", ""}


def is_hangul_syllable(ch: str) -> bool:
    return 0xAC00 <= ord(ch) <= 0xD7A3


def decompose(ch: str):
    """Hangul syllable → [choseong, jungseong, jongseong] (jongseong may be '')."""
    code = ord(ch) - HANGUL_BASE
    cho, rem = divmod(code, 21 * 28)
    jung, jong = divmod(rem, 28)
    return [CHOSEONG[cho], JUNGSEONG[jung], JONGSEONG[jong]]


def compose(cho: str, jung: str, jong: str = "") -> str:
    code = (HANGUL_BASE
            + CHOSEONG.index(cho) * 21 * 28
            + JUNGSEONG.index(jung) * 28
            + JONGSEONG.index(jong))
    return chr(code)


def word_gaps(text: str) -> dict:
    """{index of a space between two Hangul words: boundary number}.

    Boundary 0 is between the first and the second word; only a single
    space counts, so punctuation always separates.
    """
    gaps, prev_end, n = {}, None, 0
    for i, ch in enumerate(text):
        if not is_hangul_syllable(ch):
            continue
        if prev_end is not None and i > prev_end + 1:
            if i == prev_end + 2 and text[i - 1] == " ":
                gaps[i - 1] = n
            n += 1
        prev_end = i
    return gaps


def _tokenize(text: str, linked=()):
    """Split text into word-chunks of decomposed syllables; drop punctuation.

    A chunk is the domain of the phonological rules. Words are separate
    chunks by default — a reader who pauses between them applies no rule
    across the gap — while a boundary listed in ``linked`` joins the two
    words into one chunk, which is how the standard describes two words
    read as one phrase (표준발음법 §15, §18 붙임, §29 붙임2). See
    src/scoring.py for how the two readings are chosen between.
    """
    gap_at = {i: b for i, b in word_gaps(text).items() if b in linked}
    words, current = [], []
    for i, ch in enumerate(text):
        if is_hangul_syllable(ch):
            current.append(decompose(ch))
        elif current and i not in gap_at:
            words.append(current)
            current = []
    if current:
        words.append(current)
    return words


# --- rule steps (each operates on one word: list of [cho, jung, jong]) -----

def _apply_h_rules(syls):
    for i in range(len(syls) - 1):
        cur, nxt = syls[i], syls[i + 1]
        coda, onset = cur[2], nxt[0]
        # coda ㅎ (incl. ㄶ, ㅀ) + lenis onset → aspirated onset (좋다 → 조타)
        if coda in ("ㅎ", "ㄶ", "ㅀ"):
            base = {"ㅎ": "", "ㄶ": "ㄴ", "ㅀ": "ㄹ"}[coda]
            if onset in ASPIRATE:
                cur[2], nxt[0] = base, ASPIRATE[onset]
            elif onset == "ㅅ":
                cur[2], nxt[0] = base, "ㅆ"
            elif onset == "ㅇ":  # ㅎ-deletion before vowel (좋아 → 조아)
                cur[2] = base
            elif onset == "ㄴ" and coda == "ㅎ":  # 놓는 → 논는 (via ㄷ)
                cur[2] = "ㄷ"
        # obstruent coda + ㅎ onset → fused aspirate (입학 → 이팍)
        elif onset == "ㅎ" and coda in CODA_H_FUSION:
            cur[2], nxt[0] = CODA_H_FUSION[coda]
            # §17 붙임: ㄷ + suffix 히 → [치], not [티] (닫히다 → 다치다).
            # Only before ㅣ, as the standard says: 맏형 stays [마텽].
            if coda == "ㄷ" and nxt[1] == "ㅣ":
                nxt[0] = "ㅊ"
    return syls


def _apply_palatalization(syls):
    for i in range(len(syls) - 1):
        cur, nxt = syls[i], syls[i + 1]
        if nxt[0] == "ㅇ" and nxt[1] == "ㅣ":
            if cur[2] == "ㄷ":
                cur[2], nxt[0] = "", "ㅈ"
            elif cur[2] == "ㅌ":
                cur[2], nxt[0] = "", "ㅊ"
            elif cur[2] == "ㄾ":
                cur[2], nxt[0] = "ㄹ", "ㅊ"
    return syls


def _apply_liaison(syls):
    for i in range(len(syls) - 1):
        cur, nxt = syls[i], syls[i + 1]
        coda = cur[2]
        if nxt[0] != "ㅇ" or coda in ("", "ㅇ"):
            continue
        if coda in CODA_SPLIT:
            remain, released = CODA_SPLIT[coda]
            cur[2] = remain
            if released:
                nxt[0] = released
        else:
            cur[2] = ""
            nxt[0] = coda
    return syls


def _neutralize_codas(syls):
    for syl in syls:
        syl[2] = CODA_NEUTRAL.get(syl[2], syl[2])
    return syls


def _apply_tensification(syls):
    for i in range(len(syls) - 1):
        cur, nxt = syls[i], syls[i + 1]
        if cur[2] in ("ㄱ", "ㄷ", "ㅂ") and nxt[0] in TENSE:
            nxt[0] = TENSE[nxt[0]]
    return syls


def _apply_assimilation(syls):
    """Nasalization and lateralization, iterated to a fixpoint."""
    changed = True
    while changed:
        changed = False
        for i in range(len(syls) - 1):
            cur, nxt = syls[i], syls[i + 1]
            coda, onset = cur[2], nxt[0]
            # lateralization: ㄴㄹ / ㄹㄴ → ㄹㄹ (신라 → 실라)
            if (coda, onset) in (("ㄴ", "ㄹ"), ("ㄹ", "ㄴ")):
                cur[2], nxt[0] = "ㄹ", "ㄹ"
                changed = True
            # onset ㄹ after non-ㄹ consonant → ㄴ (심리 → 심니, 독립 →…)
            elif onset == "ㄹ" and coda in ("ㅁ", "ㅇ", "ㄱ", "ㄷ", "ㅂ"):
                nxt[0] = "ㄴ"
                changed = True
            # obstruent coda + nasal onset → nasal coda (합니다 → 함니다)
            elif onset in ("ㄴ", "ㅁ") and coda in ("ㄱ", "ㄷ", "ㅂ"):
                cur[2] = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}[coda]
                changed = True
    return syls


def _apply_vowel_rules(syls):
    """표준발음법 제5항 다만 1·3·4. Runs last: liaison and palatalization
    can hand ㅢ/ㅕ a new onset (협의 → 혀븨 → 혀비, 붙여 → 부쳐 → 부처).

    Required: ㅈ/ㅉ/ㅊ + ㅕ → ㅓ; consonant onset + ㅢ → ㅣ.
    Permitted: non-initial 의 → [이]. Canonicalizing the permitted variant
    is safe because target and ASR hypothesis pass the same G2P, so a
    learner saying either [회의] or [회이] matches — only word-initial
    의 (의사), whose monophthongization is a real error, stays ㅢ.
    (조사 의 → [에], also permitted, is not modelled.)
    """
    for i, syl in enumerate(syls):
        if syl[1] == "ㅕ" and syl[0] in ("ㅈ", "ㅉ", "ㅊ"):
            syl[1] = "ㅓ"
        elif syl[1] == "ㅢ" and (syl[0] != "ㅇ" or i > 0):
            syl[1] = "ㅣ"
    return syls


def _word_to_surface(syls):
    syls = _apply_h_rules(syls)
    syls = _apply_palatalization(syls)
    syls = _apply_liaison(syls)
    syls = _neutralize_codas(syls)
    syls = _apply_tensification(syls)
    syls = _apply_assimilation(syls)
    syls = _apply_vowel_rules(syls)
    return syls


# --- morphology hook ---------------------------------------------------------

_morphology = None  # resolved lazily: module | False (unavailable)


def _pronunciation_spelling(text: str, linked=()) -> str:
    """Morphology-conditioned rewrite (see src/morphology.py); identity
    when kiwipiepy is not installed."""
    global _morphology
    if _morphology is None:
        try:
            from . import morphology
            _morphology = morphology
        except ImportError:
            _morphology = False
    return _morphology.apply(text, linked) if _morphology else text


# --- public API -------------------------------------------------------------

def to_surface(text: str, linked=()) -> str:
    """Orthographic text → surface pronunciation in Hangul (감사합니다 → 감사함니다).

    ``linked`` lists word boundaries read as one phrase (밥 먹어 → 밤머거).
    """
    text = _pronunciation_spelling(text, linked)
    words = [_word_to_surface(w) for w in _tokenize(text, linked)]
    return " ".join("".join(compose(*s) for s in w) for w in words)


def jamo_positions(text: str, linked=()):
    """Orthographic text → [(surface jamo, index of its source character)].

    The index points into ``text`` itself (the pronunciation-spelling
    rewrite preserves length), so a jamo can be traced back to the
    character — and hence the word — it came from. This is what lets the
    unspaced Wav2Vec2 output be cut into words after alignment.
    """
    gap_at = set(i for i, b in word_gaps(text).items() if b in linked)
    text = _pronunciation_spelling(text, linked)
    seq, word, indices = [], [], []

    def flush():
        for (cho, jung, jong), i in zip(_word_to_surface(word), indices):
            # onset ㅇ is silent and left out of the scoring unit
            seq.extend((j, i) for j in ([cho] if cho != "ㅇ" else []) + [jung] + ([jong] if jong else []))
        word.clear()
        indices.clear()

    for i, ch in enumerate(text):
        if is_hangul_syllable(ch):
            word.append(decompose(ch))
            indices.append(i)
        elif word and i not in gap_at:
            flush()
    if word:
        flush()
    return seq


def char_times(text: str, char_timestamps) -> dict:
    """Map each non-space character index of ``text`` to its (start, end).

    ``char_timestamps`` is the CTC output [(char, start, end), ...], which
    skips spaces; characters are matched in order.
    """
    times, t = {}, 0
    for i, ch in enumerate(text):
        if not ch.strip():
            continue
        while t < len(char_timestamps) and char_timestamps[t][0] != ch:
            t += 1
        if t < len(char_timestamps):
            times[i] = (char_timestamps[t][1], char_timestamps[t][2])
            t += 1
    return times


def to_jamo_sequence(text: str, char_timestamps=None):
    """Orthographic text → flat list of surface-form jamo (scoring unit).

    If char_timestamps (list of (char, start_time, end_time)) is provided,
    returns a list of (jamo, start_time, end_time); every jamo of a
    syllable inherits that syllable's time span.
    Spaces and punctuation are excluded so the score is insensitive to
    tokenization differences between ASR outputs.
    """
    seq = jamo_positions(text)
    if char_timestamps is None:
        return [j for j, _ in seq]
    times = char_times(text, char_timestamps)
    return [(j, *times.get(i, (None, None))) for j, i in seq]


def group_syllables(jamo_pos) -> list:
    """[(jamo, source index)] → [(source index, onset, vowel, coda)].

    Jamo from one source character form one syllable; onset ㅇ is absent
    from the scoring unit, so a syllable whose first jamo is a vowel has
    an empty onset.
    """
    out = []
    for jamo, pos in jamo_pos:
        if not out or out[-1][0] != pos:
            out.append([pos, "", "", ""])
        syl = out[-1]
        if jamo in JUNGSEONG:
            syl[2] = jamo
        elif syl[2]:
            syl[3] = jamo
        else:
            syl[1] = jamo
    return [tuple(s) for s in out]


def ipa_segments(jamo_pos) -> list:
    """IPA of every jamo in a jamo_positions() sequence, in context.

    Same allophony as to_ipa (lenis voicing after a vowel or sonorant
    coda, ㅅ/ㅆ → ɕ before front glides); context resets where source
    characters are not adjacent, as at a space. Returns one string per
    input jamo, so an alignment pair can show [ʌ]→[o] next to ㅓ→ㅗ.
    """
    out, prev_voiced, prev = [], False, None
    for pos, cho, jung, jong in group_syllables(jamo_pos):
        if prev is not None and pos != prev + 1:
            prev_voiced = False
        onset = _IPA_ONSET.get(cho, "") if cho else ""
        if cho and prev_voiced and cho in _IPA_VOICED:
            onset = _IPA_VOICED[cho]
        if cho in ("ㅅ", "ㅆ") and jung in _FRONT_GLIDE_VOWELS:
            onset = "ɕ" if cho == "ㅅ" else "ɕ͈"
        if cho:
            out.append(onset)
        if jung:
            out.append(_IPA_VOWEL[jung])
        if jong:
            out.append(_IPA_CODA.get(jong, ""))
        prev_voiced, prev = jong in _SONORANT_CODAS, pos
    return out


def to_ipa(text: str, linked=()) -> str:
    """Orthographic text → broad IPA with basic allophony.

    Allophony implemented: intervocalic lenis voicing (k→ɡ etc.) and
    ㅅ/ㅆ palatalization before front-glide vowels (s→ɕ).
    """
    text = _pronunciation_spelling(text, linked)
    words = [_word_to_surface(w) for w in _tokenize(text, linked)]
    out_words = []
    for word in words:
        parts = []
        prev_voiced = False  # previous phone is a vowel or sonorant coda
        for cho, jung, jong in word:
            onset = _IPA_ONSET[cho]
            if prev_voiced and cho in _IPA_VOICED:
                onset = _IPA_VOICED[cho]
            if cho in ("ㅅ", "ㅆ") and jung in _FRONT_GLIDE_VOWELS:
                onset = "ɕ" if cho == "ㅅ" else "ɕ͈"
            parts.append(onset + _IPA_VOWEL[jung] + _IPA_CODA[jong])
            prev_voiced = jong in _SONORANT_CODAS
        out_words.append("".join(parts))
    return " ".join(out_words)


def linkable_boundaries(text: str) -> list:
    """Word boundaries whose pronunciation changes when the two words are
    read as one phrase (밥 먹어: [밥 머거] vs [밤머거])."""
    split = to_surface(text).replace(" ", "")
    return [b for b in sorted(set(word_gaps(text).values()))
            if to_surface(text, (b,)).replace(" ", "") != split]

