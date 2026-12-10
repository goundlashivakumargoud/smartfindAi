"""
Duplicate Detection Agent for SmartFind AI.
Compares a newly submitted lost or found report against existing open reports
of the same type to prevent duplicate spam or accidental double submissions.
"""
import json
from typing import Dict, List
from .base_agent import AgentResult
from .visual_similarity_agent import VisualSimilarityAgent
from .description_matching_agent import DescriptionAnalysisAgent
from .location_agent import LocationAgent
from .time_agent import TimeAgent


class DuplicateDetectionAgent:
    """Identifies probable duplicate reports before insertion."""

    name = "Duplicate Detection Agent"

    def __init__(self):
        self.visual_agent = VisualSimilarityAgent()
        self.desc_agent = DescriptionAnalysisAgent()
        self.loc_agent = LocationAgent()
        self.time_agent = TimeAgent()

    def check(self, conn, item_type: str, candidate: Dict, threshold: float = 72.0) -> AgentResult:
        table = "lost_items" if item_type == "lost" else "found_items"
        loc_col = "lost_location" if item_type == "lost" else "found_location"
        date_col = "lost_date" if item_type == "lost" else "found_date"

        rows = conn.execute(
            f"SELECT * FROM {table} WHERE status IN ('open', 'matched') ORDER BY id DESC"
        ).fetchall()

        cand_vis = candidate.get("visual_features") or {}
        duplicates: List[Dict] = []

        for row in rows:
            existing = dict(row)
            text_score, text_reasons = self.desc_agent.compare(candidate, existing)
            loc_score, loc_reasons = self.loc_agent.compare(candidate.get(loc_col, ""), existing.get(loc_col, ""))
            time_score, time_reasons = self.time_agent.compare(
                candidate.get(date_col, ""), existing.get(date_col, ""), same_type_check=True
            )
            try:
                existing_vis = json.loads(existing.get("visual_features_json") or "{}")
            except Exception:
                existing_vis = {}
            vis_res = self.visual_agent.compare(cand_vis, existing_vis)

            if vis_res.score is not None:
                sim = (0.25 * vis_res.score) + (0.45 * text_score) + (0.15 * loc_score) + (0.15 * time_score)
            else:
                sim = (0.60 * text_score) + (0.22 * loc_score) + (0.18 * time_score)

            sim = round(sim, 1)
            if sim >= threshold:
                duplicates.append(
                    {
                        "id": existing["id"],
                        "item_name": existing["item_name"],
                        "category": existing["category"],
                        "location": existing[loc_col],
                        "date": existing[date_col],
                        "similarity_score": sim,
                        "reasons": (text_reasons + loc_reasons + time_reasons)[:3],
                    }
                )

        duplicates.sort(key=lambda d: d["similarity_score"], reverse=True)
        top_score = duplicates[0]["similarity_score"] if duplicates else 0.0
        return AgentResult(
            agent_name=self.name,
            score=top_score,
            reasons=[f"Found {len(duplicates)} potential duplicate(s)."] if duplicates else ["No duplicate reports detected."],
            details={"duplicates": duplicates[:3]},
        )
