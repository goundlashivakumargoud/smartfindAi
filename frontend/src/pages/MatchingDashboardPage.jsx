import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Cpu, RefreshCw, ShieldCheck, AlertTriangle, Package, ArrowRight } from "lucide-react";
import { apiRequest } from "../api/client";
import { useLanguage } from "../context/LanguageContext";

export default function MatchingDashboardPage() {
  const { t } = useLanguage();
  const [matches, setMatches] = useState([]);
  const [disclaimer, setDisclaimer] = useState("");
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState("");

  const loadMatches = async () => {
    setLoading(true);
    try {
      const data = await apiRequest("/api/matches");
      setMatches(data.matches || []);
      setDisclaimer(data.ownership_disclaimer || "");
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMatches();
  }, []);

  const handleRunScan = async () => {
    setScanning(true);
    setScanMsg("");
    try {
      const data = await apiRequest("/api/matches/scan", { method: "POST" });
      setMatches(data.matches || []);
      setScanMsg(data.message);
    } catch (err) {
      setScanMsg(err.message);
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title">{t("matching_title")}</h1>
          <p className="section-subtitle">
            Coordinator Agent combines Image Intelligence, Description Matching, Location, and Time agents to rank potential pairs.
          </p>
        </div>

        <button type="button" className="btn btn-primary" onClick={handleRunScan} disabled={scanning}>
          <RefreshCw size={16} />
          {scanning ? "Scanning Reports..." : "Run Multi-Agent Scan"}
        </button>
      </div>

      <div className="alert alert-warning">
        <AlertTriangle size={19} style={{ flexShrink: 0, marginTop: 2 }} />
        <div>
          <strong>Important Notice:</strong>{" "}
          {disclaimer ||
            "AI similarity scores reflect visual, textual, and location/time overlap for discovery only. A high score is NOT proof of ownership."}
        </div>
      </div>

      {scanMsg && (
        <div className="alert alert-info">
          <Cpu size={18} />
          <span>{scanMsg}</span>
        </div>
      )}

      {loading ? (
        <div className="card">Running multi-agent match lookup...</div>
      ) : matches.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: "48px 24px" }}>
          <h3 style={{ marginTop: 0 }}>No potential matches found yet</h3>
          <p style={{ color: "var(--text-muted)" }}>
            Submit both lost and found reports or click &ldquo;Run Multi-Agent Scan&rdquo; after new reports arrive.
          </p>
        </div>
      ) : (
        matches.map((match) => {
          const locScore = match.location_score ?? match.location_time_score ?? 0;
          const timeScore = match.time_score ?? match.location_time_score ?? 0;

          return (
            <div className="match-card" key={match.id}>
              <div className="match-header">
                <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                  <span className="confidence-pill">
                    <Cpu size={16} />
                    {match.confidence_score}% Match Confidence
                  </span>
                  <span className={`badge badge-${match.status}`}>{match.status}</span>
                </div>

                <Link to={`/verify/${match.id}`} className="btn btn-primary btn-sm">
                  <ShieldCheck size={15} />
                  Start Ownership Verification
                </Link>
              </div>

              <div className="match-pair-grid">
                <div className="match-side-box">
                  {match.lost_item.image_url ? (
                    <img src={match.lost_item.image_url} alt={match.lost_item.item_name} className="match-thumb" />
                  ) : (
                    <div className="match-thumb" style={{ display: "grid", placeItems: "center", color: "#2563eb" }}>
                      <Package size={28} />
                    </div>
                  )}
                  <div>
                    <span className="badge badge-lost" style={{ marginBottom: 6 }}>Lost Report #{match.lost_item.id}</span>
                    <h3 style={{ margin: "0 0 4px", fontSize: "1rem" }}>{match.lost_item.item_name}</h3>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: 6 }}>
                      {match.lost_item.location} &bull; {match.lost_item.date}
                    </div>
                    <Link
                      to={`/items/lost/${match.lost_item.id}`}
                      style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--primary)", display: "inline-flex", alignItems: "center", gap: 4 }}
                    >
                      Inspect Lost Report <ArrowRight size={13} />
                    </Link>
                  </div>
                </div>

                <div className="match-side-box">
                  {match.found_item.image_url ? (
                    <img src={match.found_item.image_url} alt={match.found_item.item_name} className="match-thumb" />
                  ) : (
                    <div className="match-thumb" style={{ display: "grid", placeItems: "center", color: "#2563eb" }}>
                      <Package size={28} />
                    </div>
                  )}
                  <div>
                    <span className="badge badge-found" style={{ marginBottom: 6 }}>Found Report #{match.found_item.id}</span>
                    <h3 style={{ margin: "0 0 4px", fontSize: "1rem" }}>{match.found_item.item_name}</h3>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: 6 }}>
                      {match.found_item.location} &bull; {match.found_item.date}
                    </div>
                    <Link
                      to={`/items/found/${match.found_item.id}`}
                      style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--primary)", display: "inline-flex", alignItems: "center", gap: 4 }}
                    >
                      Inspect Found Report <ArrowRight size={13} />
                    </Link>
                  </div>
                </div>
              </div>

              {/* 4-Agent Score Breakdown */}
              <div className="score-bars" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))" }}>
                <div className="score-bar-box">
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", fontWeight: 600 }}>
                    <span>Image Agent</span>
                    <span>{match.image_score}%</span>
                  </div>
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${match.image_score}%` }} />
                  </div>
                </div>

                <div className="score-bar-box">
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", fontWeight: 600 }}>
                    <span>Description Agent</span>
                    <span>{match.text_score}%</span>
                  </div>
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${match.text_score}%` }} />
                  </div>
                </div>

                <div className="score-bar-box">
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", fontWeight: 600 }}>
                    <span>Location Agent</span>
                    <span>{locScore}%</span>
                  </div>
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${locScore}%` }} />
                  </div>
                </div>

                <div className="score-bar-box">
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", fontWeight: 600 }}>
                    <span>Time Agent</span>
                    <span>{timeScore}%</span>
                  </div>
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${timeScore}%` }} />
                  </div>
                </div>
              </div>

              <div style={{ background: "var(--bg-page)", padding: "12px 14px", borderRadius: "var(--radius-md)" }}>
                <div style={{ fontSize: "0.82rem", fontWeight: 700, marginBottom: 6, color: "var(--primary-darker)" }}>
                  Reasons for Suggested Match:
                </div>
                <ul className="reasons-list">
                  {match.reasons.map((reason, idx) => (
                    <li key={idx}>{reason}</li>
                  ))}
                </ul>
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
