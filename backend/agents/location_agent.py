"""
Location Agent for SmartFind AI.
Normalizes campus locations into canonical buildings/zones and evaluates
spatial proximity between lost and found reports.
"""
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple


# Canonical campus buildings with zones and normalized aliases
CAMPUS_BUILDINGS = [
    {"id": "central_library", "name": "Central Library", "zone": "library", "aliases": ["central library", "main library", "library", "reading room", "study hall", "archive"], "x": 28, "y": 32},
    {"id": "engineering_block", "name": "Engineering Block", "zone": "engineering", "aliases": ["engineering", "cs block", "computer science", "tech building", "lab 204", "workshop", "it block"], "x": 66, "y": 26},
    {"id": "science_center", "name": "Science & Research Center", "zone": "science", "aliases": ["science", "physics", "chemistry", "biology", "research center"], "x": 76, "y": 54},
    {"id": "cafeteria", "name": "Campus Cafeteria", "zone": "cafeteria", "aliases": ["cafeteria", "canteen", "food court", "dining", "coffee shop", "cafe"], "x": 45, "y": 52},
    {"id": "student_union", "name": "Student Union", "zone": "student_center", "aliases": ["student union", "student center", "common room", "lounge", "quad", "plaza"], "x": 50, "y": 36},
    {"id": "sports_complex", "name": "Sports Complex", "zone": "sports", "aliases": ["gym", "sports", "stadium", "basketball", "field", "pool", "athletic"], "x": 22, "y": 72},
    {"id": "auditorium", "name": "Main Auditorium", "zone": "auditorium", "aliases": ["auditorium", "seminar hall", "lecture hall", "amphitheater"], "x": 36, "y": 66},
    {"id": "hostel", "name": "Hostel & Residence Halls", "zone": "hostel", "aliases": ["hostel", "dorm", "residence", "dormitory"], "x": 80, "y": 78},
    {"id": "main_gate", "name": "Campus Parking & Main Gate", "zone": "parking", "aliases": ["parking", "gate", "bus stop", "bike rack", "shuttle"], "x": 16, "y": 22},
]


def detect_campus_zone(location: str) -> Optional[str]:
    loc = (location or "").lower()
    for b in CAMPUS_BUILDINGS:
        if any(alias in loc for alias in b["aliases"]):
            return b["zone"]
    return None


class LocationAgent:
    """Dedicated agent that evaluates campus location similarity and zone proximity."""

    name = "Location Agent"

    def compare(self, loc_a: str, loc_b: str) -> Tuple[float, List[str]]:
        """Compare two campus locations and return (score_0_to_100, reasons)."""
        reasons: List[str] = []
        a = (loc_a or "").strip()
        b = (loc_b or "").strip()
        a_lower = a.lower()
        b_lower = b.lower()

        if not a_lower or not b_lower:
            return 35.0, ["Location details incomplete on one of the reports."]

        seq_ratio = SequenceMatcher(None, a_lower, b_lower).ratio()
        zone_a = detect_campus_zone(a)
        zone_b = detect_campus_zone(b)

        if a_lower == b_lower or a_lower in b_lower or b_lower in a_lower:
            score = 98.0
            reasons.append(f"Same campus location reported: {a} / {b}")
        elif zone_a and zone_b and zone_a == zone_b:
            score = 88.0
            reasons.append(f"Both reported in the same campus zone ({zone_a.replace('_', ' ').title()})")
        elif seq_ratio >= 0.55:
            score = round(seq_ratio * 90.0, 1)
            reasons.append(f"Similar location names: '{a}' and '{b}'")
        else:
            score = round(max(18.0, seq_ratio * 58.0), 1)

        if not reasons:
            reasons.append(f"Different campus zones ({a} vs {b})")

        return score, reasons
