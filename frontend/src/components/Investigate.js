"use client";
import { useEffect, useRef, useState } from "react";
import ReportView from "./ReportView";
import { IconAlert, IconSearch } from "./Icons";

const EXAMPLE = `Traceback (most recent call last):
  File "/app/backend/app/main.py", line 46, in ask
    mod = importlib.import_module(path)
  File "/app/backend/app/versions/toolkit/corpus.py", line 22, in <module>
    import pymupdf
ModuleNotFoundError: No module named 'pymupdf'`;

export default function Investigate({ onDone }) {
  const [repository, setRepository] = useState("");
  const [error, setError] = useState("");
  const [question, setQuestion] = useState("Why is my application failing?");
  const [ref, setRef] = useState("");
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [report, setReport] = useState(null);
  const [problem, setProblem] = useState("");
  const timer = useRef(null);

  useEffect(() => () => clearInterval(timer.current), []);

  const submit = async (e) => {
    e.preventDefault();
    setProblem("");
    setReport(null);
    setLoading(true);
    setElapsed(0);
    timer.current = setInterval(() => setElapsed((s) => s + 1), 1000);
    try {
      const res = await fetch("/api/investigate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          repository: repository.trim(),
          error_message: error,
          question: question.trim() || undefined,
          ref: ref.trim() || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        const d = data.detail;
        throw new Error(typeof d === "string" ? d : d ? JSON.stringify(d) : `Request failed (${res.status})`);
      }
      setReport(data);
      onDone(data);
    } catch (err) {
      setProblem(err.message || "Something went wrong.");
    } finally {
      clearInterval(timer.current);
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-head">
        <span className="eyebrow"><IconSearch size={14} /> Root-cause analysis</span>
        <h1>Investigate a failure</h1>
        <p className="sub">Paste an error or log excerpt. Rootly gathers evidence from the repository and explains the likely root cause.</p>
      </div>

      <form className="card" onSubmit={submit}>
        <div className="row">
          <div className="field">
            <label htmlFor="repo">Repository <span className="hint">(owner/repo)</span></label>
            <input id="repo" value={repository} onChange={(e) => setRepository(e.target.value)}
              placeholder="riteshpatel1884/RagOps" pattern="[\w.\-]+/[\w.\-]+" required />
          </div>
          <div className="field">
            <label htmlFor="ref">Branch, tag or commit <span className="hint">(optional)</span></label>
            <input id="ref" value={ref} onChange={(e) => setRef(e.target.value)} placeholder="default branch" />
          </div>
        </div>
        <div className="field">
          <label htmlFor="q">Question</label>
          <input id="q" value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="err">Error message / traceback / log excerpt</label>
          <textarea id="err" value={error} onChange={(e) => setError(e.target.value)} required minLength={3}
            placeholder="Paste the error here…" />
        </div>
        <div className="actions">
          <button className="btn" disabled={loading}>
            {loading ? <><span className="spinner" /> Investigating…</> : <><IconSearch size={16} /> Investigate</>}
          </button>
          <button type="button" className="btn ghost" onClick={() => setError(EXAMPLE)} disabled={loading}>Use example error</button>
          {loading && <span className="muted">{elapsed}s · this can take up to a minute</span>}
        </div>
        {loading && <div className="progress" role="progressbar" aria-label="Investigating" />}
      </form>

      {problem && <div className="error" role="alert"><IconAlert size={18} /><span>{problem}</span></div>}

      {!report && !loading && !problem && (
        <div className="tips">
          <div className="tip"><div className="n">1</div><strong>Point to a repo</strong><span>Any GitHub repository your token can read.</span></div>
          <div className="tip"><div className="n">2</div><strong>Paste the failure</strong><span>Tracebacks, build logs or a plain error message.</span></div>
          <div className="tip"><div className="n">3</div><strong>Get cited evidence</strong><span>Every claim links back to files and commits.</span></div>
        </div>
      )}

      {report && <ReportView report={report} />}
    </div>
  );
}