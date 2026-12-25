"use client";
import { useState } from "react";
import s from "./page.module.css";

const names = { plan: "Planned", research: "Researched", report: "Report" };

export default function Home() {
  const [question, setQuestion] = useState("");
  const [steps, setSteps] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function handle(msg) {
    if (msg.step) setSteps((prev) => [...prev, msg]);
    else if (msg.error) setError(msg.error);
    else setResult(msg);
  }

  async function submit(e) {
    e.preventDefault();
    setSteps([]);
    setResult(null);
    setError("");
    setBusy(true);
    try {
      const res = await fetch("/api/research", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      if (!res.ok) throw new Error();
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop();
        lines.filter(Boolean).forEach((line) => handle(JSON.parse(line)));
      }
    } catch {
      setError("Could not reach the server. Check that the Python server is running, then retry.");
    }
    setBusy(false);
  }

  return (
    <main className={s.main}>
      <h1>Ask a question, get claims you can check</h1>
      <form onSubmit={submit} className={s.form}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          required
          minLength={3}
          maxLength={300}
          aria-label="Research question"
          placeholder="How are AI coding tools changing entry-level jobs?"
        />
        <button disabled={busy}>{busy ? "Researching…" : "Research"}</button>
      </form>

      <ol className={s.steps} aria-live="polite">
        {steps.map((step, i) => (
          <li key={i}>{names[step.step]}: {step.note}</li>
        ))}
      </ol>
      {error && <p className={s.bad}>{error}</p>}

      {result && (
        <>
          <p>{Math.round(result.score * 100)}% of first-draft claims passed the check.</p>
          {result.sections.map((section, i) => (
            <section key={i}>
              <h2>{section.question}</h2>
              {section.claims.length === 0 && <p>Not enough evidence in the sources found.</p>}
              {section.claims.map((claim, j) => (
                <div key={j} className={s.claim}>
                  <p>{claim.text}</p>
                  <a href={/^https?:/.test(claim.url) ? claim.url : undefined} target="_blank" rel="noopener noreferrer">
                    {claim.title}
                  </a>
                </div>
              ))}
              {section.rejected.length > 0 && (
                <details>
                  <summary className={s.bad}>{section.rejected.length} claims left out</summary>
                  {section.rejected.map((r, j) => <p key={j}>{r}</p>)}
                </details>
              )}
            </section>
          ))}
        </>
      )}
    </main>
  );
}