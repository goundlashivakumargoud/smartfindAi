"""
Coordinator Agent for SmartFind AI.
Orchestrates all specialized agents (Image Intelligence, Description Matching,
Location & Time, Ownership Verification, and Notification) and produces
a ranked list of potential matches stored in SQLite.
"""
import json
from typing import Dict, List, Optional
from .image_intelligence_agent import ImageIntelligenceAgent
from .description_matching_agent import DescriptionMatchingAgent
from .location_time_agent import LocationTimeAgent
from .ownership_verification_agent import OwnershipVerificationAgent
from .notification_agent import NotificationAgent


class CoordinatorAgent:
    """Central orchestrator for SmartFind AI's multi-agent matching workflow."""

    name = "Coordinator Agent"

    def __init__(self):
        self.image_agent = ImageIntelligenceAgent()
        self.description_agent = DescriptionMatchingAgent()
        self.location_time_agent = LocationTimeAgent()
        self.verification_agent = OwnershipVerificationAgent()
        self.notification_agent = NotificationAgent()

    def analyze_image(self, image_path: str) -> Dict:
        """Delegate visual feature extraction to Image Intelligence Agent."""
        return self.image_agent.analyze_image(image_path)

    def evaluate_pair(self, lost_item: Dict, found_item: Dict) -> Dict:
        """
        Coordinate Image, Description, and Location/Time agents on one lost/found pair.
        Combines scores with dynamic weighting depending on photo availability.
        """
        lost_vis = _parse_json(lost_item.get("visual_features_json"), {})
        found_vis = _parse_json(found_item.get("visual_features_json"), {})

        image_score, image_reasons = self.image_agent.compare_images(lost_vis, found_vis)
        text_score, text_reasons = self.description_agent.compare(lost_item, found_item)
        loc_time_score, loc_time_reasons = self.location_time_agent.compare(lost_item, found_item)

        if image_score is not None:
            # All 3 signals available
            confidence = (0.35 * image_score) + (0.40 * text_score) + (0.25 * loc_time_score)
            used_image_score = image_score
        else:
            # Fallback weighting when one or both items have no photo
            confidence = (0.62 * text_score) + (0.38 * loc_time_score)
            used_image_score = 0.0

        confidence = round(min(99.0, max(0.0, confidence)), 1)

        reasons = []
        if image_score is not None:
            reasons.extend(image_reasons)
        reasons.extend(text_reasons)
        reasons.extend(loc_time_reasons)

        return {
            "lost_item_id": lost_item["id"],
            "found_item_id": found_item["id"],
            "confidence_score": confidence,
            "image_score": round(used_image_score, 1),
            "text_score": round(text_score, 1),
            "location_time_score": round(loc_time_score, 1),
            "reasons": reasons,
        }

    def run_matching_scan(
        self,
        conn,
        target_type: Optional[str] = None,
        target_id: Optional[int] = None,
        min_score: float = 48.0,
    ) -> List[Dict]:
        """
        Run multi-agent matching across active lost & found items (or around one item),
        persist ranked matches in SQLite, and notify users for strong matches.
        """
        if target_type == "lost" and target_id:
            lost_rows = conn.execute(
                "SELECT * FROM lost_items WHERE id = ? AND status IN ('open', 'matched')",
                (target_id,),
            ).fetchall()
            found_rows = conn.execute(
                "SELECT * FROM found_items WHERE status IN ('open', 'matched')"
            ).fetchall()
        elif target_type == "found" and target_id:
            lost_rows = conn.execute(
                "SELECT * FROM lost_items WHERE status IN ('open', 'matched')"
            ).fetchall()
            found_rows = conn.execute(
                "SELECT * FROM found_items WHERE id = ? AND status IN ('open', 'matched')",
                (target_id,),
            ).fetchall()
        else:
            lost_rows = conn.execute(
                "SELECT * FROM lost_items WHERE status IN ('open', 'matched')"
            ).fetchall()
            found_rows = conn.execute(
                "SELECT * FROM found_items WHERE status IN ('open', 'matched')"
            ).fetchall()

        results: List[Dict] = []

        for lost_row in lost_rows:
            lost_dict = dict(lost_row)
            for found_row in found_rows:
                found_dict = dict(found_row)
                evaluation = self.evaluate_pair(lost_dict, found_dict)
                if evaluation["confidence_score"] < min_score:
                    continue

                reasons_json = json.dumps(evaluation["reasons"])
                existing = conn.execute(
                    "SELECT id, status FROM potential_matches WHERE lost_item_id = ? AND found_item_id = ?",
                    (lost_dict["id"], found_dict["id"]),
                ).fetchone()

                if existing:
                    # Preserve dismissed/verified/claimed states while refreshing scores
                    if existing["status"] == "dismissed":
                        continue
                    conn.execute(
                        """
                        UPDATE potential_matches
                        SET confidence_score = ?, image_score = ?, text_score = ?,
                            location_time_score = ?, reasons_json = ?
                        WHERE id = ?
                        """,
                        (
                            evaluation["confidence_score"],
                            evaluation["image_score"],
                            evaluation["text_score"],
                            evaluation["location_time_score"],
                            reasons_json,
                            existing["id"],
                        ),
                    )
                    match_id = existing["id"]
                else:
                    cursor = conn.execute(
                        """
                        INSERT INTO potential_matches
                        (lost_item_id, found_item_id, confidence_score, image_score, text_score, location_time_score, reasons_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            lost_dict["id"],
                            found_dict["id"],
                            evaluation["confidence_score"],
                            evaluation["image_score"],
                            evaluation["text_score"],
                            evaluation["location_time_score"],
                            reasons_json,
                        ),
                    )
                    match_id = cursor.lastrowid

                # Mark items as 'matched' when confidence is strong (>= 55%)
                if evaluation["confidence_score"] >= 55.0:
                    conn.execute(
                        "UPDATE lost_items SET status = 'matched' WHERE id = ? AND status = 'open'",
                        (lost_dict["id"],),
                    )
                    conn.execute(
                        "UPDATE found_items SET status = 'matched' WHERE id = ? AND status = 'open'",
                        (found_dict["id"],),
                    )

                # Notify involved users when confidence >= 50%
                if evaluation["confidence_score"] >= 50.0:
                    self.notification_agent.notify_potential_match(
                        conn,
                        match_id,
                        lost_dict,
                        found_dict,
                        evaluation["confidence_score"],
                    )

                evaluation["id"] = match_id
                results.append(evaluation)

        conn.commit()
        results.sort(key=lambda x: x["confidence_score"], reverse=True)
        return results


def _parse_json(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default
