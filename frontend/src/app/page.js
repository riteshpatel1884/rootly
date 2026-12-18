"use client";
import { useEffect, useState } from "react";
import Chat from "../components/Chat";
import History from "../components/History";
import Investigate from "../components/Investigate";
import { IconChat, IconClock, IconLogo, IconMoon, IconSearch, IconSun } from "../components/Icons";
import { clearHistory, loadHistory, removeReport, saveReport } from "../lib/history";

const TABS = [
  ["investigate", "Investigate", IconSearch],
  ["chat", "Ask Rootly", IconChat],
  ["history", "History", IconClock],
];

function Brand() {
  return (
    <div className="brand">
      <div className="logo"><IconLogo size={20} /></div>
      <div className="brand-name">Root<span>ly</span><small className="brand-tag">AI debugging agent</small></div>
    </div>
  );
}

function Status({ health }) {
  if (!health) return <div className="row-s"><span className="dot pulse" />Checking backend…</div>;
  if (health.error) return <div className="row-s"><span className="dot bad" />Backend unreachable</div>;
  return (
    <>
      <div className="row-s"><span className="dot ok" />Backend online</div>
      <div className="row-s"><span className={`dot ${health.github_tools_loaded > 0 ? "ok" : "bad"}`} />GitHub tools: {health.github_tools_loaded}</div>
      <div className="row-s"><span className={`dot ${health.investigation_ready ? "ok" : "warn"}`} />Investigation {health.investigation_ready ? "ready" : "unavailable"}</div>
      {health.llm_model && <div className="model">{health.llm_model}</div>}
    </>
  );
}

function ThemeSwitch({ theme, setTheme }) {
  return (
    <div className="theme" role="group" aria-label="Theme">
      <button type="button" aria-pressed={theme === "light"} onClick={() => setTheme("light")}><IconSun size={16} /><span>Light</span></button>
      <button type="button" aria-pressed={theme === "dark"} onClick={() => setTheme("dark")}><IconMoon size={16} /><span>Dark</span></button>
    </div>
  );
}

export default function Home() {
  const [tab, setTab] = useState("investigate");
  const [health, setHealth] = useState(null);
  const [history, setHistory] = useState([]);
  const [theme, setThemeState] = useState("dark");

  useEffect(() => setHistory(loadHistory()), []);

  // pick up the theme the inline script in layout.js already applied
  useEffect(() => {
    const t = document.documentElement.getAttribute("data-theme");
    if (t === "light" || t === "dark") setThemeState(t);
  }, []);

  const setTheme = (t) => {
    setThemeState(t);
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("rootly.theme", t); } catch { /* storage unavailable */ }
  };

  useEffect(() => {
    let alive = true;
    const poll = async () => {
      try {
        const res = await fetch("/api/health", { cache: "no-store" });
        const data = await res.json();
        if (alive) setHealth(res.ok ? data : { error: true });
      } catch {
        if (alive) setHealth({ error: true });
      }
    };
    poll();
    const t = setInterval(poll, 20000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  const navButtons = (
    TABS.map(([id, label, Icon]) => (
      <button key={id} className={`nav ${tab === id ? "active" : ""}`} onClick={() => setTab(id)} aria-current={tab === id ? "page" : undefined}>
        <Icon size={18} />
        {label}
        {id === "history" && history.length > 0 && <span className="count">{history.length}</span>}
      </button>
    ))
  );

  return (
    <div className="app">
      <aside className="sidebar">
        <Brand />
        <div className="nav-label">Workspace</div>
        {navButtons}
        <div className="sidebar-foot">
          <div className="status"><Status health={health} /></div>
          <ThemeSwitch theme={theme} setTheme={setTheme} />
        </div>
      </aside>

      <div>
        <header className="mobile-top">
          <Brand />
          <ThemeSwitch theme={theme} setTheme={setTheme} />
        </header>
        <main className="main">
          {/* all tabs stay mounted so chat and in-progress investigations survive tab switches */}
          <div hidden={tab !== "investigate"}><Investigate onDone={(r) => setHistory(saveReport(r))} /></div>
          <div hidden={tab !== "chat"}><Chat /></div>
          <div hidden={tab !== "history"}>
            <History history={history} onRemove={(id) => setHistory(removeReport(id))} onClear={() => setHistory(clearHistory())} />
          </div>
        </main>
        <nav className="mobile-nav" aria-label="Primary">{navButtons}</nav>
      </div>
    </div>
  );
}