"use client";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { IconChat, IconLogo, IconSend, IconTrash } from "./Icons";

const SUGGESTIONS = [
  "List my repositories",
  "Analyze <owner>/<repo> and identify potential issues. Separate confirmed from potential.",
  "Show the latest commits of <owner>/<repo>",
];

// Conversation memory: the chat is kept in this browser (localStorage) and the last
// HISTORY_TURNS messages are sent to the backend with every question.
const STORAGE_KEY = "rootly.chat.v1";
const MAX_STORED = 60;
const HISTORY_TURNS = 20;

function loadChat() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [ready, setReady] = useState(false); // true once the saved chat has been loaded
  const list = useRef(null);

  // restore the previous conversation after mount (not during SSR, to avoid hydration mismatches)
  useEffect(() => {
    setMessages(loadChat());
    setReady(true);
  }, []);

  // save the conversation whenever it changes
  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-MAX_STORED)));
    } catch {
      /* storage full or unavailable: ignore */
    }
  }, [messages, ready]);

  // scroll only the message list (scrollIntoView would scroll the whole page)
  useEffect(() => {
    const el = list.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  const send = async (text) => {
    const content = text.trim();
    if (!content || loading) return;

    // earlier turns the agent should remember (error bubbles are not part of the conversation)
    const history = messages
      .filter((m) => !m.error && m.content)
      .slice(-HISTORY_TURNS)
      .map((m) => ({ role: m.role === "bot" ? "assistant" : "user", content: m.content }));

    setMessages((m) => [...m, { role: "user", content }]);
    setInput("");
    setLoading(true);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: content, history }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${res.status})`);
      setMessages((m) => [...m, { role: "bot", content: data.reply, tools: data.tools_used }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "bot", content: `**Error:** ${err.message}`, error: true }]);
    } finally {
      setLoading(false);
    }
  };

  const newChat = () => {
    if (loading) return;
    setMessages([]);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  };

  return (
    <div className="page">
      <div className="page-head">
        <span className="eyebrow"><IconChat size={14} /> Assistant</span>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <h1>Ask Rootly</h1>
          {messages.length > 0 && (
            <button type="button" className="btn ghost danger small" onClick={newChat} disabled={loading}>
              <IconTrash size={14} /> New chat
            </button>
          )}
        </div>
        <p className="sub">Free-form questions about your repositories. Rootly remembers the earlier messages of this conversation.</p>
      </div>
      <div className="chat">
        <div className="msgs" ref={list}>
          {messages.length === 0 && (
            <>
              <div className="intro">
                <div className="ico"><IconLogo size={26} /></div>
                <h3>What would you like to know?</h3>
                <p>Try one of these to get started.</p>
              </div>
              <div className="suggest">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="suggest-card" onClick={() => send(s)}>
                    <IconChat size={16} />
                    {s}
                  </button>
                ))}
              </div>
            </>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg-row ${m.role}`}>
              <div className={`avatar ${m.role}`}>{m.role === "bot" ? <IconLogo size={17} /> : "U"}</div>
              <div className={`msg ${m.role}`}>
                {m.role === "bot" ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown> : m.content}
                {m.tools && Object.keys(m.tools).length > 0 && (
                  <div className="msg-tools">
                    {Object.entries(m.tools).map(([name, n]) => (
                      <span key={name} className="chip tool">{name} ×{n}</span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="msg-row bot">
              <div className="avatar bot"><IconLogo size={17} /></div>
              <div className="msg bot" aria-label="Rootly is investigating"><span className="typing"><i /><i /><i /></span></div>
            </div>
          )}
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); send(input); }}>
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about a repository…" disabled={loading} aria-label="Message" />
          <button className="btn" disabled={loading || !input.trim()} aria-label="Send"><IconSend size={16} /></button>
        </form>
      </div>
    </div>
  );
}