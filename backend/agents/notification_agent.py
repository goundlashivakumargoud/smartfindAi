"""
Notification Agent for SmartFind AI.
Creates persistent notifications in SQLite for potential matches, ownership claim
updates, recovery milestones, and campus-wide announcements.
"""
from typing import Dict, Optional


class NotificationAgent:
    """Manages user and campus notifications in the SQLite database."""

    name = "Notification Agent"

    def notify_potential_match(
        self,
        conn,
        match_id: int,
        lost_item: Dict,
        found_item: Dict,
        confidence_score: float,
    ) -> None:
        """Notify both lost-item and found-item owners (if registered users) about a match."""
        targets = []
        if lost_item.get("user_id"):
            targets.append(
                (
                    lost_item["user_id"],
                    f"Potential Match Found ({confidence_score}%)",
                    (
                        f"SmartFind AI found a potential match for your lost '{lost_item['item_name']}': "
                        f"'{found_item['item_name']}' reported near {found_item['found_location']}. "
                        "Similarity scores are advisory—please complete ownership verification."
                    ),
                )
            )
        if found_item.get("user_id") and found_item.get("user_id") != lost_item.get("user_id"):
            targets.append(
                (
                    found_item["user_id"],
                    f"Potential Match for Found Item ({confidence_score}%)",
                    (
                        f"A lost report ('{lost_item['item_name']}') may match the '{found_item['item_name']}' "
                        "you reported. Watch for an ownership verification claim."
                    ),
                )
            )

        for user_id, title, message in targets:
            existing = conn.execute(
                "SELECT id FROM notifications WHERE user_id = ? AND match_id = ? AND type = 'match'",
                (user_id, match_id),
            ).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO notifications (user_id, match_id, type, title, message)
                    VALUES (?, ?, 'match', ?, ?)
                    """,
                    (user_id, match_id, title, message),
                )

    def notify_claim_event(
        self,
        conn,
        user_id: Optional[int],
        claim_id: int,
        title: str,
        message: str,
        notif_type: str = "claim",
        match_id: Optional[int] = None,
    ) -> None:
        """Create a claim or recovery notification for a specific user."""
        if not user_id:
            return
        conn.execute(
            """
            INSERT INTO notifications (user_id, match_id, claim_id, type, title, message)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, match_id, claim_id, notif_type, title, message),
        )

    def create_announcement(self, conn, title: str, message: str) -> int:
        """Broadcast an important campus announcement (user_id IS NULL)."""
        cursor = conn.execute(
            """
            INSERT INTO notifications (user_id, type, title, message)
            VALUES (NULL, 'announcement', ?, ?)
            """,
            (title, message),
        )
        return cursor.lastrowid
