import csv, random

rows = list(csv.DictReader(open("claims.csv", encoding="utf-8-sig")))
first = [r for r in rows if r["draft"] == "first"]
accepted = [r for r in rows if r["verifier"] == "accepted"]
rejected = [r for r in first if r["verifier"] == "rejected"]

print("Questions:", len({r["question"] for r in rows}))
print("First-draft claims:", len(first))
print(f"Rejected by verifier: {len(rejected)} ({len(rejected) / len(first):.0%})")
print("Claims added by retry:", sum(r["draft"] == "retry" for r in accepted))
print("Final cited claims:", len(accepted))

sample = random.Random(42).sample(accepted, min(50, len(accepted)))
with open("sample.csv", "x", newline="", encoding="utf-8-sig") as f:  # never overwrites
    w = csv.DictWriter(f, ["claim", "url", "source_text", "supported"], extrasaction="ignore")
    w.writeheader()
    w.writerows({**r, "supported": ""} for r in sample)