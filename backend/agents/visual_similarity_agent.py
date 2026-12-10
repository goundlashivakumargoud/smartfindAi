"""
Visual Similarity Agent for SmartFind AI.
Compares extracted visual features (perceptual hash, RGB histograms, dominant
colors, and visual tags) between lost and found item photos.
"""
from typing import Dict
from .base_agent import AgentResult


class VisualSimilarityAgent:
    """Computes visual similarity between two analyzed item images."""

    name = "Visual Similarity Agent"

    def compare(self, lost_features: Dict, found_features: Dict) -> AgentResult:
        if not lost_features or not found_features or not lost_features.get("dhash") or not found_features.get("dhash"):
            return AgentResult(
                agent_name=self.name,
                score=None,
                reasons=["Visual comparison skipped (photo not available on both reports)."],
                status="skipped",
            )

        reasons = []

        # 1. Perceptual dHash similarity
        h1 = int(lost_features["dhash"], 16)
        h2 = int(found_features["dhash"], 16)
        hamming = bin(h1 ^ h2).count("1")
        hash_sim = max(0.0, 1.0 - (hamming / 64.0))

        # 2. RGB histogram cosine similarity
        hist1 = lost_features.get("histogram", [])
        hist2 = found_features.get("histogram", [])
        hist_sim = max(0.0, min(1.0, sum(a * b for a, b in zip(hist1, hist2)))) if (len(hist1) == len(hist2) and hist1) else 0.0

        # 3. Dominant color name overlap
        colors1 = set(lost_features.get("dominant_colors", []))
        colors2 = set(found_features.get("dominant_colors", []))
        shared_colors = sorted(colors1 & colors2)
        color_sim = len(shared_colors) / max(len(colors1 | colors2), 1)

        if shared_colors:
            reasons.append(f"Matching dominant colors detected: {', '.join(shared_colors)}")

        # 4. AI visual tag overlap
        tags1 = set(lost_features.get("visual_tags", []))
        tags2 = set(found_features.get("visual_tags", []))
        shared_tags = sorted((tags1 & tags2) - {c.lower() for c in shared_colors})
        tag_sim = len(tags1 & tags2) / max(len(tags1 | tags2), 1) if (tags1 and tags2) else color_sim

        if shared_tags:
            reasons.append(f"Shared AI visual attributes: {', '.join(shared_tags[:5])}")

        combined = (0.30 * hash_sim) + (0.35 * hist_sim) + (0.20 * color_sim) + (0.15 * tag_sim)
        score = round(min(100.0, combined * 100.0), 1)

        if hash_sim >= 0.72:
            reasons.append(f"High structural image similarity ({round(hash_sim * 100)}%)")
        elif hist_sim >= 0.78:
            reasons.append(f"Consistent color distribution across both photos ({round(hist_sim * 100)}%)")

        if not reasons:
            reasons.append(f"Visual comparison completed ({score}% baseline visual similarity)")

        return AgentResult(
            agent_name=self.name,
            score=score,
            reasons=reasons,
            details={
                "hash_similarity": round(hash_sim * 100, 1),
                "histogram_similarity": round(hist_sim * 100, 1),
                "shared_colors": shared_colors,
            },
        )
