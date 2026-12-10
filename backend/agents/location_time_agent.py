"""
Legacy compatibility wrapper combining LocationAgent and TimeAgent.
"""
from typing import Dict, List, Tuple
from .location_agent import LocationAgent
from .time_agent import TimeAgent


class LocationTimeAgent:
    """Combines LocationAgent and TimeAgent for backward compatibility."""

    name = "Location & Time Agent"

    def __init__(self):
        self.location_agent = LocationAgent()
        self.time_agent = TimeAgent()

    def compare(self, lost_item: Dict, found_item: Dict) -> Tuple[float, List[str]]:
        loc_score, loc_reasons = self.location_agent.compare(
            lost_item.get("lost_location", ""),
            found_item.get("found_location", ""),
        )
        time_score, time_reasons = self.time_agent.compare(
            lost_item.get("lost_date", ""),
            found_item.get("found_date", ""),
        )
        combined = round((0.55 * loc_score) + (0.45 * time_score), 1)
        return combined, loc_reasons + time_reasons
