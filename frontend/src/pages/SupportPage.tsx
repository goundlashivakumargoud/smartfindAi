import { FormEvent, useEffect, useState } from "react";
import { HelpCircle, Send, CheckCircle2, AlertCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";

interface SupportTicket {
  id: number;
  name: string;
  email: string;
  topic: string;
  message: string;
  status: string;
  created_at: string;
}

export default function SupportPage() {
  const { user } = useAuth();
  const [name, setName] = useState(user?.name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [topic, setTopic] = useState("Lost Item Assistance");
  const [message, setMessage] = useState("");
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [submitting, setSubmitting] = useState(false);

  const loadTickets = async () => {
    if (!user) return;
    try {
      const res = await apiRequest("/api/support");
      setTickets(res.tickets || []);
    } catch {
      // ignore if guest
    }
  };

  useEffect(() => {
    loadTickets();
  }, [user]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    setSubmitting(true);
    try {
      const res = await apiRequest("/api/support", {
        method: "POST",
        body: JSON.stringify({ name, email, topic, message }),
      });
      setFeedback({ type: "success", text: res.message });
      setMessage("");
      await loadTickets();
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Failed to submit feedback." });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <HelpCircle size={26} color="#2563eb" /> Feedback &amp; Campus Support Center
          </h1>
          <p className="section-subtitle">
            Need help with a claim, campus desk hours, or reporting feedback? Send a request directly to the SmartFind AI team.
          </p>
        </div>
      </div>

      <div className="analytics-grid">
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.15rem" }}>Submit Support Request or Feedback</h2>
          {feedback.text && (
            <div className={`alert alert-${feedback.type || "info"}`}>
              {feedback.type === "success" ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}
              <span>{feedback.text}</span>
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="sup-name">Your Name</label>
              <input id="sup-name" className="form-control" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="sup-email">Campus Email</label>
              <input id="sup-email" type="email" className="form-control" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="sup-topic">Topic</label>
              <select id="sup-topic" className="form-control" value={topic} onChange={(e) => setTopic(e.target.value)}>
                <option value="Lost Item Assistance">Lost Item Assistance</option>
                <option value="Ownership Verification Help">Ownership Verification Help</option>
                <option value="Campus Desk Pickup">Campus Desk Pickup</option>
                <option value="Platform Feedback">Platform Feedback</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="sup-msg">Message</label>
              <textarea
                id="sup-msg"
                className="form-control"
                placeholder="Describe your question or suggestion..."
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              <Send size={15} /> {submitting ? "Sending..." : "Send Support Request"}
            </button>
          </form>
        </div>

        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.15rem" }}>Privacy &amp; Verification FAQ</h2>
          <div style={{ display: "grid", gap: 14, fontSize: "0.92rem", color: "var(--text-secondary)" }}>
            <div>
              <strong style={{ color: "var(--text-main)" }}>Are AI match scores proof of ownership?</strong>
              <p style={{ margin: "4px 0 0" }}>
                No. AI confidence scores are strictly suggestions to help you discover possible matches. An authorized finder or campus desk staff/admin must approve private verification answers before handover.
              </p>
            </div>
            <div>
              <strong style={{ color: "var(--text-main)" }}>Who can see my email or phone number?</strong>
              <p style={{ margin: "4px 0 0" }}>
                Nobody on public listings. Your contact details stay hidden and are shared only with authorized coordinators after a claim is approved.
              </p>
            </div>
            <div>
              <strong style={{ color: "var(--text-main)" }}>Where is the campus pickup desk?</strong>
              <p style={{ margin: "4px 0 0" }}>
                Student Union Ground Floor Desk (Mon–Sat, 9:00 AM – 6:00 PM). Bring your college ID and your approved Recovery QR Code.
              </p>
            </div>
          </div>

          {tickets.length > 0 && (
            <div style={{ marginTop: 20, paddingTop: 16, borderTop: "1px solid var(--border)" }}>
              <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Your Recent Support Tickets</h3>
              <div style={{ display: "grid", gap: 8 }}>
                {tickets.map((tk) => (
                  <div key={tk.id} style={{ padding: "8px 12px", borderRadius: 8, background: "var(--bg-page)", fontSize: "0.85rem" }}>
                    <strong>#{tk.id} {tk.topic}</strong> <span className="badge badge-open">{tk.status}</span>
                    <div style={{ color: "var(--text-muted)", marginTop: 3 }}>{tk.message}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
