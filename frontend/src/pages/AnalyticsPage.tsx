import { useEffect, useState } from "react";
import { BarChart3, CheckCircle2, Cpu, Package, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { useLanguage } from "../context/LanguageContext";
import type { AnalyticsSummary } from "../types/smartfind";

export default function AnalyticsPage() {
  const { t } = useLanguage();
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/api/analytics")
      .then((res: AnalyticsSummary) => setData(res))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="container page-section">
        <div className="card">Loading campus analytics...</div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">Unable to load analytics data.</div>
      </div>
    );
  }

  const { summary, by_category, by_location, match_confidence_buckets, recent_trend } = data;
  const maxCatTotal = Math.max(1, ...by_category.map((c) => c.lost + c.found));
  const maxLocTotal = Math.max(1, ...by_location.map((l) => l.lost + l.found));
  const maxBucket = Math.max(1, ...match_confidence_buckets.map((b) => b.count));

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <BarChart3 size={26} color="#2563eb" /> {t("analytics_title")}
          </h1>
          <p className="section-subtitle">
            Live campus-wide metrics across categories, hotspots, AI match quality, and item recovery rates.
          </p>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="stats-grid" style={{ marginBottom: 24 }}>
        <div className="stat-card">
          <div className="stat-icon"><Package size={21} /></div>
          <div>
            <div className="stat-value">{summary.total_reports}</div>
            <div className="stat-label">Total Active Reports</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><Cpu size={21} /></div>
          <div>
            <div className="stat-value">{summary.potential_matches}</div>
            <div className="stat-label">AI Match Suggestions</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><ShieldCheck size={21} /></div>
          <div>
            <div className="stat-value">{summary.approved_claims}</div>
            <div className="stat-label">Approved Claims</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon"><CheckCircle2 size={21} /></div>
          <div>
            <div className="stat-value">{summary.recovery_rate_pct}%</div>
            <div className="stat-label">Recovery Rate ({summary.completed_recoveries} returned)</div>
          </div>
        </div>
      </div>

      <div className="analytics-grid">
        {/* Category Breakdown */}
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.12rem" }}>Reports by Category</h2>
          <div style={{ display: "flex", gap: 14, fontSize: "0.8rem", marginBottom: 14, color: "var(--text-muted)" }}>
            <span><strong style={{ color: "#ef4444" }}>&#9632;</strong> Lost</span>
            <span><strong style={{ color: "#2563eb" }}>&#9632;</strong> Found</span>
          </div>
          {by_category.map((row) => (
            <div className="chart-bar-row" key={row.category}>
              <div className="chart-bar-label">
                <span>{row.category}</span>
                <span>{row.lost} lost / {row.found} found</span>
              </div>
              <div className="chart-dual-track">
                <div className="chart-bar-lost" style={{ width: `${(row.lost / maxCatTotal) * 100}%` }} />
                <div className="chart-bar-found" style={{ width: `${(row.found / maxCatTotal) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>

        {/* Campus Hotspots */}
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.12rem" }}>Campus Location Hotspots</h2>
          <div style={{ display: "flex", gap: 14, fontSize: "0.8rem", marginBottom: 14, color: "var(--text-muted)" }}>
            <span><strong style={{ color: "#ef4444" }}>&#9632;</strong> Lost</span>
            <span><strong style={{ color: "#2563eb" }}>&#9632;</strong> Found</span>
          </div>
          {by_location.map((row) => (
            <div className="chart-bar-row" key={row.location}>
              <div className="chart-bar-label">
                <span>{row.location}</span>
                <span>{row.lost + row.found} total</span>
              </div>
              <div className="chart-dual-track">
                <div className="chart-bar-lost" style={{ width: `${(row.lost / maxLocTotal) * 100}%` }} />
                <div className="chart-bar-found" style={{ width: `${(row.found / maxLocTotal) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>

        {/* AI Confidence Distribution */}
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.12rem" }}>AI Match Confidence Distribution</h2>
          {match_confidence_buckets.map((b) => (
            <div className="chart-bar-row" key={b.range}>
              <div className="chart-bar-label">
                <span>{b.range} Confidence</span>
                <span>{b.count} match(es)</span>
              </div>
              <div className="progress-track" style={{ height: 11 }}>
                <div className="progress-fill" style={{ width: `${(b.count / maxBucket) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>

        {/* Recent Date Trend */}
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.12rem" }}>Recent Daily Reporting Activity</h2>
          {recent_trend.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>No recent activity recorded yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Lost</th>
                    <th>Found</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_trend.map((d) => (
                    <tr key={d.date}>
                      <td>{d.date}</td>
                      <td><span className="badge badge-lost">{d.lost}</span></td>
                      <td><span className="badge badge-found">{d.found}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
