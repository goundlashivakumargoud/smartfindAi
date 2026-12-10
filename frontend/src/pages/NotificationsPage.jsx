import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck, Megaphone, Cpu, ShieldCheck, Truck, Mail } from "lucide-react";
import { apiRequest, getStoredToken } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";

const TYPE_META = {
  match: { label: "Potential Match", icon: Cpu, badge: "badge-matched" },
  claim: { label: "Claim Update", icon: ShieldCheck, badge: "badge-claimed" },
  recovery: { label: "Recovery Update", icon: Truck, badge: "badge-recovered" },
  announcement: { label: "Announcement", icon: Megaphone, badge: "badge-open" },
};

export default function NotificationsPage() {
  const { user, refreshNotificationsCount } = useAuth();
  const { t } = useLanguage();
  const [notifications, setNotifications] = useState([]);
  const [emailLogs, setEmailLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterType, setFilterType] = useState("all");

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const data = await apiRequest("/api/notifications");
      setNotifications(data.notifications || []);
      refreshNotificationsCount();
      if (user) {
        const emailRes = await apiRequest("/api/email-logs");
        setEmailLogs(emailRes.email_logs || []);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
    const token = getStoredToken();
    if (!user || !token || typeof EventSource === "undefined") return;

    const es = new EventSource(`/api/notifications/stream?token=${encodeURIComponent(token)}`);
    es.onmessage = () => {
      apiRequest("/api/notifications")
        .then((d) => setNotifications(d.notifications || []))
        .catch(() => {});
    };
    return () => es.close();
  }, [user]);

  const markRead = async (id) => {
    try {
      await apiRequest(`/api/notifications/${id}/read`, { method: "POST" });
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: 1 } : n)));
      refreshNotificationsCount();
    } catch (err) {
      console.error(err);
    }
  };

  const markAllRead = async () => {
    try {
      await apiRequest("/api/notifications/read-all", { method: "POST" });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: 1 })));
      refreshNotificationsCount();
    } catch (err) {
      console.error(err);
    }
  };

  const visible = notifications.filter((n) => filterType === "all" || n.type === filterType);

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title">{t("notifications_title")}</h1>
          <p className="section-subtitle">
            Real-time SSE alerts and email notifications for potential matches, claim reviews, recoveries, and campus notices.
          </p>
        </div>

        {user && (
          <button type="button" className="btn btn-secondary btn-sm" onClick={markAllRead}>
            <CheckCheck size={16} /> Mark All Read
          </button>
        )}
      </div>

      {!user && (
        <div className="alert alert-info">
          <Bell size={18} />
          <span>
            Showing campus-wide announcements.{" "}
            <Link to="/auth" style={{ fontWeight: 700, textDecoration: "underline" }}>Sign in</Link>{" "}
            to receive personal match alerts and email logs.
          </span>
        </div>
      )}

      <div className="tabs-row">
        {[
          ["all", "All Alerts"],
          ["match", "Potential Matches"],
          ["claim", "Claim Status"],
          ["recovery", "Recovery Updates"],
          ["announcement", "Announcements"],
          ...(user ? [["emails", `Email Alerts (${emailLogs.length})`]] : []),
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={`tab-btn ${filterType === key ? "active" : ""}`}
            onClick={() => setFilterType(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {filterType === "emails" ? (
        emailLogs.length === 0 ? (
          <div className="card">No email alerts dispatched for your account yet.</div>
        ) : (
          <div style={{ display: "grid", gap: 12 }}>
            {emailLogs.map((em) => (
              <div className="card" key={em.id}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 6 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
                    <Mail size={16} color="#2563eb" />
                    <span>{em.subject}</span>
                  </div>
                  <span className="badge badge-open">{em.delivery_status}</span>
                </div>
                <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: 6 }}>
                  To: {em.recipient_email} &bull; {em.created_at}
                </div>
                <div style={{ fontSize: "0.9rem", color: "var(--text-secondary)", whiteSpace: "pre-line" }}>
                  {em.body}
                </div>
              </div>
            ))}
          </div>
        )
      ) : loading ? (
        <div className="card">Loading notifications...</div>
      ) : visible.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: "40px 24px" }}>
          <h3 style={{ marginTop: 0 }}>No notifications in this category</h3>
          <p style={{ color: "var(--text-muted)" }}>New alerts will appear here automatically when agents detect activity.</p>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 14 }}>
          {visible.map((notif) => {
            const meta = TYPE_META[notif.type] || TYPE_META.announcement;
            const IconComp = meta.icon;
            const isUnread = notif.is_read === 0 && notif.user_id !== null;

            return (
              <div
                className="card"
                key={notif.id}
                style={{
                  borderLeft: isUnread ? "4px solid var(--primary)" : "1px solid var(--border)",
                  background: isUnread ? "var(--bg-subtle)" : "var(--bg-surface)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
                  <div style={{ display: "flex", gap: 12, alignItems: "flex-start", flex: 1 }}>
                    <div className="stat-icon" style={{ width: 40, height: 40 }}>
                      <IconComp size={19} />
                    </div>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 4 }}>
                        <span className={`badge ${meta.badge}`}>{meta.label}</span>
                        {isUnread && <span className="badge badge-lost">New</span>}
                        <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>{notif.created_at}</span>
                      </div>
                      <h3 style={{ margin: "0 0 4px", fontSize: "1.02rem" }}>{notif.title}</h3>
                      <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
                        {notif.message}
                      </p>
                    </div>
                  </div>

                  <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    {notif.match_id && (
                      <Link to={`/verify/${notif.match_id}`} className="btn btn-primary btn-sm">
                        Review Match
                      </Link>
                    )}
                    {isUnread && user && (
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => markRead(notif.id)}>
                        Mark Read
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
