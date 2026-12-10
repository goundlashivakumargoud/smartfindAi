import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ShieldCheck, Lock, CheckCircle2, XCircle, AlertCircle, Truck, QrCode } from "lucide-react";
import { apiRequest, getStoredToken } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";

export default function VerificationPage() {
  const { matchId } = useParams();
  const { user, refreshNotificationsCount } = useAuth();
  const { t } = useLanguage();

  const [matches, setMatches] = useState([]);
  const [selectedMatchId, setSelectedMatchId] = useState(matchId ? Number(matchId) : "");
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [privacyNotice, setPrivacyNotice] = useState("");
  const [claims, setClaims] = useState([]);
  const [qrInput, setQrInput] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const token = getStoredToken();

  const loadMatchesAndClaims = async () => {
    try {
      const mRes = await apiRequest("/api/matches");
      setMatches(mRes.matches || []);
      if (user) {
        const cRes = await apiRequest("/api/claims");
        setClaims(cRes.claims || []);
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadMatchesAndClaims();
  }, [user]);

  useEffect(() => {
    if (matchId) {
      setSelectedMatchId(Number(matchId));
    }
  }, [matchId]);

  useEffect(() => {
    const loadQuestions = async () => {
      if (!selectedMatchId) {
        setQuestions([]);
        return;
      }
      try {
        const data = await apiRequest(`/api/matches/${selectedMatchId}/questions`);
        setQuestions(data.questions || []);
        setPrivacyNotice(data.privacy_notice || "");
        setAnswers({});
      } catch (err) {
        setFeedback({ type: "danger", text: err.message });
      }
    };
    loadQuestions();
  }, [selectedMatchId]);

  const handleClaimSubmit = async (e) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    if (!user) {
      setFeedback({ type: "warning", text: "Please log in first to submit an ownership verification claim." });
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        match_id: Number(selectedMatchId),
        answers: questions.map((q) => ({
          id: q.id,
          question: q.question,
          answer: answers[q.id] || "",
        })),
      };
      const res = await apiRequest("/api/claims", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setFeedback({
        type: "success",
        text: res.sensitive_redacted
          ? `${res.message} Sensitive number/PIN patterns were automatically redacted for your protection.`
          : res.message,
      });
      setAnswers({});
      refreshNotificationsCount();
      await loadMatchesAndClaims();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    } finally {
      setSubmitting(false);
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
      refreshNotificationsCount();
      await loadMatchesAndClaims();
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
      refreshNotificationsCount();
      await loadMatchesAndClaims();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  const handleVerifyQr = async (e) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/recoveries/verify-qr", {
        method: "POST",
        body: JSON.stringify({ recovery_code: qrInput }),
      });
      setFeedback({ type: "success", text: res.message });
      setQrInput("");
      refreshNotificationsCount();
      await loadMatchesAndClaims();
    } catch (err) {
      setFeedback({ type: "danger", text: err.message });
    }
  };

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title">{t("verify_title")}</h1>
          <p className="section-subtitle">
            Answer private item questions to verify ownership. Approved claims issue a pickup QR code for safe handover.
          </p>
        </div>
      </div>

      {feedback.text && (
        <div className={`alert alert-${feedback.type || "info"}`}>
          <AlertCircle size={18} />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Claim Submission Card */}
      <div className="card" style={{ marginBottom: 28 }}>
        <h2 style={{ marginTop: 0, fontSize: "1.2rem", display: "flex", alignItems: "center", gap: 8 }}>
          <ShieldCheck size={20} color="#2563eb" /> Submit Private Verification Claim
        </h2>

        {!user && (
          <div className="alert alert-info">
            <Lock size={18} />
            <span>
              Please <Link to="/auth" style={{ fontWeight: 700, textDecoration: "underline" }}>sign in</Link> to submit an ownership claim or review claims for items you found.
            </span>
          </div>
        )}

        <div className="form-group">
          <label className="form-label" htmlFor="match-select">Select Potential Match to Claim</label>
          <select
            id="match-select"
            className="form-control"
            value={selectedMatchId}
            onChange={(e) => setSelectedMatchId(e.target.value)}
          >
            <option value="">-- Choose a matched lost/found pair --</option>
            {matches.map((m) => (
              <option key={m.id} value={m.id}>
                Match #{m.id}: {m.lost_item.item_name} &harr; {m.found_item.item_name} ({m.confidence_score}%)
              </option>
            ))}
          </select>
        </div>

        {questions.length > 0 && (
          <form onSubmit={handleClaimSubmit}>
            <div className="alert alert-warning">
              <Lock size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>
                {privacyNotice || "Never enter passwords, PINs, or sensitive identification numbers."}
              </span>
            </div>

            {questions.map((q, index) => (
              <div className="form-group" key={q.id}>
                <label className="form-label" htmlFor={`vq-${q.id}`}>
                  {index + 1}. {q.question}
                </label>
                <textarea
                  id={`vq-${q.id}`}
                  className="form-control"
                  style={{ minHeight: 74 }}
                  placeholder="Enter specific private details known only to the owner..."
                  value={answers[q.id] || ""}
                  onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                  required={index === 0}
                />
              </div>
            ))}

            <button type="submit" className="btn btn-primary" disabled={submitting || !user}>
              {submitting ? "Submitting Claim..." : "Submit Verification Answers"}
            </button>
          </form>
        )}
      </div>

      {/* Finder/Admin QR Verification Box */}
      {user && (
        <div className="card" style={{ marginBottom: 28 }}>
          <h2 style={{ marginTop: 0, fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
            <QrCode size={19} color="#2563eb" /> Verify Recovery QR Code (For Finders &amp; Staff/Admin)
          </h2>
          <form onSubmit={handleVerifyQr} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <input
              type="text"
              className="form-control"
              style={{ maxWidth: 380 }}
              placeholder="Enter Recovery Code (SF-REC-...)"
              value={qrInput}
              onChange={(e) => setQrInput(e.target.value)}
              required
            />
            <button type="submit" className="btn btn-secondary">
              Verify Handover QR
            </button>
          </form>
        </div>
      )}

      {/* Claims & Review Workflow */}
      <div className="section-header">
        <div>
          <h2 className="section-title" style={{ fontSize: "1.35rem" }}>
            Your Claims &amp; Finder Review Queue
          </h2>
          <p className="section-subtitle">
            Track submitted claims, review incoming claims on items you found, and download recovery QR codes.
          </p>
        </div>
      </div>

      {!user ? (
        <div className="card">Sign in to view your submitted claims and recovery status.</div>
      ) : claims.length === 0 ? (
        <div className="card">No ownership claims associated with your account yet.</div>
      ) : (
        claims.map((claim) => (
          <div className="card" key={claim.id} style={{ marginBottom: 18 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
              <div>
                <strong style={{ fontSize: "1.05rem" }}>
                  Claim #{claim.id}: {claim.found_item?.item_name || "Found Item"}
                </strong>
                <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                  Claimant: {claim.claimant_name} &bull; Submitted {claim.created_at}
                </div>
              </div>
              <span className={`badge badge-${claim.status}`}>{claim.status}</span>
            </div>

            <div style={{ display: "grid", gap: 8, marginBottom: 14 }}>
              {claim.answers.map((qa, idx) => (
                <div key={qa.id || idx} style={{ background: "var(--bg-page)", padding: "10px 14px", borderRadius: "var(--radius-sm)" }}>
                  <div style={{ fontSize: "0.82rem", fontWeight: 700, color: "var(--primary-darker)" }}>
                    {qa.question}
                  </div>
                  <div style={{ fontSize: "0.9rem", marginTop: 3 }}>
                    {qa.answer || <em>No response provided</em>}
                  </div>
                </div>
              ))}
            </div>

            {claim.ai_review_notes && (
              <div className="alert alert-info" style={{ marginBottom: 14 }}>
                <ShieldCheck size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                <span style={{ fontSize: "0.86rem" }}>{claim.ai_review_notes}</span>
              </div>
            )}

            {claim.can_review && (
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-success btn-sm"
                  onClick={() => handleReviewClaim(claim.id, "approved")}
                >
                  <CheckCircle2 size={15} /> Approve Ownership
                </button>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => handleReviewClaim(claim.id, "rejected")}
                >
                  <XCircle size={15} /> Reject Claim
                </button>
              </div>
            )}

            {claim.recovery && (
              <div style={{ marginTop: 14, padding: 14, background: "var(--success-bg)", borderRadius: "var(--radius-md)", border: "1px solid #a7f3d0" }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, color: "var(--success-text)" }}>
                    <Truck size={17} /> Recovery Status: {claim.recovery.status.replace("_", " ").toUpperCase()}
                  </div>
                  {claim.recovery.status !== "completed" && (
                    <div style={{ display: "flex", gap: 8 }}>
                      {claim.recovery.status === "scheduled" && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleRecoveryUpdate(claim.recovery.id, "handed_over")}
                        >
                          Mark Handed Over
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        onClick={() => handleRecoveryUpdate(claim.recovery.id, "completed")}
                      >
                        Confirm Item Returned
                      </button>
                    </div>
                  )}
                </div>

                <div className="qr-recovery-box">
                  <img
                    src={`/api/recoveries/${claim.recovery.id}/qr?token=${encodeURIComponent(token)}`}
                    alt={`QR Code ${claim.recovery.recovery_code}`}
                    className="qr-img"
                  />
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "0.92rem", marginBottom: 4 }}>
                      Recovery Code: {claim.recovery.recovery_code}
                    </div>
                    <div style={{ fontSize: "0.86rem", color: "var(--text-secondary)", marginBottom: 6 }}>
                      Handover Instructions: {claim.recovery.handover_notes}
                    </div>
                    {claim.recovery.coordination_contact && (
                      <div style={{ fontSize: "0.85rem", fontWeight: 600, marginBottom: 8 }}>
                        Authorized Contact: {claim.recovery.coordination_contact}
                      </div>
                    )}
                    <a
                      href={`/api/recoveries/${claim.recovery.id}/qr?token=${encodeURIComponent(token)}`}
                      download={`${claim.recovery.recovery_code || "recovery-qr"}.png`}
                      className="btn btn-secondary btn-sm"
                    >
                      Download QR Pass
                    </a>
                  </div>
                </div>
              </div>
            )}
          </div>
        ))
      )}
    </div>
  );
}
