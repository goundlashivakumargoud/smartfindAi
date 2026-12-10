import { useEffect, useState } from "react";
import { MapPin } from "lucide-react";
import { apiRequest } from "../api/client";
import type { CampusBuilding } from "../types/smartfind";

interface CampusMapPickerProps {
  selectedId?: string;
  selectedName?: string;
  onSelect: (building: CampusBuilding) => void;
  showCounts?: boolean;
}

const FALLBACK_BUILDINGS: CampusBuilding[] = [
  { id: "central_library", name: "Central Library", zone: "library", aliases: [], x: 28, y: 32 },
  { id: "engineering_block", name: "Engineering Block", zone: "engineering", aliases: [], x: 66, y: 26 },
  { id: "science_center", name: "Science & Research Center", zone: "science", aliases: [], x: 76, y: 54 },
  { id: "cafeteria", name: "Campus Cafeteria", zone: "cafeteria", aliases: [], x: 45, y: 52 },
  { id: "student_union", name: "Student Union", zone: "student_center", aliases: [], x: 50, y: 36 },
  { id: "sports_complex", name: "Sports Complex", zone: "sports", aliases: [], x: 22, y: 72 },
  { id: "auditorium", name: "Main Auditorium", zone: "auditorium", aliases: [], x: 36, y: 66 },
  { id: "hostel", name: "Hostel & Residence Halls", zone: "hostel", aliases: [], x: 80, y: 78 },
  { id: "main_gate", name: "Campus Parking & Main Gate", zone: "parking", aliases: [], x: 16, y: 22 },
];

export default function CampusMapPicker({
  selectedId,
  selectedName,
  onSelect,
  showCounts = false,
}: CampusMapPickerProps) {
  const [buildings, setBuildings] = useState<CampusBuilding[]>(FALLBACK_BUILDINGS);

  useEffect(() => {
    let active = true;
    apiRequest("/api/campus/buildings")
      .then((res: { buildings?: CampusBuilding[] }) => {
        if (active && res.buildings?.length) {
          setBuildings(res.buildings);
        }
      })
      .catch(() => {
        // Keep fallback coordinates if offline
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="campus-map-canvas" role="region" aria-label="Interactive Campus Map">
      {/* Decorative Campus Pathways */}
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.32, pointerEvents: "none" }}
      >
        <path d="M 16 22 L 28 32 L 50 36 L 66 26" stroke="#2563eb" strokeWidth="0.7" strokeDasharray="2 1.5" fill="none" />
        <path d="M 28 32 L 45 52 L 76 54" stroke="#2563eb" strokeWidth="0.7" strokeDasharray="2 1.5" fill="none" />
        <path d="M 45 52 L 36 66 L 22 72" stroke="#2563eb" strokeWidth="0.7" strokeDasharray="2 1.5" fill="none" />
        <path d="M 50 36 L 76 54 L 80 78" stroke="#2563eb" strokeWidth="0.7" strokeDasharray="2 1.5" fill="none" />
        <circle cx="50" cy="46" r="14" stroke="#3b82f6" strokeWidth="0.5" fill="rgba(37,99,235,0.06)" />
      </svg>

      {buildings.map((b) => {
        const isSelected =
          selectedId === b.id ||
          (selectedName && selectedName.toLowerCase().includes(b.name.toLowerCase()));
        const total = (b.lost_count || 0) + (b.found_count || 0);
        return (
          <button
            key={b.id}
            type="button"
            className={`campus-map-pin ${isSelected ? "selected" : ""}`}
            style={{ left: `${b.x}%`, top: `${b.y}%` }}
            onClick={() => onSelect(b)}
            title={`${b.name} (${b.lost_count || 0} lost, ${b.found_count || 0} found)`}
          >
            <MapPin size={13} />
            <span>{b.name}</span>
            {showCounts && total > 0 && <span className="pin-count">{total}</span>}
          </button>
        );
      })}
    </div>
  );
}
