import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { MessageSquare, Send, X, Sparkles, ArrowRight, Mic } from "lucide-react";
import { apiRequest } from "../api/client";
import { useLanguage } from "../context/LanguageContext";
import { useVoiceInput } from "../hooks/useVoiceInput";
import type { ChatbotResponse } from "../types/smartfind";

interface ChatMessage {
  sender: "bot" | "user";
  text: string;
  items?: ChatbotResponse["items"];
  action?: ChatbotResponse["suggested_action"];
}

export default function ChatbotWidget() {
  const { language, t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      sender: "bot",
      text: "Hi! I'm SmartFind AI Assistant. Ask me to search lost/found items or guide you to report an item!",
    },
  ]);

  const { supported: voiceSupported, listening, startListening } = useVoiceInput(language, (transcript) => {
    setInput(transcript);
  });

  const sendMessage = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed || sending) return;

    setMessages((prev) => [...prev, { sender: "user", text: trimmed }]);
    setInput("");
    setSending(true);
    try {
      const res: ChatbotResponse = await apiRequest("/api/chatbot", {
        method: "POST",
        body: JSON.stringify({ message: trimmed, language }),
      });
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: res.reply,
          items: res.items,
          action: res.suggested_action,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: "Sorry, I couldn't reach the SmartFind AI server right now." },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  return (
    <>
      <button
        type="button"
        className="chatbot-fab"
        aria-label={t("chatbot_title")}
        onClick={() => setOpen((prev) => !prev)}
      >
        {open ? <X size={19} /> : <MessageSquare size={19} />}
        <span>{open ? "Close AI" : "AI Assistant"}</span>
      </button>

      {open && (
        <section className="chatbot-panel" aria-label={t("chatbot_title")}>
          <div className="chatbot-header">
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, fontSize: "0.95rem" }}>
              <Sparkles size={17} />
              <span>{t("chatbot_title")}</span>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              style={{ background: "transparent", border: "none", color: "#fff", cursor: "pointer" }}
              aria-label="Close Chatbot"
            >
              <X size={18} />
            </button>
          </div>

          <div className="chatbot-messages">
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 4 }}>
              {["Find blue headphones", "I lost my water bottle", "How does verification work?"].map((q) => (
                <button
                  key={q}
                  type="button"
                  className="btn btn-secondary btn-sm"
                  style={{ fontSize: "0.74rem", padding: "4px 9px" }}
                  onClick={() => sendMessage(q)}
                >
                  {q}
                </button>
              ))}
            </div>

            {messages.map((m, idx) => (
              <div key={idx} className={`chat-bubble ${m.sender}`}>
                <div>{m.text}</div>
                {m.items && m.items.length > 0 && (
                  <div style={{ display: "grid", gap: 6, marginTop: 8 }}>
                    {m.items.map((it) => (
                      <Link
                        key={`${it.item_type}-${it.id}`}
                        to={`/items/${it.item_type}/${it.id}`}
                        onClick={() => setOpen(false)}
                        style={{
                          display: "block",
                          padding: "7px 9px",
                          borderRadius: 8,
                          background: "var(--bg-surface)",
                          border: "1px solid var(--border-blue)",
                          fontSize: "0.78rem",
                        }}
                      >
                        <strong style={{ color: "var(--primary-dark)" }}>
                          [{it.item_type.toUpperCase()}] {it.item_name}
                        </strong>
                        <div style={{ color: "var(--text-muted)" }}>
                          {it.location} &bull; {it.date}
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
                {m.action && (
                  <div style={{ marginTop: 8 }}>
                    <Link
                      to={m.action.path}
                      onClick={() => setOpen(false)}
                      className="btn btn-primary btn-sm"
                      style={{ fontSize: "0.76rem", padding: "5px 10px" }}
                    >
                      {m.action.label} <ArrowRight size={13} />
                    </Link>
                  </div>
                )}
              </div>
            ))}
          </div>

          <form className="chatbot-input-row" onSubmit={handleSubmit}>
            <input
              type="text"
              className="form-control"
              style={{ padding: "8px 10px", fontSize: "0.86rem" }}
              placeholder={t("chatbot_placeholder")}
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            {voiceSupported && (
              <button
                type="button"
                className="icon-btn"
                onClick={startListening}
                title="Speak to AI Assistant"
                style={listening ? { borderColor: "#ef4444", color: "#ef4444" } : undefined}
              >
                <Mic size={16} />
              </button>
            )}
            <button type="submit" className="btn btn-primary btn-sm" disabled={sending}>
              <Send size={15} />
            </button>
          </form>
        </section>
      )}
    </>
  );
}
