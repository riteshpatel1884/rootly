# ClaimCheck: a research agent that checks its own citations

Ask a broad question. The agent splits it into 2–4 sub-questions, searches the web for each, writes short cited claims and checks every claim against its source before showing it.

**Stack:** LangGraph, Groq (`openai/gpt-oss-120b`), Tavily, Pydantic, FastAPI, Next.js

## How it works

```mermaid
flowchart LR
  Q[Question] --> P[Plan 2–4 sub-questions]
  P --> S[Search]
  S --> W[Write claims]
  W --> V[Verify]
  V -- failed, one retry --> W
  V -- next sub-question --> S
  V --> R[Cited report]
```

A claim is accepted only if both checks pass:

1. The model judges that the cited source supports the claim.
2. The supporting quote it returns is found in that source's text (punctuation and case are ignored).

## Results

Run on 20 questions across technology, health, environment, finance and science (December 2026).

| Measure | Result |
|---|---|
| First-draft claims | 128 |
| Rejected by the verifier | 24 (19%) |
| Claims added by the retry | 15 |
| Final cited claims | 119 |
| Citation support, manual check of 50 random accepted claims | **44/50 (88%)** |

**How to read this**

- 88% means the cited source supported the claim. It does **not** mean the claim is true.
- It is a small sample marked by one person (roughly ±9 points).
- A rejected claim is not necessarily false, and rejections were not checked by hand.
- First drafts were not hand-checked, so these results do not show how much verification improves accuracy.

## Known limitations

- **A source can be wrong.** In an earlier development run, an accepted claim presented TCS's 2025 job cuts as an effect on entry-level engineers. The cuts were mainly at middle and senior level.
- Source quality varies. A few domains are blocked, but weak blogs still get through.
- Only the first 1,200 characters of each search result are read.
- Groq's free-tier rate limits make runs slow and can stop them.
- The model occasionally returns output that fails validation, even after retries.

## Run locally

Backend (add `GROQ_API_KEY` and `TAVILY_API_KEY` to `backend/.env`):

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn api:app --reload
```

Frontend, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. For a deployed backend, set `API_URL` in the frontend's environment.

## Reproduce the evaluation

```bash
cd backend
python eval.py    # runs the 20 questions, writes claims.csv
python stats.py   # prints counts, writes sample.csv for manual marking
```

Search results and model output change over time, so your numbers will differ. Running `stats.py` again overwrites `sample.csv`, so copy it before marking.