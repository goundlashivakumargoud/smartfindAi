"""
Description Analysis Agent for SmartFind AI.
Compares item names, categories, colors, brands, visible characteristics, and
campus synonyms; also parses natural-language search queries.
"""
import re
from difflib import SequenceMatcher
from typing import Dict, List, Set, Tuple
from .base_agent import AgentResult
from .location_agent import detect_campus_zone


STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "was", "it", "my", "this", "that", "near",
    "around", "inside", "lost", "found", "item", "please", "help", "left",
    "yesterday", "today", "anyone", "see", "saw", "find", "search",
}

KNOWN_COLORS = {
    "black", "white", "silver", "gray", "grey", "navy", "blue", "red", "green",
    "yellow", "gold", "orange", "brown", "purple", "pink", "beige", "matte",
}

KNOWN_BRANDS = {
    "apple", "sony", "samsung", "dell", "hp", "lenovo", "asus", "nike", "adidas",
    "hydro", "hydroflask", "yeti", "casio", "canon", "jbl", "bose", "logitech", "anker",
}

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
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _expand_synonyms(tokens: Set[str]) -> Set[str]:
    expanded = set(tokens)
    for idx, group in enumerate(SYNONYM_GROUPS):
        if tokens & group:
            expanded.add(f"syn_{idx}")
    return expanded


def parse_natural_language_query(query: str) -> Dict:
    """Extract structured search intents (keywords, type, zone, colors) from natural-language text."""
    lower = (query or "").lower()
    item_type_hint = None
    if re.search(r"\b(lost|missing|misplaced)\b", lower) and not re.search(r"\bfound\b", lower):
        item_type_hint = "lost"
    elif re.search(r"\bfound\b", lower) and not re.search(r"\blost\b", lower):
        item_type_hint = "found"

    zone_hint = detect_campus_zone(lower)
    tokens = _tokenize(lower)
    expanded = _expand_synonyms(tokens)
    return {
        "tokens": tokens,
        "expanded": expanded,
        "item_type_hint": item_type_hint,
        "zone_hint": zone_hint,
    }


class DescriptionAnalysisAgent:
    """Analyzes item names, descriptions, colors, brands, and categories."""

    name = "Description Analysis Agent"

    def analyze(self, lost_item: Dict, found_item: Dict) -> AgentResult:
        reasons: List[str] = []

        lost_cat = (lost_item.get("category") or "").strip().lower()
        found_cat = (found_item.get("category") or "").strip().lower()

        if lost_cat and found_cat and lost_cat == found_cat:
            category_sim = 1.0
            reasons.append(f"Exact category match: {lost_item.get('category')}")
        elif lost_cat and found_cat and (lost_cat in found_cat or found_cat in lost_cat):
            category_sim = 0.7
            reasons.append(f"Related categories: {lost_item.get('category')} / {found_item.get('category')}")
        else:
            category_sim = 0.15

        lost_name = (lost_item.get("item_name") or "").strip().lower()
        found_name = (found_item.get("item_name") or "").strip().lower()
        name_seq = SequenceMatcher(None, lost_name, found_name).ratio()

        lost_name_tokens = _expand_synonyms(_tokenize(lost_name))
        found_name_tokens = _expand_synonyms(_tokenize(found_name))
        name_jaccard = len(lost_name_tokens & found_name_tokens) / max(len(lost_name_tokens | found_name_tokens), 1)
        name_sim = max(name_seq, name_jaccard)

        lost_all_tokens = _tokenize(f"{lost_name} {lost_item.get('description', '')}")
        found_all_tokens = _tokenize(f"{found_name} {found_item.get('description', '')}")
        shared_raw = sorted(lost_all_tokens & found_all_tokens)

        shared_colors = sorted((lost_all_tokens & found_all_tokens) & KNOWN_COLORS)
        shared_brands = sorted((lost_all_tokens & found_all_tokens) & KNOWN_BRANDS)

        lost_expanded = _expand_synonyms(lost_all_tokens)
        found_expanded = _expand_synonyms(found_all_tokens)
        keyword_jaccard = len(lost_expanded & found_expanded) / max(len(lost_expanded | found_expanded), 1)

        desc_seq = SequenceMatcher(
            None,
            (lost_item.get("description") or "").lower(),
            (found_item.get("description") or "").lower(),
        ).ratio()

        if shared_brands:
            reasons.append(f"Matching brand(s): {', '.join(shared_brands)}")
        if shared_colors:
            reasons.append(f"Matching described color(s): {', '.join(shared_colors)}")
        if shared_raw:
            reasons.append(f"Matching keywords: {', '.join(shared_raw[:6])}")

        shared_syns = [t for t in (lost_expanded & found_expanded) if t.startswith("syn_")]
        if shared_syns and not shared_raw:
            reasons.append("Matched related item terminology across descriptions")

        # Bonus for shared brand/color
        entity_bonus = 0.05 * len(shared_brands) + 0.03 * len(shared_colors)
        combined = (0.24 * category_sim) + (0.34 * name_sim) + (0.32 * keyword_jaccard) + (0.10 * desc_seq) + min(0.12, entity_bonus)
        score = round(min(100.0, combined * 100.0), 1)

        if not reasons:
            reasons.append(f"Textual similarity score of {score}% across name and description")

        return AgentResult(
            agent_name=self.name,
            score=score,
            reasons=reasons,
            details={
                "shared_keywords": shared_raw[:10],
                "shared_brands": shared_brands,
                "shared_colors": shared_colors,
            },
        )

    def compare(self, lost_item: Dict, found_item: Dict) -> Tuple[float, List[str]]:
        """Backward-compatible tuple interface."""
        res = self.analyze(lost_item, found_item)
        return float(res.score or 0.0), res.reasons


# Backward-compatible class name alias
DescriptionMatchingAgent = DescriptionAnalysisAgent
