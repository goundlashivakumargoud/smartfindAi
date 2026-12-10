import { useEffect, useState } from "react";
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
} from "lucide-react";
import { apiRequest } from "../api/client";

export default function AdminDashboardPage() {
  const [overview, setOverview] = useState(null);
  const [activeTab, setActiveTab] = useState("claims");
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [annTitle, setAnnTitle] = useState("");
  const [annMsg, setAnnMsg] = useState("");

  const loadOverview = async () => {
    setLoading(true);
    try {
      const data = await apiRequest("/api/admin/overview");
      setOverview(data);
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  const handleRemoveReport = async (itemType, id) => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/admin/items/${itemType}/${id}`, { method: "DELETE" });
      setFeedback({ type: "success", text: res.message });
      await loadOverview();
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
      await loadOverview();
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
      await loadOverview();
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
    return <div className="container page-section"><div className="card">Loading Admin Dashboard...</div></div>;
  }

  if (!overview) {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">{feedback.text || "Unable to load admin overview."}</div>
      </div>
    );
  }

  const { stats, lost_items, found_items, claims } = overview;

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <LayoutDashboard size={26} color="#2563eb" /> Administrator Dashboard
          </h1>
          <p className="section-subtitle">
            Monitor campus lost &amp; found metrics, moderate inappropriate reports, review claims, and publish announcements.
          </p>
        </div>

        <span className="badge badge-matched" style={{ padding: "8px 14px", fontSize: "0.8rem" }}>
          <Cpu size={14} />
          {stats.gemini_vision_enabled ? "Gemini Vision Active" : "Local Vision Fallback Active"}
        </span>
      </div>

      {feedback.text && (
        <div className={`alert alert-${feedback.type || "info"}`}>
          <AlertCircle size={18} />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Admin Stats */}
      <div className="stats-grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", marginBottom: 28 }}>
        <div className="stat-card">
          <div className="stat-icon"><Package size={21} /></div>
          <div>
            <div className="stat-value">{stats.total_lost}</div>
            <div className="stat-label">Total Lost Items</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><CheckCircle2 size={21} /></div>
          <div>
            <div className="stat-value">{stats.total_found}</div>
            <div className="stat-label">Total Found Items</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><Cpu size={21} /></div>
          <div>
            <div className="stat-value">{stats.potential_matches}</div>
            <div className="stat-label">Potential Matches</div>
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
          <div className="stat-icon"><CheckCircle2 size={21} /></div>
          <div>
            <div className="stat-value">{stats.returned_items}</div>
            <div className="stat-label">Successfully Returned</div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="tabs-row">
        <button
          type="button"
          className={`tab-btn ${activeTab === "claims" ? "active" : ""}`}
          onClick={() => setActiveTab("claims")}
        >
          Review Claims ({claims.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "lost" ? "active" : ""}`}
          onClick={() => setActiveTab("lost")}
        >
          Manage Lost Reports ({lost_items.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "found" ? "active" : ""}`}
          onClick={() => setActiveTab("found")}
        >
          Manage Found Reports ({found_items.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "announce" ? "active" : ""}`}
          onClick={() => setActiveTab("announce")}
        >
          Campus Announcements
        </button>
      </div>

      {/* Tab 1: Review Claims */}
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
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        onClick={() => handleReviewClaim(claim.id, "approved")}
                      >
                        <CheckCircle2 size={15} /> Approve Claim
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={() => handleReviewClaim(claim.id, "rejected")}
                      >
                        <XCircle size={15} /> Reject Claim
                      </button>
                    </>
                  )}
                  {claim.recovery && claim.recovery.status !== "completed" && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => handleRecoveryUpdate(claim.recovery.id, "completed")}
                    >
                      Mark Returned &amp; Completed
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Tab 2: Manage Lost Reports */}
      {activeTab === "lost" && (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Item Name</th>
                <th>Category</th>
                <th>Location &amp; Date</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {lost_items.map((item) => (
                <tr key={item.id}>
                  <td>#{item.id}</td>
                  <td><strong>{item.item_name}</strong></td>
                  <td>{item.category}</td>
                  <td>{item.location} ({item.date})</td>
                  <td><span className={`badge badge-${item.status}`}>{item.status}</span></td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleRemoveReport("lost", item.id)}
                    >
                      <Trash2 size={14} /> Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Tab 3: Manage Found Reports */}
      {activeTab === "found" && (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Item Name</th>
                <th>Category</th>
                <th>Location &amp; Date</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {found_items.map((item) => (
                <tr key={item.id}>
                  <td>#{item.id}</td>
                  <td><strong>{item.item_name}</strong></td>
                  <td>{item.category}</td>
                  <td>{item.location} ({item.date})</td>
                  <td><span className={`badge badge-${item.status}`}>{item.status}</span></td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => handleRemoveReport("found", item.id)}
                    >
                      <Trash2 size={14} /> Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Tab 4: Publish Announcement */}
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
            <button type="submit" className="btn btn-primary">
              Publish Announcement
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
