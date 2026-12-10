import { Link } from "react-router-dom";
import { MapPin, Calendar, Package, ArrowRight } from "lucide-react";

export default function ItemCard({ item }) {
  const isLost = item.item_type === "lost";

  return (
    <Link to={`/items/${item.item_type}/${item.id}`} className="item-card">
      <div className="item-card-media">
        {item.image_url ? (
          <img src={item.image_url} alt={item.item_name} />
        ) : (
          <div style={{ textAlign: "center", color: "#2563eb" }}>
            <Package size={42} strokeWidth={1.6} />
            <div style={{ fontSize: "0.78rem", fontWeight: 600, marginTop: "6px" }}>No Photo Uploaded</div>
          </div>
        )}
        <div className="item-card-badges">
          <span className={`badge ${isLost ? "badge-lost" : "badge-found"}`}>
            {isLost ? "Lost" : "Found"}
          </span>
          <span className={`badge badge-${item.status}`}>{item.status}</span>
        </div>
      </div>

      <div className="item-card-body">
        <div style={{ fontSize: "0.78rem", fontWeight: 600, color: "#2563eb", marginBottom: "4px" }}>
          {item.category}
        </div>
        <h3 className="item-card-title">{item.item_name}</h3>
        <p className="item-card-desc">{item.description}</p>

        <div className="item-card-meta">
          <div className="meta-row">
            <MapPin size={14} color="#2563eb" />
            <span>{item.location}</span>
          </div>
          <div className="meta-row" style={{ justifyContent: "space-between" }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
              <Calendar size={14} color="#2563eb" />
              {item.date}
            </span>
            <span style={{ color: "#2563eb", fontWeight: 600, display: "inline-flex", alignItems: "center", gap: "4px" }}>
              Details <ArrowRight size={14} />
            </span>
          </div>
        </div>
      </div>
    </Link>
  );
}
