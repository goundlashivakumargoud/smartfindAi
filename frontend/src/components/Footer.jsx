import { Link } from "react-router-dom";
import { Sparkles, Shield } from "lucide-react";

export default function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-grid">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "10px", color: "#fff", fontWeight: 800, fontSize: "1.1rem" }}>
              <Sparkles size={20} color="#60a5fa" />
              SmartFind AI
            </div>
            <p style={{ margin: 0, fontSize: "0.9rem", maxWidth: "360px", color: "#94a3b8" }}>
              &ldquo;Lost something? Let&apos;s find it together.&rdquo; An intelligent campus lost &amp; found platform powered by collaborative AI agents and human-verified ownership workflows.
            </p>
          </div>

          <div>
            <h4 style={{ margin: "0 0 12px", color: "#fff", fontSize: "0.95rem" }}>Quick Links</h4>
            <div style={{ display: "grid", gap: "8px", fontSize: "0.88rem" }}>
              <Link to="/browse">Browse Lost &amp; Found</Link>
              <Link to="/report-lost">Report Lost Item</Link>
              <Link to="/report-found">Report Found Item</Link>
              <Link to="/matching">AI Matching Dashboard</Link>
            </div>
          </div>

          <div>
            <h4 style={{ margin: "0 0 12px", color: "#fff", fontSize: "0.95rem" }}>Safety &amp; Privacy</h4>
            <div style={{ display: "flex", gap: "8px", alignItems: "flex-start", fontSize: "0.85rem", color: "#94a3b8" }}>
              <Shield size={18} color="#60a5fa" style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>
                Contact details stay hidden from public listings. AI similarity scores assist discovery only and never prove ownership.
              </span>
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <span>&copy; {new Date().getFullYear()} SmartFind AI — Campus Life &amp; Multi-Agent Intelligence</span>
          <span>Built with React, Flask, SQLite &amp; Modular AI Agents</span>
        </div>
      </div>
    </footer>
  );
}
