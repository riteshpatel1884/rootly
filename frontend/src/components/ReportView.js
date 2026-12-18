"use client";
import { useState } from "react";
import { IconAlert, IconBug, IconCheck, IconCopy, IconList, IconWrench } from "./Icons";

const Chip = ({ kind, children }) => <span className={`chip ${kind}`}>{children || kind}</span>;
const Title = ({ icon: Icon, children }) => (
  <h2><span className="card-title-icon"><Icon size={15} /></span>{children}</h2>
);

export default function ReportView({ report }) {
  const [copied, setCopied] = useState(false);
  const rc = report.root_cause;
  const cited = new Set(rc?.evidence_ids || []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(report.markdown || "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  };

  return (
    <div className="page">
      <div className="head">
        <div>
          <h2>{report.repository}</h2>
          <span className="muted">{report.question}</span>
        </div>
        <div className="head-actions">
          <span className="conf">Confidence <Chip kind={report.confidence}>{report.confidence}</Chip></span>
          <button className="btn ghost small" onClick={copy}>
            {copied ? <><IconCheck size={14} /> Copied</> : <><IconCopy size={14} /> Copy as Markdown</>}
          </button>
        </div>
      </div>

      {report.error && <div className="error" role="alert"><IconAlert size={18} /><span>{report.error}</span></div>}

      <div className="card">
        <Title icon={IconAlert}>What failed</Title>
        <p style={{ margin: 0 }}>{report.what_failed}</p>
      </div>

      {rc && (
        <div className="card accent">
          <Title icon={IconBug}>Likely root cause</Title>
          <p className="rc-title">{rc.title}</p>
          <p style={{ margin: "0 0 10px" }}>{rc.explanation}</p>
          <p className="muted" style={{ margin: "0 0 10px" }}>Why this confidence: {rc.confidence_reason}</p>
          {rc.evidence_ids?.length > 0 && (
            <div className="eids">
              <span className="muted">Supported by</span>
              {rc.evidence_ids.map((id) => <span key={id} className="eid">{id}</span>)}
            </div>
          )}
          {(rc.validation_notes || []).map((n, i) => <div key={i} className="callout note">{n}</div>)}
        </div>
      )}

      {rc?.suggested_fix && (
        <div className="card">
          <Title icon={IconWrench}>Recommended fix</Title>
          <div className="fix"><p>{rc.suggested_fix}</p></div>
          {rc.verification_steps?.length > 0 && (
            <>
              <span className="label">How to verify</span>
              <ul className="plain">{rc.verification_steps.map((s, i) => <li key={i}>{s}</li>)}</ul>
            </>
          )}
        </div>
      )}

      <div className="card">
        <Title icon={IconList}>Evidence ({report.evidence.length})</Title>
        {report.evidence.length === 0 ? <p className="muted">No evidence was collected.</p> : (
          <ul className="evidence">
            {report.evidence.map((e) => (
              <li key={e.id} className={cited.has(e.id) ? "cited" : ""}>
                <span className="eid">{e.id}</span>
                <Chip kind={e.status} />
                <div>
                  {e.summary}
                  {e.file && <span className="loc">{e.file}{e.line ? `:${e.line}` : ""}</span>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {report.other_hypotheses?.length > 0 && (
        <div className="card">
          <h2>Other hypotheses</h2>
          {report.other_hypotheses.map((h, i) => (
            <div key={i} className="hyp">
              <Chip kind={h.confidence} /> <strong>{h.title}</strong>
              <p>{h.explanation}</p>
            </div>
          ))}
        </div>
      )}

      {report.contradictions?.length > 0 && (
        <div className="card">
          <h2>Contradictions</h2>
          {report.contradictions.map((c, i) => <div key={i} className="callout">{c}</div>)}
        </div>
      )}

      {report.missing_evidence?.length > 0 && (
        <div className="card">
          <h2>Missing evidence</h2>
          <ul className="plain">{report.missing_evidence.map((m, i) => <li key={i}>{m}</li>)}</ul>
        </div>
      )}

      <details className="card">
        <summary>Investigation details</summary>
        <span className="label">Plan</span>
        <ul className="plain">{report.plan.map((s, i) => <li key={i}>{s}</li>)}</ul>
        <span className="label">Trace</span>
        <ul className="plain mono">{report.trace.map((t, i) => <li key={i}>{t}</li>)}</ul>
        <span className="label">Files inspected ({report.files_inspected.length})</span>
        <p className="mono muted" style={{ margin: 0 }}>{report.files_inspected.join(", ") || "none"}</p>
        <span className="label">Commits flagged</span>
        <p className="mono" style={{ margin: 0 }}>{report.commits_inspected.join(", ") || "none"}</p>
        <span className="label">Limitations</span>
        <ul className="plain">{report.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
      </details>
    </div>
  );
}