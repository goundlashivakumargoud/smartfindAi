"""
Image Recognition Agent for SmartFind AI.
Analyzes uploaded item photos using Pillow (dominant colors, perceptual dHash,
RGB histogram, aspect heuristics) and optionally enhances recognition with
Google Gemini Vision API when GEMINI_API_KEY is configured.
"""
import base64
import io
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
from PIL import Image, ImageStat
from config import Config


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
    best_name = "Gray"
    best_dist = float("inf")
    for name, ref in COLOR_PALETTE.items():
        dist = sum((c - r) ** 2 for c, r in zip(rgb, ref))
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    resized = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())
    bits = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return f"{int(''.join(bits), 2):016x}"


def _compute_rgb_histogram(img: Image.Image, bins_per_channel: int = 8) -> List[float]:
    rgb = img.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
    raw_hist = rgb.histogram()
    bin_size = 256 // bins_per_channel
    compact = []
    for ch in range(3):
        ch_slice = raw_hist[ch * 256 : (ch + 1) * 256]
        for b in range(bins_per_channel):
            compact.append(float(sum(ch_slice[b * bin_size : (b + 1) * bin_size])))
    norm = math.sqrt(sum(v * v for v in compact)) or 1.0
    return [round(v / norm, 5) for v in compact]


def _extract_dominant_colors(img: Image.Image, count: int = 3) -> List[str]:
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


class ImageRecognitionAgent:
    """Extracts visual features, colors, tags, and category hints from photos."""

    name = "Image Recognition Agent"

    def analyze_bytes(self, raw_bytes: bytes, filename: str = "upload.png") -> Dict:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                width, height = img.size
                stat = ImageStat.Stat(img.convert("L"))
                brightness = round(stat.mean[0], 2)
                dhash = _compute_dhash(img)
                histogram = _compute_rgb_histogram(img)
                dominant_colors = _extract_dominant_colors(img)
        except Exception:
            return {}

        aspect_ratio = round(width / max(height, 1), 2)
        color_label = dominant_colors[0] if dominant_colors else "Neutral"
        suggested_category = "Other"
        suggested_title = f"{color_label} Campus Item"

        if aspect_ratio >= 1.35:
            suggested_category = "Electronics"
            suggested_title = f"{color_label} Electronic Device / Accessory"
        elif aspect_ratio <= 0.78:
            suggested_category = "Water Bottles & Accessories"
            suggested_title = f"{color_label} Bottle or Tall Item"
        elif brightness < 85:
            suggested_category = "Bags & Backpacks"
            suggested_title = f"{color_label} Bag or Dark Case"

        features = {
            "dhash": dhash,
            "histogram": histogram,
            "dominant_colors": dominant_colors,
            "dimensions": {"width": width, "height": height},
            "aspect_ratio": aspect_ratio,
            "brightness": brightness,
            "size_bytes": len(raw_bytes),
            "analysis_mode": "local_vision_fallback",
            "visual_summary": f"Detected dominant colors: {', '.join(dominant_colors)} ({width}x{height}px).",
            "visual_tags": [c.lower() for c in dominant_colors],
            "suggested_category": suggested_category,
            "suggested_title": suggested_title,
        }

        if Config.GEMINI_API_KEY:
            ext = Path(filename).suffix.lower().lstrip(".") or "png"
            gemini_data = self._analyze_with_gemini(raw_bytes, ext)
            if gemini_data:
                features["analysis_mode"] = "gemini_vision"
                features["visual_summary"] = gemini_data.get("summary", features["visual_summary"])
                if gemini_data.get("object_type"):
                    features["suggested_title"] = f"{color_label} {gemini_data['object_type']}".strip()
                if gemini_data.get("suggested_category"):
                    features["suggested_category"] = gemini_data["suggested_category"]
                tags = gemini_data.get("tags", [])
                if isinstance(tags, list):
                    merged_tags = list(dict.fromkeys([str(t).lower().strip() for t in tags if t] + features["visual_tags"]))
                    features["visual_tags"] = merged_tags[:15]
                features["gemini_details"] = gemini_data

        return features

    def analyze_path(self, image_path: str) -> Dict:
        if not image_path:
            return {}
        file_name = Path(image_path).name
        full_path = Path(Config.UPLOAD_FOLDER) / file_name
        if not full_path.exists():
            full_path = Path(Config.BUNDLED_UPLOAD_FOLDER) / file_name
        if not full_path.exists():
            return {}
        try:
            return self.analyze_bytes(full_path.read_bytes(), file_name)
        except Exception:
            return {}

    def _analyze_with_gemini(self, raw_bytes: bytes, ext: str = "png") -> Optional[Dict]:
        try:
            b64_data = base64.b64encode(raw_bytes).decode("utf-8")
            mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
            mime_type = mime_map.get(ext, "image/jpeg")
            prompt = (
                "Analyze this campus lost-and-found item photo. Return ONLY valid JSON with keys: "
                "object_type (short string), suggested_category (one of: Electronics, Bags & Backpacks, ID & Wallet, Keys, Books & Notes, Water Bottles & Accessories, Clothing & Eyewear, Other), "
                "colors (array of strings), brand_or_material (string), "
                "distinctive_features (string), summary (1 concise sentence), tags (array of 5-8 lowercase keywords). "
                "Do not include any sensitive personal numbers or IDs if visible."
            )
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{Config.GEMINI_MODEL}:generateContent?key={Config.GEMINI_API_KEY}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime_type, "data": b64_data}}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 300},
            }
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code != 200:
                return None
            data = resp.json()
            text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
            if text.startswith("```"):
                text = text.strip("`").lstrip("json").strip()
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
