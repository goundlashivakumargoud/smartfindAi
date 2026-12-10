import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Search,
  PlusCircle,
  CheckCircle2,
  Cpu,
  ShieldCheck,
  Package,
  Sparkles,
  ArrowRight,
  Eye,
  MapPin,
  FileText,
  Bell,
  Mic,
  Map,
  BarChart3,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { useLanguage } from "../context/LanguageContext";
import { useVoiceInput } from "../hooks/useVoiceInput";
import ItemCard from "../components/ItemCard";

export default function HomePage() {
  const { language, t } = useLanguage();
  const [searchTerm, setSearchTerm] = useState("");
  const [recentItems, setRecentItems] = useState([]);
  const [stats, setStats] = useState({
    total_lost: 0,
    total_found: 0,
    potential_matches: 0,
    recovered_items: 0,
    gemini_vision_enabled: false,
  });
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const { supported: voiceSupported, listening, startListening } = useVoiceInput(language, (transcript) => {
    setSearchTerm(transcript);
  });

  useEffect(() => {
    const loadHomeData = async () => {
      try {
        const [statsRes, itemsRes] = await Promise.all([
          apiRequest("/api/stats"),
          apiRequest("/api/items"),
        ]);
        setStats(statsRes);
        setRecentItems((itemsRes.items || []).slice(0, 6));
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    loadHomeData();
  }, []);

  const handleHeroSearch = (e) => {
    e.preventDefault();
    const q = searchTerm.trim();
    navigate(q ? `/browse?q=${encodeURIComponent(q)}` : "/browse");
  };

  return (
    <div>
      {/* Hero Section */}
      <section className="hero-section">
        <div className="container hero-grid">
          <div>
            <div className="hero-eyebrow">
              <Sparkles size={15} />
              {t("hero_eyebrow")}
            </div>
            <h1 className="hero-title">SmartFind AI</h1>
            <p className="hero-tagline">{t("hero_tagline")}</p>

            <form className="hero-search-bar" onSubmit={handleHeroSearch}>
              <div className="hero-search-input-wrap">
                <Search size={18} />
                <input
                  type="text"
                  placeholder={t("hero_search_placeholder")}
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
              </div>
              {voiceSupported && (
                <button
                  type="button"
                  className="icon-btn"
                  onClick={startListening}
                  title="Voice Search"
                  style={listening ? { borderColor: "#ef4444", color: "#ef4444" } : undefined}
                >
                  <Mic size={16} />
                </button>
              )}
              <button type="submit" className="btn btn-primary">
                {t("hero_search_btn")}
              </button>
            </form>

            <div className="hero-cta-group">
              <Link to="/report-lost" className="btn btn-white">
                <PlusCircle size={18} />
                {t("hero_report_lost")}
              </Link>
              <Link to="/report-found" className="btn btn-outline-white">
                <CheckCircle2 size={18} />
                {t("hero_report_found")}
              </Link>
              <Link to="/campus-map" className="btn btn-outline-white">
                <Map size={18} />
                {t("nav_map")}
              </Link>
              <Link to="/analytics" className="btn btn-outline-white">
                <BarChart3 size={18} />
                {t("nav_analytics")}
              </Link>
            </div>
          </div>

          <div className="hero-panel">
            <h3 className="hero-panel-title">
              <Cpu size={18} />
              {t("hero_agents_title")}
            </h3>
            <div className="agent-mini-list">
              {[
                ["Coordinator Agent", "Orchestrating"],
                ["Image Intelligence Agent", stats.gemini_vision_enabled ? "Gemini Vision" : "Local Vision"],
                ["Description Matching Agent", "NLP + Synonyms"],
                ["Location Agent", "Campus Zones"],
                ["Time Agent", "Timeline Check"],
                ["Ownership Verification Agent", "Privacy Safe"],
                ["Notification Agent", "Live + Email Alerts"],
              ].map(([name, mode]) => (
                <div className="agent-mini-item" key={name}>
                  <span style={{ fontWeight: 600 }}>{name}</span>
                  <span className="agent-status-dot">
                    <span
                      style={{
                        width: 7,
                        height: 7,
                        borderRadius: "50%",
                        background: "#4ade80",
                        display: "inline-block",
                      }}
                    />
                    {mode}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Live Stats Strip */}
      <section className="stats-strip">
        <div className="container stats-grid">
          <div className="stat-card">
            <div className="stat-icon">
              <Package size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.total_lost}</div>
              <div className="stat-label">{t("stat_lost")}</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <CheckCircle2 size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.total_found}</div>
              <div className="stat-label">{t("stat_found")}</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <Cpu size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.potential_matches}</div>
              <div className="stat-label">{t("stat_matches")}</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <ShieldCheck size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.recovered_items}</div>
              <div className="stat-label">{t("stat_recovered")}</div>
            </div>
          </div>
        </div>
      </section>

      {/* Recently Reported Items */}
      <section className="page-section">
        <div className="container">
          <div className="section-header">
            <div>
              <h2 className="section-title">{t("recent_title")}</h2>
              <p className="section-subtitle">{t("recent_subtitle")}</p>
            </div>
            <Link to="/browse" className="btn btn-secondary">
              {t("browse_all")} <ArrowRight size={16} />
            </Link>
          </div>

          {loading ? (
            <div className="card">Loading recent campus items...</div>
          ) : recentItems.length === 0 ? (
            <div className="card">No items reported yet. Be the first to submit a report!</div>
          ) : (
            <div className="cards-grid">
              {recentItems.map((item) => (
                <ItemCard key={`${item.item_type}-${item.id}`} item={item} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* How It Works */}
      <section className="page-section how-section" style={{ background: "#ffffff", borderTop: "1px solid var(--border)" }}>
        <div className="container">
          <div className="section-header">
            <div>
              <h2 className="section-title">{t("how_title")}</h2>
              <p className="section-subtitle">{t("how_subtitle")}</p>
            </div>
          </div>

          <div className="steps-grid">
            <div className="step-card">
              <div className="step-num">1</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <FileText size={18} /> Report Lost or Found
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Use photo AI recognition, voice dictation, and the interactive campus map. Duplicate reports are flagged automatically.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">2</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <Eye size={18} /> Multi-Agent Analysis
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Image, Description, Location, and Time agents collaborate under the Coordinator Agent to rank matches.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">3</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <Bell size={18} /> Live &amp; Email Alerts
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Real-time in-app alerts and email notifications inform both reporters when promising matches appear.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">4</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <MapPin size={18} /> QR Safe Handover
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Claimants answer private questions. Approved claims generate a scannable QR pass for verified campus pickup.
              </p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
