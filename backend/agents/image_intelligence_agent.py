"""
Image Intelligence Agent for SmartFind AI.
Extracts visual features from uploaded item images using Pillow (always available)
and optionally enhances analysis with Google Gemini Vision API when GEMINI_API_KEY
is configured. Compares two items' visual representations safely.
"""
import base64
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
from PIL import Image, ImageStat
from config import Config


# Reference RGB palette for mapping dominant image colors to readable names
COLOR_PALETTE = {
    "Black": (25, 25, 28),
    "White": (240, 242, 245),
    "Silver/Gray": (145, 150, 158),
    "Navy Blue": (22, 48, 92),
    "Blue": (42, 115, 215),
    "Red": (200, 48, 52),
    "Green": (46, 145, 88),
    "Yellow/Gold": (225, 185, 55),
    "Orange": (230, 120, 45),
    "Brown": (128, 82, 52),
    "Purple": (122, 72, 175),
    "Pink": (220, 115, 160),
}


def _nearest_color_name(rgb: Tuple[int, int, int]) -> str:
    """Map an RGB tuple to the closest human-readable color name."""
    best_name = "Gray"
    best_dist = float("inf")
    for name, ref in COLOR_PALETTE.items():
        dist = sum((c - r) ** 2 for c, r in zip(rgb, ref))
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) hex string for structural comparison."""
    resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())
    bits = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return f"{int(''.join(bits), 2):016x}"


def _compute_rgb_histogram(img: Image.Image, bins_per_channel: int = 8) -> List[float]:
    """Compute a normalized 24-bin RGB histogram (8 bins per channel)."""
    rgb = img.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
    raw_hist = rgb.histogram()  # 768 values: 256 R, 256 G, 256 B
    bin_size = 256 // bins_per_channel
    compact = []
    for ch in range(3):
        ch_slice = raw_hist[ch * 256 : (ch + 1) * 256]
        for b in range(bins_per_channel):
            compact.append(float(sum(ch_slice[b * bin_size : (b + 1) * bin_size])))
    norm = math.sqrt(sum(v * v for v in compact)) or 1.0
    return [round(v / norm, 5) for v in compact]


def _extract_dominant_colors(img: Image.Image, count: int = 3) -> List[str]:
    """Extract top human-readable color names using Pillow median-cut quantization."""
    small = img.convert("RGB").resize((96, 96), Image.Resampling.BILINEAR)
    quantized = small.quantize(colors=6, method=Image.Quantize.MEDIANCUT).convert("RGB")
    colors = quantized.getcolors(maxcolors=96 * 96) or []
    colors.sort(key=lambda item: item[0], reverse=True)
    names = []
    for _, rgb in colors:
        name = _nearest_color_name(rgb)
        if name not in names:
            names.append(name)
        if len(names) >= count:
            break
    return names


class ImageIntelligenceAgent:
    """Analyses uploaded item images and computes visual similarity between items."""

    name = "Image Intelligence Agent"

    def analyze_image(self, image_path: str) -> Dict:
        """
        Extract visual features from an image file on disk.
        Uses local Pillow feature extraction and augments with Gemini Vision if configured.
        """
        if not image_path:
            return {}

        file_name = Path(image_path).name
        full_path = Path(Config.UPLOAD_FOLDER) / file_name
        if not full_path.exists():
            full_path = Path(Config.BUNDLED_UPLOAD_FOLDER) / file_name
        if not full_path.exists():
            return {}

        try:
            with Image.open(full_path) as img:
                width, height = img.size
                stat = ImageStat.Stat(img.convert("L"))
                brightness = round(stat.mean[0], 2)
                dhash = _compute_dhash(img)
                histogram = _compute_rgb_histogram(img)
                dominant_colors = _extract_dominant_colors(img)
        except Exception:
            return {}

        features = {
            "dhash": dhash,
            "histogram": histogram,
            "dominant_colors": dominant_colors,
            "dimensions": {"width": width, "height": height},
            "aspect_ratio": round(width / max(height, 1), 2),
            "brightness": brightness,
            "analysis_mode": "local_vision_fallback",
            "visual_summary": f"Detected dominant colors: {', '.join(dominant_colors)}.",
            "visual_tags": [c.lower() for c in dominant_colors],
        }

        # Optional Gemini Vision enhancement when API key is configured
        if Config.GEMINI_API_KEY:
            gemini_data = self._analyze_with_gemini(full_path)
            if gemini_data:
                features["analysis_mode"] = "gemini_vision"
                features["visual_summary"] = gemini_data.get("summary", features["visual_summary"])
                tags = gemini_data.get("tags", [])
                if isinstance(tags, list):
                    merged_tags = list(dict.fromkeys([str(t).lower().strip() for t in tags if t] + features["visual_tags"]))
                    features["visual_tags"] = merged_tags[:15]
                features["gemini_details"] = gemini_data

        return features

    def _analyze_with_gemini(self, file_path: Path) -> Optional[Dict]:
        """Call Google Gemini Vision REST API safely; returns None on any error."""
        try:
            raw_bytes = file_path.read_bytes()
            b64_data = base64.b64encode(raw_bytes).decode("utf-8")
            ext = file_path.suffix.lower().lstrip(".")
            mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
            mime_type = mime_map.get(ext, "image/jpeg")

            prompt = (
                "Analyze this campus lost-and-found item photo. Return ONLY valid JSON with keys: "
                "object_type (short string), colors (array of strings), brand_or_material (string), "
                "distinctive_features (string), summary (1 concise sentence), tags (array of 5-8 lowercase keywords). "
                "Do not include any sensitive personal numbers or IDs if visible."
            )

            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{Config.GEMINI_MODEL}:generateContent?key={Config.GEMINI_API_KEY}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {"inline_data": {"mime_type": mime_type, "data": b64_data}},
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 300},
            }

            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code != 200:
                return None

            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            # Strip markdown code fences if present
            if text.startswith("```"):
                text = text.strip("`").lstrip("json").strip()
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None

    def compare_images(self, lost_features: Dict, found_features: Dict) -> Tuple[Optional[float], List[str]]:
        """
        Compare visual features of a lost item and a found item.
        Returns (score_0_to_100 or None if missing images, list of reason strings).
        """
        if not lost_features or not found_features:
            return None, ["Visual comparison skipped (photo not provided on both reports)."]

        if not lost_features.get("dhash") or not found_features.get("dhash"):
            return None, ["Visual comparison unavailable for one or both items."]

        reasons = []

        # 1. Perceptual dHash similarity (0..1)
        h1 = int(lost_features["dhash"], 16)
        h2 = int(found_features["dhash"], 16)
        hamming = bin(h1 ^ h2).count("1")
        hash_sim = max(0.0, 1.0 - (hamming / 64.0))

        # 2. RGB color histogram cosine similarity (0..1)
        hist1 = lost_features.get("histogram", [])
        hist2 = found_features.get("histogram", [])
        if len(hist1) == len(hist2) and hist1:
            hist_sim = max(0.0, min(1.0, sum(a * b for a, b in zip(hist1, hist2))))
        else:
            hist_sim = 0.0

        # 3. Dominant color name overlap
        colors1 = set(lost_features.get("dominant_colors", []))
        colors2 = set(found_features.get("dominant_colors", []))
        shared_colors = sorted(colors1 & colors2)
        color_sim = len(shared_colors) / max(len(colors1 | colors2), 1)

        if shared_colors:
            reasons.append(f"Matching dominant colors detected: {', '.join(shared_colors)}")

        # 4. AI visual tag overlap (if Gemini Vision or color tags exist)
        tags1 = set(lost_features.get("visual_tags", []))
        tags2 = set(found_features.get("visual_tags", []))
        shared_tags = sorted((tags1 & tags2) - {c.lower() for c in shared_colors})
        tag_sim = len(tags1 & tags2) / max(len(tags1 | tags2), 1) if (tags1 and tags2) else color_sim

        if shared_tags:
            reasons.append(f"Shared AI visual attributes: {', '.join(shared_tags[:5])}")

        # Weighted visual similarity score
        combined = (0.30 * hash_sim) + (0.35 * hist_sim) + (0.20 * color_sim) + (0.15 * tag_sim)
        score = round(min(100.0, combined * 100.0), 1)

        if hash_sim >= 0.72:
            reasons.append(f"High structural image similarity ({round(hash_sim * 100)}%)")
        elif hist_sim >= 0.78:
            reasons.append(f"Consistent color distribution across both photos ({round(hist_sim * 100)}%)")

        if not reasons:
            reasons.append(f"Visual comparison completed ({score}% baseline visual similarity)")

        return score, reasons
