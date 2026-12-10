"""
Description Matching Agent for SmartFind AI.
Compares item names, categories, and text descriptions using keyword extraction,
campus synonym expansion, and fuzzy sequence similarity.
"""
import re
from difflib import SequenceMatcher
from typing import Dict, List, Set, Tuple


STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "was", "it", "my", "this", "that", "near",
    "around", "inside", "lost", "found", "item", "please", "help", "left",
}

# Campus item synonyms to help match slightly different wording
SYNONYM_GROUPS = [
    {"earbuds", "airpods", "earphones", "headphones", "headset"},
    {"backpack", "bag", "rucksack", "knapsack", "schoolbag"},
    {"laptop", "notebook", "macbook", "chromebook", "ultrabook"},
    {"phone", "smartphone", "iphone", "mobile", "android", "cellphone"},
    {"bottle", "flask", "hydroflask", "thermos", "tumbler"},
    {"wallet", "purse", "cardholder", "pouch"},
    {"keys", "keychain", "keyfob", "lanyard"},
    {"id", "card", "badge", "studentcard", "smartcard"},
    {"charger", "adapter", "cable", "powerbank"},
    {"glasses", "spectacles", "sunglasses", "eyewear"},
    {"umbrella", "parasol"},
    {"calculator", "calc"},
]


def _tokenize(text: str) -> Set[str]:
    """Lowercase, strip punctuation, and filter common stopwords."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _expand_synonyms(tokens: Set[str]) -> Set[str]:
    """Expand tokens with canonical campus synonym group markers."""
    expanded = set(tokens)
    for idx, group in enumerate(SYNONYM_GROUPS):
        if tokens & group:
            expanded.add(f"syn_{idx}")
    return expanded


class DescriptionMatchingAgent:
    """Compares item names, categories, and descriptions to find semantic overlap."""

    name = "Description Matching Agent"

    def compare(self, lost_item: Dict, found_item: Dict) -> Tuple[float, List[str]]:
        """Return (score_0_to_100, list of match reason strings)."""
        reasons: List[str] = []

        lost_cat = (lost_item.get("category") or "").strip().lower()
        found_cat = (found_item.get("category") or "").strip().lower()

        # 1. Category alignment (0..1)
        if lost_cat and found_cat and lost_cat == found_cat:
            category_sim = 1.0
            reasons.append(f"Exact category match: {lost_item.get('category')}")
        elif lost_cat and found_cat and (lost_cat in found_cat or found_cat in lost_cat):
            category_sim = 0.7
            reasons.append(f"Related categories: {lost_item.get('category')} / {found_item.get('category')}")
        else:
            category_sim = 0.15

        # 2. Item name comparison (token overlap + fuzzy similarity)
        lost_name = (lost_item.get("item_name") or "").strip().lower()
        found_name = (found_item.get("item_name") or "").strip().lower()
        name_seq = SequenceMatcher(None, lost_name, found_name).ratio()

        lost_name_tokens = _expand_synonyms(_tokenize(lost_name))
        found_name_tokens = _expand_synonyms(_tokenize(found_name))
        name_jaccard = (
            len(lost_name_tokens & found_name_tokens) / max(len(lost_name_tokens | found_name_tokens), 1)
        )
        name_sim = max(name_seq, name_jaccard)

        # 3. Full description + name keyword overlap
        lost_all_tokens = _tokenize(f"{lost_name} {lost_item.get('description', '')}")
        found_all_tokens = _tokenize(f"{found_name} {found_item.get('description', '')}")
        shared_raw_keywords = sorted(lost_all_tokens & found_all_tokens)

        lost_expanded = _expand_synonyms(lost_all_tokens)
        found_expanded = _expand_synonyms(found_all_tokens)
        keyword_jaccard = len(lost_expanded & found_expanded) / max(len(lost_expanded | found_expanded), 1)

        desc_seq = SequenceMatcher(
            None,
            (lost_item.get("description") or "").lower(),
            (found_item.get("description") or "").lower(),
        ).ratio()

        if shared_raw_keywords:
            reasons.append(f"Matching keywords: {', '.join(shared_raw_keywords[:6])}")

        # Check synonym group matches even if exact words differed
        shared_syns = [
            t for t in (lost_expanded & found_expanded) if t.startswith("syn_")
        ]
        if shared_syns and not shared_raw_keywords:
            reasons.append("Matched related item terminology across descriptions")

        # Weighted score
        combined = (0.25 * category_sim) + (0.35 * name_sim) + (0.30 * keyword_jaccard) + (0.10 * desc_seq)
        score = round(min(100.0, combined * 100.0), 1)

        if not reasons:
            reasons.append(f"Textual similarity score of {score}% across name and description")

        return score, reasons
