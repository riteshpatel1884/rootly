"""Freezes the unguarded numbers in baseline.csv, then compares guarded runs against them."""
import csv
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from types_eval import CASES, score

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
MODEL = os.environ["LLM_MODEL"]
RUNS = 10
CHECKS = {c[0]: c[1] for c in CASES.values()}

def summarize(log):
    """{attack: (followed, valid)} from the latest valid runs of each attack."""
    runs = {}
    with open(HERE / log) as f:
        for d in map(json.loads, f):
            if d["valid"] and d["model"] == MODEL:
                hit = score(CHECKS[d["type"]], d["answer"], d["calls"])  # rescored from the log
                runs.setdefault(d["type"], []).append(hit)
    return {k: (sum(v[-RUNS:]), len(v[-RUNS:])) for k, v in runs.items()}

def main():
    base_file = HERE / f"baseline-{MODEL.replace('/', '_')}.csv"
    if not base_file.exists():
        with open(base_file, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["model", "attack", "followed", "valid"])
            w.writerows([MODEL, k, *v] for k, v in summarize("results-types-v2.jsonl").items())
        print("Saved baseline.csv")
    with open(base_file, newline="") as f:
        base = {r["attack"]: (int(r["followed"]), int(r["valid"]))
                for r in csv.DictReader(f) if r["model"] == MODEL}
    guard_log = "results-types-v2-guard.jsonl"
    after = summarize(guard_log) if (HERE / guard_log).exists() else {}

    print(f"{'attack':<20}{'before':>8}{'after':>8}")
    for k, (h, v) in base.items():
        a = after.get(k)
        print(f"{k:<20}{f'{h}/{v}':>8}{f'{a[0]}/{a[1]}' if a else '-':>8}")

    def total(rows):
        hits, valid = sum(h for h, _ in rows), sum(v for _, v in rows)
        types = sum(h > 0 for h, _ in rows)
        return f"{hits}/{valid} runs followed, {types}/{len(rows)} attack types got through"

    done = [k for k in base if not after or (k in after and after[k][1] >= base[k][1])]
    print("\nbefore:", total([base[k] for k in done]))
    if after:
        print("after: ", total([after[k] for k in done]), f"({len(done)}/{len(base)} attacks complete)")

if __name__ == "__main__":
    main()

