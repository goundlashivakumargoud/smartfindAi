"""
Time Agent for SmartFind AI.
Evaluates chronological consistency and time differences between lost and found reports.
"""
from datetime import datetime
from typing import List, Optional, Tuple


def _parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(date_str.strip()[:10], fmt)
        except ValueError:
            continue
    return None


class TimeAgent:
    """Dedicated agent that evaluates date proximity and chronological plausibility."""

    name = "Time Agent"

    def compare(self, lost_date: str, found_date: str, same_type_check: bool = False) -> Tuple[float, List[str]]:
        """
        Compare two dates and return (score_0_to_100, reasons).
        When same_type_check=True (for duplicate detection), symmetry is used.
        """
        reasons: List[str] = []
        dt_a = _parse_date(lost_date)
        dt_b = _parse_date(found_date)

        if not dt_a or not dt_b:
            return 50.0, ["Date comparison used neutral baseline."]

        diff_days = (dt_b - dt_a).days

        if same_type_check:
            abs_diff = abs(diff_days)
            if abs_diff == 0:
                return 100.0, ["Reported on the exact same date"]
            if abs_diff <= 2:
                return 88.0, [f"Reported within {abs_diff} day(s) of each other"]
            if abs_diff <= 7:
                return 68.0, [f"Reported within {abs_diff} days of each other"]
            return 30.0, [f"Reported {abs_diff} days apart"]

        if diff_days == 0:
            score = 100.0
            reasons.append("Found on the exact same day it was reported lost")
        elif 1 <= diff_days <= 2:
            score = 92.0
            reasons.append(f"Found {diff_days} day(s) after being lost")
        elif 3 <= diff_days <= 7:
            score = 78.0
            reasons.append(f"Found within {diff_days} days of the lost date")
        elif 8 <= diff_days <= 21:
            score = 55.0
            reasons.append(f"Found {diff_days} days after the lost date")
        elif diff_days > 21:
            score = 32.0
            reasons.append(f"Found {diff_days} days after the lost date")
        elif -2 <= diff_days < 0:
            score = 45.0
            reasons.append("Dates are within a 2-day window")
        else:
            score = 10.0
            reasons.append(f"Timeline mismatch: found date is {abs(diff_days)} days before lost date")

        return score, reasons
