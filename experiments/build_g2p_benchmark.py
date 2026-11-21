"""Build the Exp 3b G2P benchmark: draw items and look up their gold.

Implements experiments/data/g2p_bench_protocol.md. It reads the sampling
frame (국립국어원 한국어 학습용 어휘 목록), tags each spelling with the
phonological-rule environments it contains (from spelling and POS only),
walks one seeded permutation to fill the strata, and reads each drawn
spelling's pronunciation from 표준국어대사전 (kdict.korean.go.kr/standard).

It never imports the G2P engine: which items are in the set cannot depend
on what the engine does with them. The scorer is exp3b_g2p_benchmark.py.

Usage:  python experiments/build_g2p_benchmark.py [--cache DIR] [--delay S]
        Network access to kdict.korean.go.kr is needed on the first run;
        responses are cached in DIR (default experiments/data/.stdict_cache,
        git-ignored), so a re-run is offline and reproduces the same files.
Output: experiments/data/g2p_benchmark.tsv (items + gold + entry numbers)
        experiments/data/g2p_benchmark_skipped.tsv (drawn, no gold, why)
"""

import argparse
import hashlib
import html
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FRAME = os.path.join(HERE, "data", "nikl_learner_vocab.tsv")
OUT_ITEMS = os.path.join(HERE, "data", "g2p_benchmark.tsv")
OUT_SKIPPED = os.path.join(HERE, "data", "g2p_benchmark_skipped.tsv")
DEFAULT_CACHE = os.path.join(HERE, "data", ".stdict_cache")

SEED = 20261121
N_RANDOM = 150
K_PER_TAG = 40
TAGS = (
    "liaison",
    "nasalisation",
    "tensification",
    "lateralisation",
    "aspiration",
    "palatalisation",
    "n_insertion",
    "cluster",
)

BASE = "https://kdict.korean.go.kr/standard"
SEARCH_URL = BASE + "/search/searchResult.do?pageSize=100&searchKeyword={q}"
CONTENT_URL = BASE + "/search/contentViewOne.do"
ENTRY_URL = BASE + "/search/searchView.do?wordNo={n}"
USER_AGENT = "Mozilla/5.0 (compatible; PhonemeJP2KR-benchmark-builder)"

# --- Hangul decomposition (plain Unicode arithmetic; no engine code) -------

_ONSETS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_VOWELS = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_CODAS = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]


