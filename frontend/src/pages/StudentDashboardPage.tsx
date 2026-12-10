import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  User as UserIcon,
  CheckCircle2,
  MailCheck,
  Package,
  ShieldCheck,
  QrCode,
  AlertCircle,
  ArrowRight,
} from "lucide-react";
import { apiRequest, getStoredToken } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { LostFoundItem, OwnershipClaim } from "../types/smartfind";

const STATUS_STEPS = ["open", "matched", "recovered"];

export default function StudentDashboardPage() {
  const { user, refreshUser } = useAuth();

  const [myItems, setMyItems] = useState<LostFoundItem[]>([]);
  const [claims, setClaims] = useState<OwnershipClaim[]>([]);
  const [prefs, setPrefs] = useState({ in_app_enabled: true, email_enabled: true, reminder_enabled: true });
  const [verifyCode, setVerifyCode] = useState("");
  const [devCodeHint, setDevCodeHint] = useState("");
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [loading, setLoading] = useState(true);

  const token = getStoredToken();

  const loadDashboard = async () => {
    if (!user) return;
    setLoading(true);
    try {
      const [itemsRes, claimsRes, prefsRes] = await Promise.all([
        apiRequest("/api/items"),
        apiRequest("/api/claims"),
        apiRequest("/api/notifications/preferences"),
      ]);
      const owned = (itemsRes.items || []).filter((i: LostFoundItem) => i.user_id === user.id);
      setMyItems(owned);
      setClaims(claimsRes.claims || []);
      if (prefsRes.preferences) {
        setPrefs(prefsRes.preferences);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [user]);

  const handleSendVerification = async () => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/auth/send-verification", { method: "POST" });
      if (res.dev_verification_code) {
        setDevCodeHint(res.dev_verification_code);
      }
      setFeedback({ type: "success", text: res.message });
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Failed to send code." });
    }
  };

  const handleVerifyEmail = async (e: FormEvent) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ code: verifyCode }),
      });
      setFeedback({ type: "success", text: res.message });
      setVerifyCode("");
      setDevCodeHint("");
      if (refreshUser) await refreshUser();
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Verification failed." });
    }
  };

  const handleTogglePref = async (key: "in_app_enabled" | "email_enabled" | "reminder_enabled") => {
    const next = { ...prefs, [key]: !prefs[key] };
    setPrefs(next);
    try {
      const res = await apiRequest("/api/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify(next),
      });
      setFeedback({ type: "success", text: res.message });
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Failed to save preference." });
    }
  };

  const handleExportPrivacy = async () => {
    try {
      const data = await apiRequest("/api/privacy/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "my-smartfind-data.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Export failed." });
    }
  };

  if (!user) return null;

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <UserIcon size={26} color="#2563eb" /> Student Dashboard
          </h1>
          <p className="section-subtitle">
            Track your lost &amp; found report statuses, verify your college email, and manage ownership recovery QR passes.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <Link to="/report-lost" className="btn btn-primary btn-sm">Report Lost Item</Link>
          <Link to="/report-found" className="btn btn-secondary btn-sm">Report Found Item</Link>
        </div>
      </div>

      {feedback.text && (
        <div className={`alert alert-${feedback.type || "info"}`}>
          <AlertCircle size={18} />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Profile & College Email Verification */}
      <div className="card" style={{ marginBottom: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h2 style={{ margin: "0 0 4px", fontSize: "1.15rem" }}>{user.name}</h2>
            <div style={{ fontSize: "0.9rem", color: "var(--text-secondary)" }}>
              {user.email} &bull; Role: <strong style={{ textTransform: "capitalize" }}>{user.role}</strong>
            </div>
          </div>
          {user.is_verified ? (
            <span className="badge badge-recovered" style={{ padding: "7px 14px" }}>
              <MailCheck size={14} /> College Email Verified
            </span>
          ) : (
            <span className="badge badge-pending" style={{ padding: "7px 14px" }}>
              Email Verification Pending
            </span>
          )}
        </div>

        {!user.is_verified && (
          <form onSubmit={handleVerifyEmail} style={{ marginTop: 16, paddingTop: 16, borderTop: "1px solid var(--border)" }}>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <input
                type="text"
                className="form-control"
                style={{ maxWidth: 220 }}
                placeholder="6-digit verification code"
                value={verifyCode}
                onChange={(e) => setVerifyCode(e.target.value)}
                required
              />
              <button type="submit" className="btn btn-primary btn-sm">Verify Email</button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={handleSendVerification}>
                Send / Resend Code
              </button>
            </div>
            {devCodeHint && (
              <div style={{ marginTop: 8, fontSize: "0.84rem", color: "var(--primary-dark)" }}>
                Local Dev Verification Code (SMTP not configured): <strong>{devCodeHint}</strong>
              </div>
            )}
          </form>
        )}
      </div>

      {/* Notification Preferences & Privacy Export */}
      <div className="card" style={{ marginBottom: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h2 style={{ margin: "0 0 6px", fontSize: "1.1rem" }}>Notification Preferences &amp; Privacy</h2>
            <div style={{ display: "flex", gap: 16, flexWrap: "wrap", fontSize: "0.88rem" }}>
              <label style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <input type="checkbox" checked={prefs.in_app_enabled} onChange={() => handleTogglePref("in_app_enabled")} />
                In-App Alerts
              </label>
              <label style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <input type="checkbox" checked={prefs.email_enabled} onChange={() => handleTogglePref("email_enabled")} />
                Email Alerts
              </label>
              <label style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <input type="checkbox" checked={prefs.reminder_enabled} onChange={() => handleTogglePref("reminder_enabled")} />
                Unclaimed Reminders
              </label>
            </div>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleExportPrivacy}>
            Download My Data (Privacy Export)
          </button>
        </div>
      </div>

      {/* My Reported Items with Status Tracking Timeline */}
      <div style={{ marginBottom: 28 }}>
        <h2 className="section-title" style={{ fontSize: "1.3rem", marginBottom: 14 }}>
          My Reported Items &amp; Status Tracking ({myItems.length})
        </h2>

        {loading ? (
          <div className="card">Loading your reports...</div>
        ) : myItems.length === 0 ? (
          <div className="card">You haven&apos;t submitted any lost or found reports yet.</div>
        ) : (
          <div style={{ display: "grid", gap: 14 }}>
            {myItems.map((item) => {
              const activeIdx = Math.max(0, STATUS_STEPS.indexOf(item.status));
              return (
                <div className="card" key={`${item.item_type}-${item.id}`}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <Package size={20} color="#2563eb" />
                      <div>
                        <div style={{ fontWeight: 700 }}>{item.item_name}</div>
                        <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                          {item.location} &bull; {item.date}
                        </div>
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <span className={`badge ${item.item_type === "lost" ? "badge-lost" : "badge-found"}`}>
                        {item.item_type}
                      </span>
                      <Link to={`/items/${item.item_type}/${item.id}`} className="btn btn-secondary btn-sm">
                        Details <ArrowRight size={13} />
                      </Link>
                    </div>
                  </div>

                  {/* Status Progress Bar */}
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
                    {STATUS_STEPS.map((step, idx) => {
                      const reached = idx <= activeIdx;
                      return (
                        <div
                          key={step}
                          style={{
                            padding: "8px 10px",
                            borderRadius: "var(--radius-sm)",
                            background: reached ? "var(--primary-light)" : "var(--bg-page)",
                            color: reached ? "var(--primary-dark)" : "var(--text-muted)",
                            fontSize: "0.8rem",
                            fontWeight: reached ? 700 : 500,
                            display: "flex",
                            alignItems: "center",
                            gap: 6,
                          }}
                        >
                          <CheckCircle2 size={14} />
                          <span style={{ textTransform: "capitalize" }}>{step}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Claims & QR Passes */}
      <div>
        <h2 className="section-title" style={{ fontSize: "1.3rem", marginBottom: 14 }}>
          My Ownership Claims &amp; QR Recovery Passes ({claims.length})
        </h2>

        {claims.length === 0 ? (
          <div className="card">
            No ownership claims yet. Visit the <Link to="/matching" style={{ color: "var(--primary)", fontWeight: 700 }}>AI Matching Dashboard</Link> to inspect candidate matches.
          </div>
        ) : (
          <div style={{ display: "grid", gap: 14 }}>
            {claims.map((claim) => (
              <div className="card" key={claim.id}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <ShieldCheck size={19} color="#2563eb" />
                    <strong>Claim #{claim.id}: {claim.found_item?.item_name}</strong>
                  </div>
                  <span className={`badge badge-${claim.status}`}>{claim.status}</span>
                </div>

                {claim.recovery && (
                  <div className="qr-recovery-box">
                    <img
                      src={`/api/recoveries/${claim.recovery.id}/qr?token=${encodeURIComponent(token)}`}
                      alt={`QR Code ${claim.recovery.recovery_code}`}
                      className="qr-img"
                    />
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, marginBottom: 4 }}>
                        <QrCode size={16} color="#2563eb" />
                        Recovery Code: {claim.recovery.recovery_code}
                      </div>
                      <div style={{ fontSize: "0.88rem", color: "var(--text-secondary)", marginBottom: 6 }}>
                        Status: <strong>{claim.recovery.status.replace("_", " ").toUpperCase()}</strong> &bull; {claim.recovery.handover_notes}
                      </div>
                      <a
                        href={`/api/recoveries/${claim.recovery.id}/qr?token=${encodeURIComponent(token)}`}
                        download={`${claim.recovery.recovery_code || "recovery-qr"}.png`}
                        className="btn btn-secondary btn-sm"
                      >
                        Download Pickup QR Code
                      </a>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
