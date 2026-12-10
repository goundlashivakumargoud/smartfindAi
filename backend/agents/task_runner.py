"""
Retryable Agent Task Runner & Unclaimed Item Reminder Automation for SmartFind AI.
Persists background automation jobs in agent_tasks with safe retry tracking.
"""
import json
from datetime import datetime, timedelta, timezone
from typing import Dict, List


class AgentTaskRunner:
    """Executes and retries queued multi-agent tasks safely."""

    def enqueue(self, conn, task_type: str, payload: Dict = None, max_attempts: int = 3) -> int:
        cursor = conn.execute(
            """
            INSERT INTO agent_tasks (task_type, payload_json, status, attempts, max_attempts)
            VALUES (?, ?, 'pending', 0, ?)
            """,
            (task_type, json.dumps(payload or {}), max_attempts),
        )
        return cursor.lastrowid

    def process_pending(self, conn, coordinator) -> List[Dict]:
        rows = conn.execute(
            """
            SELECT * FROM agent_tasks
            WHERE status IN ('pending', 'retrying') AND attempts < max_attempts
            ORDER BY id ASC
            LIMIT 25
            """
        ).fetchall()

        processed = []
        for task in rows:
            tid = task["id"]
            attempts = task["attempts"] + 1
            conn.execute("UPDATE agent_tasks SET status = 'running', attempts = ? WHERE id = ?", (attempts, tid))
            try:
                payload = json.loads(task["payload_json"] or "{}")
                if task["task_type"] == "matching_scan":
                    matches = coordinator.run_matching_scan(
                        conn,
                        target_type=payload.get("target_type"),
                        target_id=payload.get("target_id"),
                    )
                    res_data = {"matches_evaluated": len(matches)}
                elif task["task_type"] == "unclaimed_reminder_sweep":
                    sent = self.run_unclaimed_reminders(
                        conn,
                        coordinator.notification_agent,
                        days_threshold=int(payload.get("days_threshold", 7)),
                    )
                    res_data = {"reminders_sent": sent}
                elif task["task_type"] == "simulate_fail_test":
                    raise RuntimeError("Simulated transient failure for retry test")
                else:
                    res_data = {"note": "No-op task completed"}

                conn.execute(
                    """
                    UPDATE agent_tasks
                    SET status = 'completed', result_json = ?, last_error = '', completed_at = datetime('now')
                    WHERE id = ?
                    """,
                    (json.dumps(res_data), tid),
                )
                processed.append({"id": tid, "task_type": task["task_type"], "status": "completed", "attempts": attempts})
            except Exception as exc:
                next_status = "retrying" if attempts < task["max_attempts"] else "failed"
                conn.execute(
                    "UPDATE agent_tasks SET status = ?, last_error = ? WHERE id = ?",
                    (next_status, str(exc), tid),
                )
                processed.append({"id": tid, "task_type": task["task_type"], "status": next_status, "attempts": attempts, "error": str(exc)})

        conn.commit()
        return processed

    def run_unclaimed_reminders(self, conn, notification_agent, days_threshold: int = 7) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days_threshold)).strftime("%Y-%m-%d")
        sent_count = 0

        for table, date_col, label in [
            ("lost_items", "lost_date", "lost"),
            ("found_items", "found_date", "found"),
        ]:
            rows = conn.execute(
                f"""
                SELECT id, user_id, item_name, {date_col} AS report_date
                FROM {table}
                WHERE status = 'open' AND user_id IS NOT NULL AND {date_col} <= ?
                """,
                (cutoff,),
            ).fetchall()

            for r in rows:
                prefs = notification_agent.get_user_preferences(conn, r["user_id"])
                if not prefs["reminder_enabled"]:
                    continue

                title = f"Unclaimed Item Reminder: {r['item_name']}"
                existing = conn.execute(
                    "SELECT id FROM notifications WHERE user_id = ? AND title = ?",
                    (r["user_id"], title),
                ).fetchone()
                if existing:
                    continue

                msg = (
                    f"Your {label} report '{r['item_name']}' (from {r['report_date']}) is still open. "
                    "Check the AI Matching Dashboard or Campus Map for new updates."
                )
                notification_agent.notify_claim_event(
                    conn,
                    r["user_id"],
                    None,
                    title,
                    msg,
                    notif_type="announcement",
                )
                sent_count += 1

        conn.commit()
        return sent_count
