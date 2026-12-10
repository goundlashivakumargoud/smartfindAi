import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, Filter, Mic } from "lucide-react";
import { apiRequest } from "../api/client";
import { ITEM_CATEGORIES } from "../constants";
import { useLanguage } from "../context/LanguageContext";
import { useVoiceInput } from "../hooks/useVoiceInput";
import ItemCard from "../components/ItemCard";

export default function BrowseItemsPage() {
  const { language, t } = useLanguage();
  const [searchParams, setSearchParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const [query, setQuery] = useState(searchParams.get("q") || "");
  const [typeFilter, setTypeFilter] = useState(searchParams.get("type") || "all");
  const [categoryFilter, setCategoryFilter] = useState(searchParams.get("category") || "all");
  const [statusFilter, setStatusFilter] = useState(searchParams.get("status") || "all");

  const handleSearchChange = (val) => {
    setQuery(val);
    const next = new URLSearchParams(searchParams);
    if (val) next.set("q", val);
    else next.delete("q");
    setSearchParams(next, { replace: true });
  };

  const { supported: voiceSupported, listening, startListening } = useVoiceInput(language, (transcript) => {
    handleSearchChange(transcript);
  });

  useEffect(() => {
    const fetchItems = async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        if (query.trim()) params.set("q", query.trim());
        if (typeFilter !== "all") params.set("type", typeFilter);
        if (categoryFilter !== "all") params.set("category", categoryFilter);
        if (statusFilter !== "all") params.set("status", statusFilter);

        const data = await apiRequest(`/api/items?${params.toString()}`);
        setItems(data.items || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchItems();
  }, [query, typeFilter, categoryFilter, statusFilter]);

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title">{t("browse_title")}</h1>
          <p className="section-subtitle">
            Search all active reports by keyword, voice, category, type, or status. Private contact info is never exposed publicly.
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--text-muted)", fontSize: "0.9rem" }}>
          <Filter size={16} />
          <span>{items.length} item(s) shown</span>
        </div>
      </div>

      <div className="filters-bar">
        <div style={{ position: "relative", display: "flex", alignItems: "center", gap: 6 }}>
          <Search size={17} color="#64748b" style={{ position: "absolute", left: 12 }} />
          <input
            type="text"
            className="form-control"
            style={{ paddingLeft: 38 }}
            placeholder="Search by item name, description, or location..."
            value={query}
            onChange={(e) => handleSearchChange(e.target.value)}
          />
          {voiceSupported && (
            <button
              type="button"
              className="icon-btn"
              onClick={startListening}
              title="Voice Search"
              style={listening ? { borderColor: "#ef4444", color: "#ef4444", flexShrink: 0 } : { flexShrink: 0 }}
            >
              <Mic size={16} />
            </button>
          )}
        </div>

        <select
          className="form-control"
          aria-label="Filter by Lost or Found"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
        >
          <option value="all">All Types (Lost &amp; Found)</option>
          <option value="lost">Lost Items Only</option>
          <option value="found">Found Items Only</option>
        </select>

        <select
          className="form-control"
          aria-label="Filter by Category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
        >
          <option value="all">All Categories</option>
          {ITEM_CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>{cat}</option>
          ))}
        </select>

        <select
          className="form-control"
          aria-label="Filter by Status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="all">All Statuses</option>
          <option value="open">Open</option>
          <option value="matched">Matched</option>
          <option value="recovered">Recovered</option>
        </select>
      </div>

      {loading ? (
        <div className="card">Loading campus items...</div>
      ) : items.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: "48px 24px" }}>
          <h3 style={{ marginTop: 0 }}>No matching items found</h3>
          <p style={{ color: "var(--text-muted)" }}>
            Try clearing your search filter or check the AI Matching Dashboard for newly linked reports.
          </p>
        </div>
      ) : (
        <div className="cards-grid">
          {items.map((item) => (
            <ItemCard key={`${item.item_type}-${item.id}`} item={item} />
          ))}
        </div>
      )}
    </div>
  );
}
