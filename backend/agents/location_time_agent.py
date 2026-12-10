"""
Location and Time Agent for SmartFind AI.
Compares campus locations (using zone normalization + fuzzy matching) and
evaluates the chronological consistency between lost and found dates.
"""
from datetime import datetime
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple


# Common campus zones for grouping nearby buildings/rooms
CAMPUS_ZONES = {
    "library": ["library", "reading room", "study hall", "central library", "archive"],
    "engineering": ["engineering", "cs block", "computer science", "tech building", "lab", "workshop", "it block"],
    "science": ["science", "physics", "chemistry", "biology", "research center"],
    "cafeteria": ["cafeteria", "canteen", "food court", "dining", "coffee shop", "cafe"],
    "student_center": ["student union", "student center", "common room", "lounge", "quad", "plaza"],
    "sports": ["gym", "sports", "stadium", "basketball", "field", "pool", "athletic"],
    "hostel": ["hostel", "dorm", "residence", "dormitory"],
    "auditorium": ["auditorium", "seminar hall", "lecture hall", "amphitheater"],
    "parking": ["parking", "gate", "bus stop", "bike rack", "shuttle"],
}


def _detect_zone(location: str) -> Optional[str]:
    loc = (location or "").lower()
    for zone, keywords in CAMPUS_ZONES.items():
        if any(kw in loc for kw in keywords):
            return zone
    return None


def _parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(date_str.strip()[:10], fmt)
        except ValueError:
            continue
    return None


class LocationTimeAgent:
    """Evaluates spatial proximity on campus and temporal plausibility."""

    name = "Location & Time Agent"

    def compare(self, lost_item: Dict, found_item: Dict) -> Tuple[float, List[str]]:
        """Return (score_0_to_100, list of location/time reason strings)."""
        reasons: List[str] = []

        lost_loc = (lost_item.get("lost_location") or "").strip()
        found_loc = (found_item.get("found_location") or "").strip()

        # 1. Location comparison
        lost_lower = lost_loc.lower()
        found_lower = found_loc.lower()
        seq_ratio = SequenceMatcher(None, lost_lower, found_lower).ratio()
        lost_zone = _detect_zone(lost_loc)
        found_zone = _detect_zone(found_loc)

        if lost_lower and found_lower and (lost_lower == found_lower or lost_lower in found_lower or found_lower in lost_lower):
            loc_score = 98.0
            reasons.append(f"Same campus location reported: {lost_loc} / {found_loc}")
        elif lost_zone and found_zone and lost_zone == found_zone:
            loc_score = 86.0
            reasons.append(f"Both reported in the same campus zone ({lost_zone.replace('_', ' ').title()})")
        elif seq_ratio >= 0.55:
            loc_score = round(seq_ratio * 90.0, 1)
            reasons.append(f"Similar location names: '{lost_loc}' and '{found_loc}'")
        else:
            loc_score = round(max(20.0, seq_ratio * 60.0), 1)

        # 2. Date comparison
        lost_dt = _parse_date(lost_item.get("lost_date", ""))
        found_dt = _parse_date(found_item.get("found_date", ""))

        if lost_dt and found_dt:
            diff_days = (found_dt - lost_dt).days
            if diff_days == 0:
                time_score = 100.0
                reasons.append("Found on the exact same day it was reported lost")
            elif 1 <= diff_days <= 2:
                time_score = 92.0
                reasons.append(f"Found {diff_days} day(s) after being lost")
            elif 3 <= diff_days <= 7:
                time_score = 78.0
                reasons.append(f"Found within {diff_days} days of the lost date")
            elif 8 <= diff_days <= 21:
                time_score = 55.0
                reasons.append(f"Found {diff_days} days after the lost date")
            elif diff_days > 21:
                time_score = 32.0
            elif -2 <= diff_days < 0:
                # Allow minor user date entry discrepancy
                time_score = 45.0
                reasons.append("Dates are within a 2-day window")
            else:
                time_score = 10.0
                reasons.append(f"Timeline mismatch: found date is {abs(diff_days)} days before lost date")
        else:
            time_score = 50.0

        combined = round((0.55 * loc_score) + (0.45 * time_score), 1)
        if not reasons:
            reasons.append(f"Location & timeline compatibility evaluated at {combined}%")

        return combined, reasons
