import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  LayoutDashboard,
  Trash2,
  CheckCircle2,
  XCircle,
  Megaphone,
  Cpu,
  AlertCircle,
  Package,
  ShieldCheck,
  Users,
  FileSearch,
  Activity,
  Download,
  AlertTriangle,
  Play,
} from "lucide-react";
import { apiRequest } from "../api/client";

export default function AdminDashboardPage() {
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [activeTab, setActiveTab] = useState("claims");
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [annTitle, setAnnTitle] = useState("");
  const [annMsg, setAnnMsg] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ovRes, uRes, aRes] = await Promise.all([
        apiRequest("/api/admin/overview"),
        apiRequest("/api/admin/users"),
        apiRequest("/api/admin/audit-logs"),
      ]);
      setOverview(ovRes);
      setUsers(uRes.users || []);
      setAuditLogs(aRes.audit_logs || []);
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleRemoveReport = async (itemType, id) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/admin/items/${itemType}/${id}`, { method: "DELETE" });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleClearSuspicious = async (itemType, id) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/admin/items/${itemType}/${id}/trust`, { method: "POST" });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleReviewMatch = async (matchId, decision) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/matches/${matchId}/review`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleReviewClaim = async (claimId, decision) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/claims/${claimId}/review`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleRecoveryUpdate = async (recoveryId, status) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/recoveries/${recoveryId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleUpdateUser = async (userId, patch) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/admin/users/${userId}`, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleRunTasks = async () => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/admin/tasks/run", {
        method: "POST",
        body: JSON.stringify({ include_reminders: true, days_threshold: 7 }),
      });
      setFeedback({ type: "success", text: res.message });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleDownloadBackup = async () => {
    setFeedback({ type: "", text: "" });
    try {
      const snapshot = await apiRequest("/api/admin/backup");
      const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `smartfind-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setFeedback({ type: "success", text: "Database backup exported safely." });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handlePublishAnnouncement = async (e) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/admin/announcements", {
        method: "POST",
        body: JSON.stringify({ title: annTitle, message: annMsg }),
      });
      setFeedback({ type: "success", text: res.message });
      setAnnTitle("");
      setAnnMsg("");
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  if (loading) {
    return <div className="container page-section"><div className="card">Loading Admin Control Center...</div></div>;
  }

  if (!overview) {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">{feedback.text || "Unable to load admin overview."}</div>
      </div>
    );
  }

  const { stats, system_health, lost_items, found_items, suspicious_items = [], uncertain_matches = [], agent_tasks = [], claims } = overview;

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <LayoutDashboard size={26} color="#2563eb" /> Admin Control Center
          </h1>
          <p className="section-subtitle">
            Manage users, moderate suspicious reports, review uncertain matches, monitor agent tasks, and export backups.
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <Link to="/analytics" className="btn btn-secondary btn-sm">Analytics Charts</Link>
          <button type="button" className="btn btn-primary btn-sm" onClick={handleDownloadBackup}>
            <Download size={14} /> Export Safe Backup
          </button>
        </div>
      </div>

      {feedback.text && (
        <div className={`alert alert-${feedback.type || "info"}`}>
          <AlertCircle size={18} />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* System Health Strip */}
      {system_health && (
        <div className="alert alert-info" style={{ justifyContent: "space-between", flexWrap: "wrap", alignItems: "center" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
            <Activity size={17} /> System Health: {system_health.active_agents} Active Agents
          </div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", fontSize: "0.82rem" }}>
            <span>DB: <strong>{system_health.database_dialect?.toUpperCase()}</strong></span>
            <span>Vision: <strong>{system_health.gemini_vision_enabled ? "Gemini Vision" : "Local Pillow"}</strong></span>
            <span>SMTP: <strong>{system_health.smtp_configured ? "Configured" : "Local Log Mode"}</strong></span>
            <span>Rate Limit: <strong>{system_health.rate_limit_enabled ? "On" : "Off"}</strong></span>
          </div>
        </div>
      )}

      {/* Admin Stats */}
      <div className="stats-grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", marginBottom: 24 }}>
        <div className="stat-card">
          <div className="stat-icon"><Package size={21} /></div>
          <div>
            <div className="stat-value">{stats.total_lost}</div>
            <div className="stat-label">Lost Reports</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><CheckCircle2 size={21} /></div>
          <div>
            <div className="stat-value">{stats.total_found}</div>
            <div className="stat-label">Found Reports</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><Cpu size={21} /></div>
          <div>
            <div className="stat-value">{stats.potential_matches}</div>
            <div className="stat-label">AI Matches ({uncertain_matches.length} uncertain)</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><ShieldCheck size={21} /></div>
          <div>
            <div className="stat-value">{stats.pending_claims}</div>
            <div className="stat-label">Pending Claims</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><AlertTriangle size={21} /></div>
          <div>
            <div className="stat-value">{suspicious_items.length}</div>
            <div className="stat-label">Suspicious Reports</div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="tabs-row">
        {[
          ["claims", `Claims (${claims.length})`],
          ["uncertain", `Uncertain Matches (${uncertain_matches.length})`],
          ["suspicious", `Suspicious (${suspicious_items.length})`],
          ["lost", `Lost (${lost_items.length})`],
          ["found", `Found (${found_items.length})`],
          ["users", `Users (${users.length})`],
          ["tasks", `Agent Tasks (${agent_tasks.length})`],
          ["audit", `Audit Logs (${auditLogs.length})`],
          ["announce", "Announcements"],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={`tab-btn ${activeTab === key ? "active" : ""}`}
            onClick={() => setActiveTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Claims */}
      {activeTab === "claims" && (
        <div>
          {claims.length === 0 ? (
            <div className="card">No ownership claims submitted yet.</div>
          ) : (
            claims.map((claim) => (
              <div className="card" key={claim.id} style={{ marginBottom: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
                  <div>
                    <strong>Claim #{claim.id}</strong> &mdash; {claim.claimant_name} claiming{" "}
                    <strong>{claim.found_item?.item_name}</strong>
                  </div>
                  <span className={`badge badge-${claim.status}`}>{claim.status}</span>
                </div>

                <div style={{ display: "grid", gap: 6, marginBottom: 12 }}>
                  {claim.answers.map((qa, idx) => (
                    <div key={idx} style={{ background: "var(--bg-page)", padding: "8px 12px", borderRadius: "var(--radius-sm)", fontSize: "0.88rem" }}>
                      <strong>{qa.question}</strong>: {qa.answer || <em>Empty</em>}
                    </div>
                  ))}
                </div>

                <div className="alert alert-info" style={{ marginBottom: 12, fontSize: "0.85rem" }}>
                  {claim.ai_review_notes}
                </div>

                <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                  {claim.status === "pending" && (
                    <>
                      <button type="button" className="btn btn-success btn-sm" onClick={() => handleReviewClaim(claim.id, "approved")}>
                        <CheckCircle2 size={15} /> Approve Claim
                      </button>
                      <button type="button" className="btn btn-danger btn-sm" onClick={() => handleReviewClaim(claim.id, "rejected")}>
                        <XCircle size={15} /> Reject Claim
                      </button>
                    </>
                  )}
                  {claim.recovery && claim.recovery.status !== "completed" && (
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => handleRecoveryUpdate(claim.recovery.id, "completed")}>
                      Mark Returned &amp; Completed
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Uncertain Matches Review */}
      {activeTab === "uncertain" && (
        <div>
          {uncertain_matches.length === 0 ? (
            <div className="card">No uncertain/borderline matches awaiting review right now.</div>
          ) : (
            uncertain_matches.map((m) => (
              <div className="card" key={m.id} style={{ marginBottom: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
                  <strong>Match #{m.id}: {m.lost_item.item_name} &harr; {m.found_item.item_name}</strong>
                  <span className="badge badge-pending">{m.confidence_score}% Confidence</span>
                </div>
                <ul className="reasons-list" style={{ marginBottom: 12 }}>
                  {m.reasons.map((r, i) => <li key={i}>{r}</li>)}
                </ul>
                <div style={{ display: "flex", gap: 8 }}>
                  <button type="button" className="btn btn-success btn-sm" onClick={() => handleReviewMatch(m.id, "confirmed")}>
                    <CheckCircle2 size={14} /> Confirm Candidate
                  </button>
                  <button type="button" className="btn btn-danger btn-sm" onClick={() => handleReviewMatch(m.id, "dismissed")}>
                    <XCircle size={14} /> Dismiss Match
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Suspicious Reports */}
      {activeTab === "suspicious" && (
        <div>
          {suspicious_items.length === 0 ? (
            <div className="card">No suspicious or spam-flagged reports detected!</div>
          ) : (
            suspicious_items.map((item) => (
              <div className="card" key={`${item.item_type}-${item.id}`} style={{ marginBottom: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <strong>[{item.item_type.toUpperCase()}] #{item.id}: {item.item_name}</strong>
                  <span className="badge badge-rejected">Trust Score: {item.trust_score}</span>
                </div>
                <p style={{ fontSize: "0.9rem", color: "var(--text-secondary)" }}>{item.description}</p>
                <div style={{ fontSize: "0.84rem", color: "var(--danger-text)", marginBottom: 10 }}>
                  Flags: {(item.spam_flags || []).join(", ")}
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button type="button" className="btn btn-success btn-sm" onClick={() => handleClearSuspicious(item.item_type, item.id)}>
                    Mark Trusted
                  </button>
                  <button type="button" className="btn btn-danger btn-sm" onClick={() => handleRemoveReport(item.item_type, item.id)}>
                    <Trash2 size={14} /> Remove Report
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Lost & Found Management */}
      {(activeTab === "lost" || activeTab === "found") && (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Item Name</th>
                <th>Category</th>
                <th>Location &amp; Date</th>
                <th>Trust</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {(activeTab === "lost" ? lost_items : found_items).map((item) => (
                <tr key={item.id}>
                  <td>#{item.id}</td>
                  <td><strong>{item.item_name}</strong></td>
                  <td>{item.category}</td>
                  <td>{item.location} ({item.date})</td>
                  <td>{item.trust_score ?? 100}%</td>
                  <td><span className={`badge badge-${item.status}`}>{item.status}</span></td>
                  <td>
                    <button type="button" className="btn btn-danger btn-sm" onClick={() => handleRemoveReport(activeTab, item.id)}>
                      <Trash2 size={14} /> Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Users & RBAC */}
      {activeTab === "users" && (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Verified</th>
                <th>Role</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>#{u.id}</td>
                  <td><strong>{u.name}</strong></td>
                  <td>{u.email}</td>
                  <td>{u.is_verified ? <span className="badge badge-recovered">Verified</span> : <span className="badge badge-pending">Pending</span>}</td>
                  <td>
                    <select
                      className="form-control"
                      style={{ padding: "5px 8px", fontSize: "0.84rem" }}
                      value={u.role}
                      onChange={(e) => handleUpdateUser(u.id, { role: e.target.value })}
                    >
                      <option value="student">student</option>
                      <option value="staff">staff</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td>
                    <button
                      type="button"
                      className={`btn btn-sm ${u.is_active ? "btn-secondary" : "btn-success"}`}
                      onClick={() => handleUpdateUser(u.id, { is_active: !u.is_active })}
                    >
                      {u.is_active ? "Active (Disable)" : "Disabled (Enable)"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Agent Tasks */}
      {activeTab === "tasks" && (
        <div>
          <div style={{ marginBottom: 14 }}>
            <button type="button" className="btn btn-primary btn-sm" onClick={handleRunTasks}>
              <Play size={14} /> Run Pending Tasks &amp; Unclaimed Reminders
            </button>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Task Type</th>
                  <th>Status</th>
                  <th>Attempts</th>
                  <th>Result / Error</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {agent_tasks.map((tk) => (
                  <tr key={tk.id}>
                    <td>#{tk.id}</td>
                    <td><strong>{tk.task_type}</strong></td>
                    <td><span className={`badge badge-${tk.status}`}>{tk.status}</span></td>
                    <td>{tk.attempts}/{tk.max_attempts}</td>
                    <td style={{ fontSize: "0.82rem" }}>{tk.last_error || tk.result_json}</td>
                    <td>{tk.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Audit Logs */}
      {activeTab === "audit" && (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Action</th>
                <th>Actor</th>
                <th>Target</th>
                <th>IP</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td>#{log.id}</td>
                  <td><strong><FileSearch size={13} style={{ verticalAlign: "middle", marginRight: 4 }} />{log.action}</strong></td>
                  <td>{log.actor_email || "System / Guest"}</td>
                  <td>{log.target_type} {log.target_id && `#${log.target_id}`}</td>
                  <td>{log.ip_address || "-"}</td>
                  <td>{log.created_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Announcements */}
      {activeTab === "announce" && (
        <div className="card" style={{ maxWidth: 640 }}>
          <h2 style={{ marginTop: 0, fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
            <Megaphone size={19} color="#2563eb" /> Publish Campus-Wide Announcement
          </h2>
          <form onSubmit={handlePublishAnnouncement}>
            <div className="form-group">
              <label className="form-label" htmlFor="ann-title">Title</label>
              <input
                id="ann-title"
                type="text"
                className="form-control"
                placeholder="e.g. Lost & Found Desk Extended Hours During Finals"
                value={annTitle}
                onChange={(e) => setAnnTitle(e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ann-msg">Message</label>
              <textarea
                id="ann-msg"
                className="form-control"
                placeholder="Share important pickup schedules or campus notices..."
                value={annMsg}
                onChange={(e) => setAnnMsg(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary">Publish Announcement</button>
          </form>
        </div>
      )}
    </div>
  );
}
