"""
Notification Agent for SmartFind AI.
Creates persistent in-app notifications in SQLite/PostgreSQL, respects user
notification preferences, and dispatches email alerts (SMTP or logged locally).
"""
import smtplib
from email.message import EmailMessage
from typing import Dict, Optional
from config import Config


class NotificationAgent:
    """Manages in-app notifications, user preferences, and email alert delivery."""

    name = "Notification Agent"

    def get_user_preferences(self, conn, user_id: Optional[int]) -> Dict[str, bool]:
        defaults = {"in_app_enabled": True, "email_enabled": True, "reminder_enabled": True}
        if not user_id:
            return defaults
        row = conn.execute(
            "SELECT in_app_enabled, email_enabled, reminder_enabled FROM notification_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return defaults
        return {
            "in_app_enabled": bool(row["in_app_enabled"]),
            "email_enabled": bool(row["email_enabled"]),
            "reminder_enabled": bool(row["reminder_enabled"]),
        }

    def send_email_alert(
        self,
        conn,
        recipient_email: str,
        subject: str,
        body: str,
        user_id: Optional[int] = None,
        ignore_preferences: bool = False,
    ) -> str:
        if not recipient_email:
            return "skipped"

        if user_id and not ignore_preferences:
            prefs = self.get_user_preferences(conn, user_id)
            if not prefs["email_enabled"]:
                return "opted_out"

        delivery_status = "logged_locally"
        if Config.SMTP_HOST and Config.SMTP_USER and Config.SMTP_PASSWORD:
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = Config.SMTP_FROM
                msg["To"] = recipient_email
                msg.set_content(body)

                with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=8) as server:
                    server.starttls()
                    server.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
                    server.send_message(msg)
                delivery_status = "sent_smtp"
            except Exception:
                delivery_status = "smtp_fallback_logged"

        conn.execute(
            """
            INSERT INTO email_logs (user_id, recipient_email, subject, body, delivery_status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, recipient_email, subject, body, delivery_status),
        )
        return delivery_status

    def notify_potential_match(
        self,
        conn,
        match_id: int,
        lost_item: Dict,
        found_item: Dict,
        confidence_score: float,
    ) -> None:
        targets = []
        if lost_item.get("user_id") or lost_item.get("contact_email"):
            targets.append(
                (
                    lost_item.get("user_id"),
                    lost_item.get("contact_email", ""),
                    f"Potential Match Found ({confidence_score}%)",
                    (
                        f"SmartFind AI found a potential match for your lost '{lost_item['item_name']}': "
                        f"'{found_item['item_name']}' reported near {found_item['found_location']}. "
                        "Similarity scores are advisory—please complete ownership verification."
                    ),
                )
            )
        if (found_item.get("user_id") or found_item.get("finder_contact")) and (
            found_item.get("user_id") != lost_item.get("user_id")
        ):
            targets.append(
                (
                    found_item.get("user_id"),
                    found_item.get("finder_contact", ""),
                    f"Potential Match for Found Item ({confidence_score}%)",
                    (
                        f"A lost report ('{lost_item['item_name']}') may match the '{found_item['item_name']}' "
                        "you reported. Watch for an ownership verification claim."
                    ),
                )
            )

        for user_id, email_addr, title, message in targets:
            if user_id:
                prefs = self.get_user_preferences(conn, user_id)
                existing = conn.execute(
                    "SELECT id FROM notifications WHERE user_id = ? AND match_id = ? AND type = 'match'",
                    (user_id, match_id),
                ).fetchone()
                if not existing:
                    if prefs["in_app_enabled"]:
                        conn.execute(
                            """
                            INSERT INTO notifications (user_id, match_id, type, title, message)
                            VALUES (?, ?, 'match', ?, ?)
                            """,
                            (user_id, match_id, title, message),
                        )
                    if "@" in (email_addr or ""):
                        self.send_email_alert(conn, email_addr, f"[SmartFind AI] {title}", message, user_id=user_id)

    def notify_claim_event(
        self,
        conn,
        user_id: Optional[int],
        claim_id: Optional[int],
        title: str,
        message: str,
        notif_type: str = "claim",
        match_id: Optional[int] = None,
        email_addr: Optional[str] = None,
    ) -> None:
        if not user_id:
            return
        prefs = self.get_user_preferences(conn, user_id)
        if prefs["in_app_enabled"]:
            conn.execute(
                """
                INSERT INTO notifications (user_id, match_id, claim_id, type, title, message)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, match_id, claim_id, notif_type, title, message),
            )
        if not email_addr:
            row = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
            email_addr = row["email"] if row else ""
        if email_addr and "@" in email_addr:
            self.send_email_alert(conn, email_addr, f"[SmartFind AI] {title}", message, user_id=user_id)

    def create_announcement(self, conn, title: str, message: str) -> int:
        cursor = conn.execute(
            """
            INSERT INTO notifications (user_id, type, title, message)
            VALUES (NULL, 'announcement', ?, ?)
            """,
            (title, message),
        )
        return cursor.lastrowid
