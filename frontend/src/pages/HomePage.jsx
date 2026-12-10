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
} from "lucide-react";
import { apiRequest } from "../api/client";
import ItemCard from "../components/ItemCard";

export default function HomePage() {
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
              Multi-Agent Campus Lost &amp; Found Platform
            </div>
            <h1 className="hero-title">SmartFind AI</h1>
            <p className="hero-tagline">
              &ldquo;Lost something? Let&apos;s find it together.&rdquo; Upload a photo or description and let our 6 collaborative AI agents match lost and found reports across campus.
            </p>

            <form className="hero-search-bar" onSubmit={handleHeroSearch}>
              <div className="hero-search-input-wrap">
                <Search size={18} />
                <input
                  type="text"
                  placeholder="Search headphones, hydro flask, library, wallet..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary">
                Search Campus
              </button>
            </form>

            <div className="hero-cta-group">
              <Link to="/report-lost" className="btn btn-white">
                <PlusCircle size={18} />
                Report Lost Item
              </Link>
              <Link to="/report-found" className="btn btn-outline-white">
                <CheckCircle2 size={18} />
                Report Found Item
              </Link>
            </div>
          </div>

          <div className="hero-panel">
            <h3 className="hero-panel-title">
              <Cpu size={18} />
              Active Multi-Agent Collaboration
            </h3>
            <div className="agent-mini-list">
              {[
                ["Coordinator Agent", "Orchestrating"],
                ["Image Intelligence Agent", stats.gemini_vision_enabled ? "Gemini Vision" : "Local Vision"],
                ["Description Matching Agent", "NLP + Synonyms"],
                ["Location & Time Agent", "Campus Zones"],
                ["Ownership Verification Agent", "Privacy Safe"],
                ["Notification Agent", "Real-Time Alerts"],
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
              <div className="stat-label">Reported Lost Items</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <CheckCircle2 size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.total_found}</div>
              <div className="stat-label">Reported Found Items</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <Cpu size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.potential_matches}</div>
              <div className="stat-label">AI Potential Matches</div>
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-icon">
              <ShieldCheck size={22} />
            </div>
            <div>
              <div className="stat-value">{stats.recovered_items}</div>
              <div className="stat-label">Verified Recoveries</div>
            </div>
          </div>
        </div>
      </section>

      {/* Recently Reported Items */}
      <section className="page-section">
        <div className="container">
          <div className="section-header">
            <div>
              <h2 className="section-title">Recently Reported Items</h2>
              <p className="section-subtitle">
                Latest campus reports — private contact details remain hidden for student safety.
              </p>
            </div>
            <Link to="/browse" className="btn btn-secondary">
              Browse All Items <ArrowRight size={16} />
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
      <section className="page-section" style={{ background: "#ffffff", borderTop: "1px solid var(--border)" }}>
        <div className="container">
          <div className="section-header">
            <div>
              <h2 className="section-title">How SmartFind AI Works</h2>
              <p className="section-subtitle">
                From instant reporting to privacy-first ownership verification in 4 automated steps.
              </p>
            </div>
          </div>

          <div className="steps-grid">
            <div className="step-card">
              <div className="step-num">1</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <FileText size={18} /> Report Lost or Found
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Submit item name, category, location, date, and an optional photo. Your email stays private.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">2</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <Eye size={18} /> Multi-Agent Analysis
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Image, Description, and Location/Time agents collaborate under the Coordinator Agent to rank matches.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">3</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <Bell size={18} /> Instant Match Alerts
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                The Notification Agent alerts both reporters when a promising match is discovered.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">4</div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, color: "var(--primary-dark)", fontWeight: 700 }}>
                <MapPin size={18} /> Safe Verification
              </div>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Claimants answer private item questions. Finders or admins approve the claim before handover.
              </p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
