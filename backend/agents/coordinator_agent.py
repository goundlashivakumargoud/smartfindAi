"""
Matching Coordinator Agent for SmartFind AI.
Orchestrates all 10 specialized agents through typed AgentResult contracts:
1. ImageRecognitionAgent
2. VisualSimilarityAgent
3. DescriptionAnalysisAgent
4. LocationAgent (LocationIntelligenceAgent)
5. TimeAgent (TimeAnalysisAgent)
6. DuplicateDetectionAgent
7. TrustSpamDetectionAgent
8. MatchingCoordinatorAgent (this coordinator)
9. OwnershipVerificationAgent
10. NotificationAgent
"""
import json
from typing import Dict, List, Optional
from .image_recognition_agent import ImageRecognitionAgent
from .visual_similarity_agent import VisualSimilarityAgent
from .description_matching_agent import DescriptionAnalysisAgent
from .location_agent import LocationAgent
from .time_agent import TimeAgent
from .duplicate_detection_agent import DuplicateDetectionAgent
from .trust_spam_agent import TrustSpamDetectionAgent
from .ownership_verification_agent import OwnershipVerificationAgent
from .notification_agent import NotificationAgent


class MatchingCoordinatorAgent:
    """Central orchestrator for SmartFind AI's 10-agent collaboration pipeline."""

    name = "Matching Coordinator Agent"

    def __init__(self):
        self.image_recognition_agent = ImageRecognitionAgent()
        self.visual_similarity_agent = VisualSimilarityAgent()
        self.description_agent = DescriptionAnalysisAgent()
        self.location_agent = LocationAgent()
        self.time_agent = TimeAgent()
        self.duplicate_agent = DuplicateDetectionAgent()
        self.trust_spam_agent = TrustSpamDetectionAgent()
        self.verification_agent = OwnershipVerificationAgent()
        self.notification_agent = NotificationAgent()

    def analyze_image(self, image_path: str) -> Dict:
        return self.image_recognition_agent.analyze_path(image_path)

    def analyze_image_bytes(self, raw_bytes: bytes, filename: str = "upload.png") -> Dict:
        return self.image_recognition_agent.analyze_bytes(raw_bytes, filename)

    def evaluate_trust(self, report: Dict) -> Dict:
        res = self.trust_spam_agent.evaluate(report)
        return {
            "trust_score": res.score,
            "is_suspicious": res.details.get("is_suspicious", False),
            "flags": res.details.get("flags", []),
            "reasons": res.reasons,
        }

    def detect_duplicates(self, conn, item_type: str, candidate: Dict, threshold: float = 72.0) -> List[Dict]:
        res = self.duplicate_agent.check(conn, item_type, candidate, threshold=threshold)
        return res.details.get("duplicates", [])

    def evaluate_pair(self, lost_item: Dict, found_item: Dict) -> Dict:
        """Coordinate Image, Description, Location, and Time agents via typed AgentResults."""
        lost_vis = _parse_json(lost_item.get("visual_features_json"), {})
        found_vis = _parse_json(found_item.get("visual_features_json"), {})

        vis_res = self.visual_similarity_agent.compare(lost_vis, found_vis)
        desc_res = self.description_agent.analyze(lost_item, found_item)
        location_score, loc_reasons = self.location_agent.compare(
            lost_item.get("lost_location", ""),
            found_item.get("found_location", ""),
        )
        time_score, time_reasons = self.time_agent.compare(
            lost_item.get("lost_date", ""),
            found_item.get("found_date", ""),
        )

        text_score = float(desc_res.score or 0.0)
        loc_time_score = round((0.55 * location_score) + (0.45 * time_score), 1)

        if vis_res.score is not None:
            confidence = (
                (0.35 * vis_res.score)
                + (0.40 * text_score)
                + (0.14 * location_score)
                + (0.11 * time_score)
            )
            used_image_score = vis_res.score
        else:
            confidence = (
                (0.62 * text_score)
                + (0.21 * location_score)
                + (0.17 * time_score)
            )
            used_image_score = 0.0

        confidence = round(min(99.0, max(0.0, confidence)), 1)

        reasons = []
        if vis_res.score is not None:
            reasons.extend(vis_res.reasons)
        reasons.extend(desc_res.reasons)
        reasons.extend(loc_reasons)
        reasons.extend(time_reasons)

        return {
            "lost_item_id": lost_item["id"],
            "found_item_id": found_item["id"],
            "confidence_score": confidence,
            "image_score": round(used_image_score, 1),
            "text_score": round(text_score, 1),
            "location_score": round(location_score, 1),
            "time_score": round(time_score, 1),
            "location_time_score": loc_time_score,
            "reasons": reasons,
            "agent_trace": [
                vis_res.to_dict(),
                desc_res.to_dict(),
                {"agent_name": "Location Intelligence Agent", "score": location_score, "reasons": loc_reasons},
                {"agent_name": "Time Analysis Agent", "score": time_score, "reasons": time_reasons},
            ],
        }

    def run_matching_scan(
        self,
        conn,
        target_type: Optional[str] = None,
        target_id: Optional[int] = None,
        min_score: float = 48.0,
    ) -> List[Dict]:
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
                    if existing["status"] == "dismissed":
                        continue
                    conn.execute(
                        """
                        UPDATE potential_matches
                        SET confidence_score = ?, image_score = ?, text_score = ?,
                            location_score = ?, time_score = ?, location_time_score = ?, reasons_json = ?
                        WHERE id = ?
                        """,
                        (
                            evaluation["confidence_score"],
                            evaluation["image_score"],
                            evaluation["text_score"],
                            evaluation["location_score"],
                            evaluation["time_score"],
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
                        (lost_item_id, found_item_id, confidence_score, image_score, text_score, location_score, time_score, location_time_score, reasons_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            lost_dict["id"],
                            found_dict["id"],
                            evaluation["confidence_score"],
                            evaluation["image_score"],
                            evaluation["text_score"],
                            evaluation["location_score"],
                            evaluation["time_score"],
                            evaluation["location_time_score"],
                            reasons_json,
                        ),
                    )
                    match_id = cursor.lastrowid

                if evaluation["confidence_score"] >= 55.0:
                    conn.execute(
                        "UPDATE lost_items SET status = 'matched' WHERE id = ? AND status = 'open'",
                        (lost_dict["id"],),
                    )
                    conn.execute(
                        "UPDATE found_items SET status = 'matched' WHERE id = ? AND status = 'open'",
                        (found_dict["id"],),
                    )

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


CoordinatorAgent = MatchingCoordinatorAgent


def _parse_json(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default