def syllables(word):
    out = []
    for ch in word:
        i = ord(ch) - 0xAC00
        out.append((_ONSETS[i // 588], _VOWELS[(i % 588) // 28], _CODAS[i % 28]))
    return out


# 표준발음법 제23항: codas after which ㄱㄷㅂㅅㅈ become tense
_OBSTRUENT_CODAS = set("ㄱㄲㅋㄳㄺㄷㅅㅆㅈㅊㅌㅂㅍㄼㄿㅄ")
_LENIS = set("ㄱㄷㅂㅅㅈ")
_DOUBLE_CODAS = set("ㄳㄵㄶㄺㄻㄼㄽㄾㄿㅀㅄ")
_VERB_POS = {"동", "형", "보"}


def env_tags(word, pos_set):
    """Rule environments present in a spelling (protocol table)."""
    syl = syllables(word)
    tags = set()
    for (_, _, c1), (o2, v2, _) in zip(syl, syl[1:]):
        if c1 and c1 != "ㅇ" and o2 == "ㅇ":
            tags.add("liaison")
        if (c1 in _OBSTRUENT_CODAS and o2 in "ㄴㅁㄹ") or (c1 in "ㅁㅇ" and c1 and o2 == "ㄹ"):
            tags.add("nasalisation")
        if (c1 in _OBSTRUENT_CODAS or c1 == "ㄾ") and o2 in _LENIS:
            tags.add("tensification")
        if (c1 == "ㄴ" and o2 == "ㄹ") or (c1 in ("ㄹ", "ㄾ", "ㅀ") and o2 == "ㄴ"):
            tags.add("lateralisation")
        if (c1 in ("ㅎ", "ㄶ", "ㅀ") and o2 in "ㄱㄷㅈㅅ") or (
            c1 in _OBSTRUENT_CODAS and o2 == "ㅎ"
        ):
            tags.add("aspiration")
        if c1 in ("ㄷ", "ㅌ", "ㄾ") and o2 in ("ㅇ", "ㅎ") and v2 == "ㅣ":
            tags.add("palatalisation")
        if c1 and o2 == "ㅇ" and v2 in "ㅣㅑㅕㅛㅠ":
            tags.add("n_insertion")
        if c1 in _DOUBLE_CODAS and o2 != "ㅇ":
            tags.add("cluster")
    if syl and syl[-1][2] in _DOUBLE_CODAS:
        tags.add("cluster")
    if (
        pos_set & _VERB_POS
        and len(syl) >= 2
        and word.endswith("다")
        and syl[-2][2] in ("ㄴ", "ㄵ", "ㅁ", "ㄻ")
    ):
        tags.add("tensification")
    return tags


# --- frame ----------------------------------------------------------------


def load_frame():
    """Unique spelling -> list of (rank, pos, gloss) rows (protocol, Frame)."""
    frame = {}
    with open(FRAME, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            rank, word, pos, gloss, _level = line.rstrip("\n").split("\t")
            if pos in ("고", "불"):
                continue
            spelling = re.sub(r"\d{2}$", "", word)
            if not re.fullmatch(r"[가-힣]+", spelling):
                continue
            frame.setdefault(spelling, []).append((rank, pos, gloss))
    return frame


# --- dictionary access ----------------------------------------------------


class Dictionary:
    def __init__(self, cache_dir, delay):
        self.cache_dir = cache_dir
        self.delay = delay
        self.fetched = 0
        os.makedirs(cache_dir, exist_ok=True)

    def _get(self, url, data=None):
        key = hashlib.sha256((url + "|" + (data or "")).encode()).hexdigest()
        path = os.path.join(self.cache_dir, key + ".html")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return f.read()
        body = data.encode() if data is not None else None
        req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
        for attempt in range(8):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    text = r.read().decode("utf-8")
                break
            except Exception:  # noqa: BLE001 — retry transient network errors
                if attempt == 7:
                    raise
                time.sleep(min(120, 10 * 2 ** attempt))
        time.sleep(self.delay)
        self.fetched += 1
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return text

    def search(self, spelling):
        """Entry numbers whose bare headword equals the spelling."""
        page = self._get(SEARCH_URL.format(q=urllib.parse.quote(spelling)))
        hits = []
        for m in re.finditer(
            r'searchView\.do\?wordNo=(\d+)[^"]*"\s+class="t_blue1">(.*?)</a>', page, re.S
        ):
            head = re.sub(r"<sup>.*?</sup>", "", m.group(2))
            head = re.sub(r"<[^>]+>|[\s\-^]", "", html.unescape(head))
            if head == spelling and m.group(1) not in hits:
                hits.append(m.group(1))
        return hits

    def entry(self, word_no):
        """{hanja, pos: set, readings: list|None} from one entry page."""
        page = self._get(CONTENT_URL, urllib.parse.urlencode({"wordNo": word_no}))
        hanja = ""
        m = re.search(r'class="org_lang hanja_font">\((.*?)<img', page, re.S)
        if m:
            hanja = re.sub(r"\s", "", html.unescape(m.group(1)))
        text = html.unescape(re.sub(r"<[^>]+>", " ", page))
        pos = {p.strip() for p in re.findall(r"「([^」]+)」", text)} & _POS_NAMES
        readings = None
        m = re.search(r"<dt>\s*발음\s*</dt>\s*<dd>(.*?)</dd>", page, re.S)
        if m:
            field = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
            inner = re.findall(r"\[([^\]]*)\]", field)
            readings = []
            for group in inner:
                for r in group.split("/"):
                    r = re.sub(r"[ː\s\-]", "", r)
                    if r and r not in readings:
                        readings.append(r)
            readings = readings or None
        return {"hanja": hanja, "pos": pos, "readings": readings}


_POS_MAP = {
    "명": {"명사"},
    "동": {"동사"},
    "형": {"형용사"},
    "부": {"부사"},
    "의": {"의존 명사"},
    "관": {"관형사"},
    "대": {"대명사"},
    "수": {"수사"},
    "감": {"감탄사"},
    "보": {"보조 동사", "보조 형용사"},
}
_POS_NAMES = set().union(*_POS_MAP.values())


def _leading_hanja(gloss):
    m = re.match(r"[㐀-鿿豈-﫿]+", gloss)
    return m.group(0) if m else ""


def gold_for(spelling, rows, dic):
    """(readings, kept entry numbers, match kinds, skip reason) per protocol."""
    candidates = dic.search(spelling)
    if not candidates:
        return None, [], [], "no headword match"
    entries = {n: dic.entry(n) for n in candidates}
    kept, kinds = [], []
    for _rank, pos, gloss in rows:
        hanja = _leading_hanja(gloss)
        sel = [n for n in candidates if hanja and entries[n]["hanja"] == hanja]
        kind = "hanja"
        if not sel:
            sel = [n for n in candidates if entries[n]["pos"] & _POS_MAP.get(pos, set())]
            kind = "pos"
        for n in sel:
            if n not in kept:
                kept.append(n)
        if sel:
            kinds.append(kind)
    if not kept:
        return None, [], [], "no entry matches POS/Hanja"
    readings = []
    for n in kept:
        for r in entries[n]["readings"] or []:
            if r not in readings:
                readings.append(r)
    if not readings:
        return None, kept, kinds, "no 발음 field"
    return readings, kept, kinds, None


# --- draw -----------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=DEFAULT_CACHE)
    ap.add_argument("--delay", type=float, default=0.7)
    args = ap.parse_args()

    frame = load_frame()
    order = sorted(frame)
    random.Random(SEED).shuffle(order)
    tags = {s: env_tags(s, {p for _, p, _ in frame[s]}) for s in order}

    dic = Dictionary(args.cache, args.delay)
    need = {"random": N_RANDOM, **{t: K_PER_TAG for t in TAGS}}
    filled = {k: 0 for k in need}
    items = {}  # spelling -> record
    skipped = []
    looked_up = {}

    for pos_in_perm, s in enumerate(order):
        wants = [k for k in need if filled[k] < need[k] and (k == "random" or k in tags[s])]
        if not wants:
            if all(filled[k] >= need[k] for k in need):
                break
            continue
        if s not in looked_up:
            looked_up[s] = gold_for(s, frame[s], dic)
            if len(looked_up) % 25 == 0:
                print(f"  {len(looked_up)} looked up, {dic.fetched} fetched, at {pos_in_perm}",
                      flush=True)
        readings, kept, kinds, reason = looked_up[s]
        if reason:
            skipped.append((pos_in_perm, s, ",".join(sorted(tags[s])), reason,
                            ",".join(kept)))
            continue
        rec = items.setdefault(s, {
            "perm": pos_in_perm, "strata": [], "tags": sorted(tags[s]),
            "gold": readings, "entries": kept, "match": sorted(set(kinds)),
        })
        for k in wants:
            rec["strata"].append(k)
            filled[k] += 1

    with open(OUT_ITEMS, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Exp 3b G2P benchmark — built by experiments/build_g2p_benchmark.py\n")
        f.write("# per experiments/data/g2p_bench_protocol.md (seed %d).\n" % SEED)
        f.write("# Gold = 표준국어대사전 발음 field, vowel length removed; '/' separates\n")
        f.write("# accepted readings. Entry page: " + ENTRY_URL + "\n")
        f.write("# Columns: perm_index, spelling, strata, env_tags, gold, stdict_word_nos, match\n")
        for s, r in sorted(items.items(), key=lambda kv: kv[1]["perm"]):
            f.write("\t".join([
                str(r["perm"]), s, ",".join(r["strata"]), ",".join(r["tags"]) or "-",
                "/".join(r["gold"]), ",".join(r["entries"]), ",".join(r["match"]),
            ]) + "\n")
    with open(OUT_SKIPPED, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Drawn spellings skipped because the dictionary gives no gold.\n")
        f.write("# Columns: perm_index, spelling, env_tags, reason, stdict_word_nos\n")
        for row in skipped:
            f.write("\t".join(str(c) for c in row) + "\n")

    print(f"frame: {len(frame)} spellings; items: {len(items)}; skipped: {len(skipped)}; "
          f"fetched: {dic.fetched}")
    for k in need:
        avail = sum(1 for s in order if k == "random" or k in tags[s])
        print(f"  {k:15s} {filled[k]:3d}/{need[k]}  (frame has {avail})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
