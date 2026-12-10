"""
Ownership Verification Agent for SmartFind AI.
Generates non-leading private verification questions for claimants and prepares
advisory review notes for finders/administrators.
Never leaks private contact info, passwords, PINs, or ID numbers, and never
independently declares ownership.
"""
import re
from typing import Dict, List, Tuple


CATEGORY_QUESTIONS = {
    "Electronics": [
        "What is the exact brand, model, or storage/color variant if known?",
        "Describe any distinctive stickers, case color, scratches, or screen/keyboard marks.",
        "What wallpaper, lock-screen photo, or engraved/labeled accessory was on or with it (do NOT enter passwords or PINs)?",
        "Approximately where inside the reported building or room did you last place it?",
    ],
    "Bags & Backpacks": [
        "What brand, fabric texture, or zipper/strap details identify this bag?",
        "Name at least two specific items that were inside the pockets or main compartment.",
        "Are there any keychains, pins, patches, or luggage tags attached?",
        "Where specifically were you sitting or walking when you last had it?",
    ],
    "ID & Wallet": [
        "What color, material, and style (bi-fold, cardholder, zip) is the wallet/holder?",
        "List the types of cards or non-sensitive items inside (do NOT enter full card numbers, PINs, or government ID numbers).",
        "Is there a photo, receipt, sticker, or charm tucked inside?",
        "Where specifically on campus did you last use or see it?",
    ],
    "Keys": [
        "How many keys are on the ring and what types (room, bike, car, mailbox)?",
        "Describe the keychain, lanyard, tag color, or text on it.",
        "Were any small tools or fobs attached to the keyring?",
        "Which doorway, desk, or path did you pass through around the time it was lost?",
    ],
    "Books & Notes": [
        "What is the exact title, course name, or cover color/edition?",
        "Are there handwritten notes, bookmarks, sticky tabs, or your initials inside?",
        "Which page or section has notable markings or inserts?",
        "Which classroom seat, library table, or shelf were you using?",
    ],
    "Water Bottles & Accessories": [
        "What is the brand, capacity, lid style, and exact color?",
        "Describe any dents, stickers, or custom markings on the surface.",
        "Was there anything inside or attached (strap, sleeve, carabiner)?",
        "Which exact bench, lab table, or court area did you leave it near?",
    ],
}

DEFAULT_QUESTIONS = [
    "Describe two unique physical marks, labels, stickers, or signs of wear on the item.",
    "What specific accessories, contents, or packaging accompanied the item?",
    "Describe the exact spot where you last recall having the item.",
    "Why do you believe this found report corresponds to your lost item (do NOT share passwords, PINs, or ID numbers)?",
]

# Regex patterns to mask sensitive numbers/secrets if a user accidentally types them
SENSITIVE_PATTERNS = [
    (re.compile(r"(?i)\b(pin|passcode|password|pwd|cvv|otp)\s*[:=\-]?\s*\S+"), r"\1: [REDACTED]"),
    (re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?:[\s\-]?\d{4})?\b"), "[REDACTED-ID-NUMBER]"),
]


def sanitize_sensitive_text(text: str) -> Tuple[str, bool]:
    """Redact accidental PINs, passwords, or long ID/card numbers from user input."""
    cleaned = text or ""
    was_redacted = False
    for pattern, replacement in SENSITIVE_PATTERNS:
        new_text, count = pattern.subn(replacement, cleaned)
        if count > 0:
            was_redacted = True
            cleaned = new_text
    return cleaned, was_redacted


class OwnershipVerificationAgent:
    """Assists with structured private verification without exposing private secrets."""

    name = "Ownership Verification Agent"

    def generate_questions(self, lost_item: Dict, found_item: Dict) -> List[Dict]:
        """Generate non-leading verification questions tailored to the item's category."""
        category = found_item.get("category") or lost_item.get("category") or "Other"
        prompts = CATEGORY_QUESTIONS.get(category, DEFAULT_QUESTIONS)
        return [
            {"id": f"q{idx + 1}", "question": q}
            for idx, q in enumerate(prompts)
        ]

    def assist_review(
        self,
        lost_item: Dict,
        found_item: Dict,
        questions: List[Dict],
        answers: List[Dict],
    ) -> str:
        """
        Compare claimant answers against item reports to give an advisory summary
        for the reviewing administrator or finder. Never declares ownership autonomously.
        """
        found_text = f"{found_item.get('item_name', '')} {found_item.get('description', '')} {found_item.get('found_location', '')}".lower()
        found_tokens = set(re.findall(r"[a-z0-9]{3,}", found_text))

        answered_count = 0
        total_words = 0
        matched_clues = set()

        for ans in answers:
            val = (ans.get("answer") or "").strip()
            if val:
                answered_count += 1
                words = re.findall(r"[a-z0-9]{3,}", val.lower())
                total_words += len(words)
                for w in words:
                    if w in found_tokens:
                        matched_clues.add(w)

        detail_level = "Detailed" if total_words >= 18 else ("Moderate" if total_words >= 8 else "Brief")
        clue_text = ", ".join(sorted(matched_clues)[:6]) if matched_clues else "None directly overlapping text"

        return (
            f"Verification Assistant Summary: {answered_count}/{len(questions)} questions answered "
            f"({detail_level} responses, {total_words} descriptive terms). "
            f"Overlapping clues with found report: {clue_text}. "
            "Notice: This AI summary is strictly advisory and does NOT prove or declare ownership. "
            "An authorized finder or administrator must review and approve/reject this claim."
        )
