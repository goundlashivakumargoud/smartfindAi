"""
Trust & Spam Detection Agent for SmartFind AI.
Evaluates incoming lost/found reports for spam links, scam patterns, gibberish,
and missing detail so administrators can moderate suspicious reports.
"""
import re
from typing import Dict, List
from .base_agent import AgentResult


SCAM_OR_SPAM_PATTERNS = [
    (re.compile(r"(?i)https?://|www\."), "Contains external URL/link"),
    (re.compile(r"(?i)\b(crypto|bitcoin|wire transfer|send money|western union|whatsapp me|telegram)\b"), "Contains suspicious payment/off-platform solicitation keyword"),
    (re.compile(r"(?i)\b(buy now|free money|click here|promo code|earn cash)\b"), "Contains promotional spam phrasing"),
    (re.compile(r"(.)\1{6,}"), "Contains excessive repeated character spam"),
]


class TrustSpamDetectionAgent:
    """Scores report trustworthiness and flags suspicious submissions."""

    name = "Trust & Spam Detection Agent"

    def evaluate(self, report: Dict) -> AgentResult:
        name = (report.get("item_name") or "").strip()
        desc = (report.get("description") or "").strip()
        combined = f"{name} {desc}".strip()

        score = 100.0
        flags: List[str] = []

        for pattern, label in SCAM_OR_SPAM_PATTERNS:
            if pattern.search(combined):
                score -= 35.0
                flags.append(label)

        words = re.findall(r"[a-zA-Z0-9]{2,}", desc)
        if len(words) < 3:
            score -= 20.0
            flags.append("Description is very brief (fewer than 3 words)")

        if len(name) < 3:
            score -= 15.0
            flags.append("Item name is unusually short")

        # Check all-caps shouting
        letters = [c for c in combined if c.isalpha()]
        if len(letters) >= 12 and sum(1 for c in letters if c.isupper()) / len(letters) > 0.85:
            score -= 15.0
            flags.append("Excessive uppercase text")

        score = round(max(0.0, min(100.0, score)), 1)
        is_suspicious = score < 65.0

        return AgentResult(
            agent_name=self.name,
            score=score,
            reasons=flags or ["Report passed automated trust and spam checks."],
            details={"is_suspicious": is_suspicious, "flags": flags},
        )
