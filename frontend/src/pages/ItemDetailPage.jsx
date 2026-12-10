import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  MapPin,
  Calendar,
  Tag,
  Eye,
  ShieldCheck,
  Sparkles,
  Package,
  Lock,
} from "lucide-react";
import { apiRequest } from "../api/client";

export default function ItemDetailPage() {
  const { type, id } = useParams();
  const [item, setItem] = useState(null);
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadDetail = async () => {
      setLoading(true);
      setError("");
      try {
        const data = await apiRequest(`/api/items/${type}/${id}`);
        setItem(data.item);
        setMatches(data.matches || []);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    loadDetail();
  }, [type, id]);

  if (loading) {
    return <div className="container page-section"><div className="card">Loading item details...</div></div>;
  }

  if (error || !item) {
    return (
      <div className="container page-section">
        <div className="alert alert-danger">{error || "Item not found."}</div>
        <Link to="/browse" className="btn btn-secondary">Back to Browse</Link>
      </div>
    );
  }

  const isLost = item.item_type === "lost";

  return (
    <div className="container page-section">
      <Link to="/browse" className="btn btn-secondary btn-sm" style={{ marginBottom: 20 }}>
        <ArrowLeft size={15} /> Back to Browse
      </Link>

      <div className="card" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))", gap: 28 }}>
        <div
          style={{
            background: "var(--bg-subtle)",
            borderRadius: "var(--radius-lg)",
            minHeight: 280,
            display: "grid",
            placeItems: "center",
            overflow: "hidden",
            border: "1px solid var(--border-blue)",
          }}
        >
          {item.image_url ? (
            <img src={item.image_url} alt={item.item_name} style={{ width: "100%", maxHeight: 360, objectFit: "contain" }} />
          ) : (
            <div style={{ textAlign: "center", color: "var(--primary)" }}>
              <Package size={56} />
              <div style={{ marginTop: 8, fontWeight: 600 }}>No Image Provided</div>
            </div>
          )}
        </div>

        <div>
          <div style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
            <span className={`badge ${isLost ? "badge-lost" : "badge-found"}`}>
              {isLost ? "Lost Item" : "Found Item"}
            </span>
            <span className={`badge badge-${item.status}`}>{item.status}</span>
            <span className="badge badge-open">{item.category}</span>
          </div>

          <h1 className="section-title" style={{ marginBottom: 10 }}>{item.item_name}</h1>
          <p style={{ color: "var(--text-secondary)", fontSize: "1rem", marginBottom: 18 }}>
            {item.description}
          </p>

          <div style={{ display: "grid", gap: 10, padding: 16, background: "var(--bg-page)", borderRadius: "var(--radius-md)", marginBottom: 18 }}>
            <div className="meta-row">
              <MapPin size={17} color="#2563eb" />
              <strong>{isLost ? "Lost Location:" : "Found Location:"}</strong>
              <span>{item.location}</span>
            </div>
            <div className="meta-row">
              <Calendar size={17} color="#2563eb" />
              <strong>{isLost ? "Lost Date:" : "Found Date:"}</strong>
              <span>{item.date}</span>
            </div>
            <div className="meta-row">
              <Tag size={17} color="#2563eb" />
              <strong>Report ID:</strong>
              <span>#{item.id}</span>
            </div>
            <div className="meta-row">
              <Lock size={17} color="#2563eb" />
              <strong>Contact Privacy:</strong>
              <span>
                {item.contact_detail
                  ? `Your contact (visible only to you/admin): ${item.contact_detail}`
                  : "Hidden from public view until ownership is verified"}
              </span>
            </div>
          </div>

          {item.visual_summary && (
            <div className="alert alert-info" style={{ marginBottom: 0 }}>
              <Eye size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Image Intelligence Agent Analysis:</strong>
                <div style={{ fontSize: "0.88rem", marginTop: 4 }}>{item.visual_summary}</div>
                {item.dominant_colors?.length > 0 && (
                  <div style={{ fontSize: "0.82rem", marginTop: 4 }}>
                    Dominant Colors: {item.dominant_colors.join(", ")}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Potential Matches for this Item */}
      <div style={{ marginTop: 32 }}>
        <div className="section-header">
          <div>
            <h2 className="section-title" style={{ fontSize: "1.35rem" }}>
              AI Suggested Matches ({matches.length})
            </h2>
            <p className="section-subtitle">
              Similarity scores assist discovery only and are not proof of ownership.
            </p>
          </div>
          <Link to="/matching" className="btn btn-secondary btn-sm">
            <Sparkles size={15} /> Open AI Matching Dashboard
          </Link>
        </div>

        {matches.length === 0 ? (
          <div className="card">No potential matches detected for this item yet.</div>
        ) : (
          <div className="cards-grid">
            {matches.map((m) => (
              <div className="card" key={m.id}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <span className="confidence-pill" style={{ padding: "5px 12px", fontSize: "0.86rem" }}>
                    {m.confidence_score}% Match
                  </span>
                  <span className={`badge badge-${m.status}`}>{m.status}</span>
                </div>
                <h3 style={{ margin: "0 0 6px" }}>{m.matched_item.item_name}</h3>
                <p style={{ fontSize: "0.88rem", color: "var(--text-secondary)", margin: "0 0 12px" }}>
                  {m.matched_item.description}
                </p>
                <ul className="reasons-list" style={{ marginBottom: 14 }}>
                  {m.reasons.slice(0, 3).map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <Link
                    to={`/items/${m.matched_item.item_type}/${m.matched_item.id}`}
                    className="btn btn-secondary btn-sm"
                  >
                    Inspect Item
                  </Link>
                  <Link to={`/verify/${m.id}`} className="btn btn-primary btn-sm">
                    <ShieldCheck size={14} /> Verify Ownership
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
