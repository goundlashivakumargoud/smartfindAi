import { FormEvent, useEffect, useState } from "react";
import { QrCode, ShieldCheck, CheckCircle2, XCircle, AlertCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import type { OwnershipClaim } from "../types/smartfind";

export default function StaffDashboardPage() {
  const [claims, setClaims] = useState<OwnershipClaim[]>([]);
  const [qrCodeInput, setQrCodeInput] = useState("");
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [loading, setLoading] = useState(true);

  const loadClaims = async () => {
    setLoading(true);
    try {
      const res = await apiRequest("/api/claims");
      setClaims(res.claims || []);
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Failed to load claims." });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClaims();
  }, []);

  const handleVerifyQr = async (e: FormEvent) => {
    e.preventDefault();
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest("/api/recoveries/verify-qr", {
        method: "POST",
        body: JSON.stringify({ recovery_code: qrCodeInput }),
      });
      setFeedback({ type: "success", text: res.message });
      setQrCodeInput("");
      await loadClaims();
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "QR verification failed." });
    }
  };

  const handleReview = async (claimId: number, decision: "approved" | "rejected") => {
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiRequest(`/api/claims/${claimId}/review`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      setFeedback({ type: "success", text: res.message });
      await loadClaims();
    } catch (err: unknown) {
      setFeedback({ type: "danger", text: err instanceof Error ? err.message : "Action failed." });
    }
  };

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <ShieldCheck size={26} color="#2563eb" /> Campus Desk Staff Dashboard
          </h1>
          <p className="section-subtitle">
            Verify student pickup QR codes at the Lost &amp; Found desk and review pending ownership claims.
          </p>
        </div>
      </div>

      {feedback.text && (
        <div className={`alert alert-${feedback.type || "info"}`}>
          <AlertCircle size={18} />
          <span>{feedback.text}</span>
        </div>
      )}

      {/* QR Handover Verification Tool */}
      <div className="card" style={{ marginBottom: 24 }}>
        <h2 style={{ marginTop: 0, fontSize: "1.15rem", display: "flex", alignItems: "center", gap: 8 }}>
          <QrCode size={19} color="#2563eb" /> QR Code Handover Verification
        </h2>
        <p style={{ fontSize: "0.9rem", color: "var(--text-secondary)", marginTop: 0 }}>
          Enter the student&apos;s Recovery Code (e.g. <code>SF-REC-XXXXXXXXXX</code>) or paste the scanned QR JSON payload to complete handover.
        </p>
        <form onSubmit={handleVerifyQr} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <input
            type="text"
            className="form-control"
            style={{ maxWidth: 420 }}
            placeholder="SF-REC-... or QR JSON payload"
            value={qrCodeInput}
            onChange={(e) => setQrCodeInput(e.target.value)}
            required
          />
          <button type="submit" className="btn btn-primary">
            Verify &amp; Complete Handover
          </button>
        </form>
      </div>

      {/* Claims Queue */}
      <h2 className="section-title" style={{ fontSize: "1.3rem", marginBottom: 14 }}>
        Ownership Verification Queue ({claims.length})
      </h2>
      {loading ? (
        <div className="card">Loading claims...</div>
      ) : claims.length === 0 ? (
        <div className="card">No claims waiting for review.</div>
      ) : (
        claims.map((c) => (
          <div className="card" key={c.id} style={{ marginBottom: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
              <strong>Claim #{c.id}: {c.found_item?.item_name} ({c.claimant_name})</strong>
              <span className={`badge badge-${c.status}`}>{c.status}</span>
            </div>
            <div style={{ fontSize: "0.86rem", color: "var(--text-secondary)", marginBottom: 10 }}>
              {c.ai_review_notes}
            </div>
            {c.can_review && (
              <div style={{ display: "flex", gap: 8 }}>
                <button type="button" className="btn btn-success btn-sm" onClick={() => handleReview(c.id, "approved")}>
                  <CheckCircle2 size={14} /> Approve &amp; Issue QR
                </button>
                <button type="button" className="btn btn-danger btn-sm" onClick={() => handleReview(c.id, "rejected")}>
                  <XCircle size={14} /> Reject
                </button>
              </div>
            )}
          </div>
        ))
      )}
    </div>
  );
}
