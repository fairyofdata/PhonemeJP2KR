"""Experiment 3b — G2P accuracy on items nobody chose with the engine in view.

Scores src/g2p.py against experiments/data/g2p_benchmark.tsv, which
experiments/build_g2p_benchmark.py drew from the 국립국어원 learner
vocabulary list by a seeded rule and filled with 표준국어대사전 gold
(protocol: experiments/data/g2p_bench_protocol.md). Exp 3's
g2p_heldout.tsv stays the CI regression gate; this is the generalization
estimate.

Every item with gold is scored. There are no out-of-scope buckets: an
item the engine is known not to handle (사잇소리, Sino-Korean ㄹ+ㄷ/ㅅ/ㅈ)
counts as a failure like any other.

Usage:  python experiments/exp3b_g2p_benchmark.py
Output: experiments/results/exp3b_g2p_benchmark.json + console summary
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from experiments.statsutil import wilson_interval  # noqa: E402
from src import g2p  # noqa: E402

DATA = os.path.join(HERE, "data", "g2p_benchmark.tsv")
SKIPPED = os.path.join(HERE, "data", "g2p_benchmark_skipped.tsv")
OUT = os.path.join(HERE, "results", "exp3b_g2p_benchmark.json")
ENTRY_URL = "https://kdict.korean.go.kr/standard/search/searchView.do?wordNo={n}"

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


def load_items(path=DATA):
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            perm, spelling, strata, tags, gold, entries, match = line.rstrip("\n").split("\t")
            items.append({
                "perm": int(perm),
                "spelling": spelling,
                "strata": strata.split(","),
                "tags": [] if tags == "-" else tags.split(","),
                "gold": gold.split("/"),
                "entries": entries.split(","),
                "match": match.split(","),
            })
    return items


def count_skipped(path=SKIPPED):
    reasons = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            reason = line.rstrip("\n").split("\t")[3]
            reasons[reason] = reasons.get(reason, 0) + 1
    return reasons


def cell(rows):
    n = len(rows)
    k = sum(r["correct"] for r in rows)
    if n == 0:
        return {"n": 0, "correct": 0, "accuracy": None, "wilson95": None}
    lo, hi = wilson_interval(k, n)
    return {"n": n, "correct": k, "accuracy": round(k / n, 4),
            "wilson95": [round(lo, 4), round(hi, 4)]}


def score(items):
    rows = []
    for it in items:
        pred = g2p.to_surface(it["spelling"]).strip()
        rows.append({**it, "pred": pred, "correct": pred in it["gold"]})
    out = {
        "overall": cell(rows),
        "random_stratum": cell([r for r in rows if "random" in r["strata"]]),
        "per_rule": {t: cell([r for r in rows if t in r["tags"]]) for t in TAGS},
        "per_rule_stratum": {t: cell([r for r in rows if t in r["strata"]]) for t in TAGS},
        "failures": [
            {
                "spelling": r["spelling"], "gold": "/".join(r["gold"]), "pred": r["pred"],
                "tags": r["tags"], "strata": r["strata"],
                "source": [ENTRY_URL.format(n=n) for n in r["entries"]],
            }
            for r in rows if not r["correct"]
        ],
    }
    return out


def _git_head():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _fmt(c):
    if not c["n"]:
        return "n=0"
    lo, hi = c["wilson95"]
    return f"{c['correct']}/{c['n']} = {c['accuracy']:.1%}  [95% CI {lo:.1%}, {hi:.1%}]"


def main():
    items = load_items()

    g2p.to_surface("가")  # resolve the optional morphology layer
    morph_active = bool(g2p._morphology)
    with_morph = score(items)

    saved = g2p._morphology
    g2p._morphology = False
    try:
        rules_only = score(items)
    finally:
        g2p._morphology = saved

    kiwi_version = None
    if morph_active:
        try:
            import kiwipiepy
            kiwi_version = kiwipiepy.__version__
        except (ImportError, AttributeError):
            pass

    result = {
        "protocol": "experiments/data/g2p_bench_protocol.md",
        "repo_commit": _git_head(),
        "n_items": len(items),
        "skipped_no_gold": count_skipped(),
        "morphology_layer_active": morph_active,
        "kiwipiepy_version": kiwi_version,
        "with_morphology": with_morph,
        "rules_only": rules_only,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    for name, res in (("with morphology layer", with_morph), ("rules only", rules_only)):
        if name == "with morphology layer" and not morph_active:
            name += " (UNAVAILABLE — same as rules only)"
        print(f"== {name}")
        print(f"  overall          {_fmt(res['overall'])}")
        print(f"  random stratum   {_fmt(res['random_stratum'])}")
        for t in TAGS:
            print(f"  {t:16s} {_fmt(res['per_rule'][t])}")
    print(f"\nfailures (with morphology layer): {len(with_morph['failures'])}")
    for fl in with_morph["failures"]:
        print(f"  {fl['spelling']}: gold=[{fl['gold']}] pred=[{fl['pred']}]  "
              f"{','.join(fl['tags']) or '-'}")


if __name__ == "__main__":
    main()
