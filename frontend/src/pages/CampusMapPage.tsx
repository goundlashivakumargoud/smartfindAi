import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, ArrowRight, Package } from "lucide-react";
import { apiRequest } from "../api/client";
import { useLanguage } from "../context/LanguageContext";
import CampusMapPicker from "../components/CampusMapPicker";
import type { CampusBuilding } from "../types/smartfind";

export default function CampusMapPage() {
  const { t } = useLanguage();
  const [buildings, setBuildings] = useState<CampusBuilding[]>([]);
  const [selected, setSelected] = useState<CampusBuilding | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/api/campus/buildings")
      .then((res: { buildings?: CampusBuilding[] }) => {
        const list = res.buildings || [];
        setBuildings(list);
        if (list.length > 0) {
          const busiest = [...list].sort(
            (a, b) => (b.lost_count || 0) + (b.found_count || 0) - ((a.lost_count || 0) + (a.found_count || 0))
          )[0];
          setSelected(busiest);
        }
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const handleSelect = (building: CampusBuilding) => {
    const rich = buildings.find((b) => b.id === building.id) || building;
    setSelected(rich);
  };

  return (
    <div className="container page-section">
      <div className="section-header">
        <div>
          <h1 className="section-title">{t("campus_map_title")}</h1>
          <p className="section-subtitle">
            Click any campus building pin to inspect active lost and found reports in that zone.
          </p>
        </div>
        <Link to="/browse" className="btn btn-secondary btn-sm">
          Open Full Browse List <ArrowRight size={15} />
        </Link>
      </div>

      {loading ? (
        <div className="card">Loading campus map data...</div>
      ) : (
        <div className="campus-map-shell">
          <CampusMapPicker
            selectedId={selected?.id}
            selectedName={selected?.name}
            onSelect={handleSelect}
            showCounts
          />

          <div className="card">
            {selected ? (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                  <MapPin size={20} color="#2563eb" />
                  <h2 style={{ margin: 0, fontSize: "1.2rem" }}>{selected.name}</h2>
                </div>
                <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
                  <span className="badge badge-lost">{selected.lost_count || 0} Lost</span>
                  <span className="badge badge-found">{selected.found_count || 0} Found</span>
                </div>

                {selected.items && selected.items.length > 0 ? (
                  <div style={{ display: "grid", gap: 10 }}>
                    {selected.items.map((it) => (
                      <Link
                        key={`${it.item_type}-${it.id}`}
                        to={`/items/${it.item_type}/${it.id}`}
                        style={{
                          padding: "10px 12px",
                          borderRadius: "var(--radius-md)",
                          background: "var(--bg-page)",
                          border: "1px solid var(--border)",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: 8,
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 700, fontSize: "0.92rem" }}>{it.item_name}</div>
                          <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>{it.category}</div>
                        </div>
                        <span className={`badge ${it.item_type === "lost" ? "badge-lost" : "badge-found"}`}>
                          {it.item_type}
                        </span>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <div style={{ textAlign: "center", padding: "24px 12px", color: "var(--text-muted)" }}>
                    <Package size={32} style={{ marginInline: "auto", marginBottom: 6 }} />
                    No active reports pinned to this building right now.
                  </div>
                )}

                <div style={{ display: "flex", gap: 8, marginTop: 18, flexWrap: "wrap" }}>
                  <Link to={`/report-lost?location=${encodeURIComponent(selected.name)}&locationId=${selected.id}`} className="btn btn-primary btn-sm">
                    Report Lost Here
                  </Link>
                  <Link to={`/report-found?location=${encodeURIComponent(selected.name)}&locationId=${selected.id}`} className="btn btn-secondary btn-sm">
                    Report Found Here
                  </Link>
                </div>
              </>
            ) : (
              <div>Select a building on the map to inspect reports.</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
