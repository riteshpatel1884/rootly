"use client";
import { useState } from "react";
import ReportView from "./ReportView";
import { IconClock, IconTrash } from "./Icons";

export default function History({ history, onRemove, onClear }) {
  const [selected, setSelected] = useState(null);
  const current = history.find((h) => h.id === selected) || null;

  return (
    <div className="page">
      <div className="page-head">
        <span className="eyebrow"><IconClock size={14} /> Saved reports</span>
        <h1>Investigation history</h1>
        <p className="sub">Saved in this browser only. Clearing site data removes it.</p>
      </div>
      {history.length === 0 ? (
        <div className="card empty">
          <div className="ico"><IconClock size={22} /></div>
          <h3>No investigations yet</h3>
          <p>Run one from the Investigate tab and it will show up here.</p>
        </div>
      ) : (
        <div className="hist">
          <div className="hist-list">
            {history.map((h) => (
              <button key={h.id} className={`hitem ${h.id === selected ? "active" : ""}`} onClick={() => setSelected(h.id)}>
                <div className="hitem-top">
                  <strong>{h.repository}</strong>
                  <span className={`chip ${h.report.confidence}`}>{h.report.confidence}</span>
                </div>
                <time>{new Date(h.createdAt).toLocaleString()}</time>
                <p>{(h.report.what_failed || "").slice(0, 140)}</p>
              </button>
            ))}
            <button className="btn ghost danger small" onClick={() => { setSelected(null); onClear(); }}><IconTrash size={14} /> Clear all</button>
          </div>
          <div>
            {current ? (
              <>
                <div className="report-bar">
                  <button className="btn ghost danger small" onClick={() => { onRemove(current.id); setSelected(null); }}><IconTrash size={14} /> Delete this report</button>
                </div>
                <ReportView report={current.report} />
              </>
            ) : (
              <div className="card empty">
                <div className="ico"><IconClock size={22} /></div>
                <h3>Select an investigation</h3>
                <p>Pick a report from the list to view its full analysis.</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}