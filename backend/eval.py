"""python eval.py        -> run the test questions, append claims to claims.csv
python eval.py score  -> compute numbers after you fill 'supported' and 'true' with y or n"""
import csv, json, os, sys, time

QUESTIONS = [
    "What is UPI Lite and what are its limits?",
    "How has UPI changed digital payments in India, what frauds are common, and how can users stay safe?",
    "How does sleep deprivation affect college students' memory, mood and health?",
    "What causes winter air pollution in Delhi NCR, how does it affect health, and which measures have worked?",
    "Are electric scooters cheaper than petrol scooters in India over five years, and what are the drawbacks?",
    "What can quantum computers do today, and could they break current encryption?",
    "How are AI coding tools changing entry-level software jobs in India, and what skills should a 2027 graduate build?",
    "Do AI coding tools make developers faster?",
    "What is the Model Context Protocol and how does it differ from function calling?",
    "What is prompt injection and what defences work against it?",
    "What are the key sectors of India's economy and what challenges does it face?",
    "How do vaccines work and why are booster doses needed?",
    "What is the James Webb Space Telescope and what has it discovered?",
    "How does India's GST work and what changed in the 2025 reforms?",
    "What are the benefits and risks of intermittent fasting for adults?",
    "How has ISRO's space programme progressed and what missions are planned?",
    "What is retrieval augmented generation and how is it evaluated?",
    "Why is groundwater depleting in north India and what can reduce it?",
    "What is 5G, how does it differ from 4G, and how far has India rolled it out?",
    "Does remote work affect productivity and employee wellbeing?",
]
FIELDS = ["question", "draft", "verifier", "claim", "url", "source_text", "supported", "true"]
CLAIMS, DONE = "claims.csv", "done.json"

def safe(text):  # stop spreadsheet apps reading web text as a formula
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text

def run():
    import agent
    real_check, rows, seen = agent.check, [], []

    def logged_check(claims, sources):
        good, bad = real_check(claims, sources)
        draft = "retry" if any(s is sources for s in seen) else "first"
        seen.append(sources)
        for c in claims:
            s = sources[c.source] if 0 <= c.source < len(sources) else {"url": "", "content": ""}
            rows.append({"draft": draft, "verifier": "accepted" if c in good else "rejected",
                         "claim": safe(c.text), "url": s["url"], "source_text": safe(s["content"])})
        return good, bad

    agent.check = logged_check
    done = json.load(open(DONE)) if os.path.exists(DONE) else {}
    for q in QUESTIONS:
        if q in done:
            continue
        rows.clear()
        seen.clear()
        start = time.time()
        try:
            agent.app.invoke({"question": q})
        except Exception as e:
            print(f"FAILED (run again later): {q} -> {type(e).__name__}")
            continue
        new_file = not os.path.exists(CLAIMS)
        with open(CLAIMS, "a", newline="", encoding="utf-8-sig" if new_file else "utf-8") as f:
            w = csv.DictWriter(f, FIELDS, restval="")
            if new_file:
                w.writeheader()
            w.writerows({"question": q, **r} for r in rows)
        done[q] = round(time.time() - start, 1)
        json.dump(done, open(DONE, "w"), indent=2)
        print(f"{len(done)}/{len(QUESTIONS)} done: {q}")

def rate(rows, column):
    marked = [r[column].strip().lower() for r in rows]
    marked = [m for m in marked if m in ("y", "n")]
    if not marked:
        return "not marked"
    return f"{marked.count('y') / len(marked):.0%} ({marked.count('y')}/{len(marked)})"

def score():
    rows = list(csv.DictReader(open(CLAIMS, encoding="utf-8-sig")))
    first = [r for r in rows if r["draft"] == "first"]
    final = [r for r in rows if r["verifier"] == "accepted"]
    times = sorted(json.load(open(DONE)).values())
    print(f"Questions: {len(times)} | median seconds: {times[len(times) // 2]}")
    print("Supported by source, first draft (no verification):", rate(first, "supported"))
    print("Supported by source, final accepted claims:        ", rate(final, "supported"))
    print("Actually true, final accepted claims:              ", rate(final, "true"))
    print("Rejected claims that were in fact supported:       ",
          rate([r for r in rows if r["verifier"] == "rejected"], "supported"))

score() if sys.argv[1:] == ["score"] else run()