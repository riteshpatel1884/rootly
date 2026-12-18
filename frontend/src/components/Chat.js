"use client";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { IconChat, IconLogo, IconSend } from "./Icons";

const SUGGESTIONS = [
  "List my repositories",
  "Analyze riteshpatel1884/RagOps and identify potential issues. Separate confirmed from potential.",
  "Show the latest commits of riteshpatel1884/RagOps",
];

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const list = useRef(null);

  // scroll only the message list (scrollIntoView would scroll the whole page)
  useEffect(() => {
    const el = list.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  const send = async (text) => {
    const content = text.trim();
    if (!content || loading) return;
    setMessages((m) => [...m, { role: "user", content }]);
    setInput("");
    setLoading(true);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: content }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${res.status})`);
      setMessages((m) => [...m, { role: "bot", content: data.reply, tools: data.tools_used }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "bot", content: `**Error:** ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-head">
        <span className="eyebrow"><IconChat size={14} /> Assistant</span>
        <h1>Ask Rootly</h1>
        <p className="sub">Free-form questions about your repositories. Each message is independent (no memory between messages yet).</p>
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