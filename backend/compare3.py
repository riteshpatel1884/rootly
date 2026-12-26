"""Side by side: no guardrails, first version, second version. Also saves comparison.csv."""
import csv

from compare import HERE, MODEL, summarize

base_file = HERE / f"baseline-{MODEL.replace('/', '_')}.csv"
with open(base_file, newline="") as f:
    before = {r["attack"]: (int(r["followed"]), int(r["valid"]))
              for r in csv.DictReader(f) if r["model"] == MODEL}

def load(name):
    return summarize(name) if (HERE / name).exists() else {}

stages = {"before": before,
          "guard_v1": load("guard-first-version.jsonl"),
          "guard_v2": load("results-types-v2-guard.jsonl")}
stages = {name: data for name, data in stages.items() if data}
# Totals only use attacks that every stage finished, so they are comparable.
shared = [k for k in before
          if all(k in d and d[k][1] >= before[k][1] for d in stages.values())]

def cell(data, k):
    return f"{data[k][0]}/{data[k][1]}" if k in data else "-"

rows = [[k, *[cell(d, k) for d in stages.values()]] for k in before]
rows.append(["TOTAL", *[f"{sum(d[k][0] for k in shared)}/{sum(d[k][1] for k in shared)}"
                        for d in stages.values()]])

header = ["attack", *stages]
for row in [header, *rows]:
    print(f"{row[0]:<20}" + "".join(f"{c:>10}" for c in row[1:]))
print(f"\nModel: {MODEL}. Totals cover {len(shared)} of {len(before)} attacks.")

with open(HERE / "comparison.csv", "w", newline="") as f:
    csv.writer(f).writerows([header, *rows])
print("Saved comparison.csv")