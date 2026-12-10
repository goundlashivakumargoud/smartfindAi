"""
AI Chatbot Assistant for SmartFind AI.
Helps students search lost/found items in natural language, guides them through
reporting, explains ownership verification, and supports English, Telugu, and Hindi.
Uses Gemini API when configured and falls back to smart intent + SQLite search offline.
"""
import re
from typing import Dict, List
import requests
from config import Config


GREETING_REPLIES = {
    "en": "Hi! I'm SmartFind AI Assistant. Ask me to search for lost or found items (e.g., 'Find blue headphones near library'), or tell me what you lost so I can help you report it!",
    "te": "నమస్కారం! నేను SmartFind AI సహాయకుడిని. పోయిన లేదా దొరికిన వస్తువులను వెతకడానికి నన్ను అడగండి (ఉదా: 'లైబ్రరీ దగ్గర హెడ్‌ఫోన్స్'), లేదా కొత్త రిపోర్ట్ చేయడానికి సహాయం పొందండి!",
    "hi": "नमस्ते! मैं SmartFind AI सहायक हूँ। खोई या मिली चीज़ों को खोजने के लिए मुझसे पूछें (जैसे 'लाइब्रेरी के पास हेडफ़ोन'), या नई रिपोर्ट दर्ज करने में मदद लें!",
}

VERIFICATION_REPLIES = {
    "en": "AI match scores are only suggestions—they never prove ownership. Click 'Verify Ownership' on a match, answer the private item questions (never share PINs/passwords), and wait for the finder or admin to approve and issue a pickup QR code.",
    "te": "AI మ్యాచ్ స్కోర్‌లు కేవలం సూచనలు మాత్రమే—అవి యాజమాన్యాన్ని నిర్ధారించవు. 'Verify Ownership' పై క్లిక్ చేసి, ప్రైవేట్ ప్రశ్నలకు సమాధానం ఇవ్వండి (PIN/పాస్‌వర్డ్ ఇవ్వకండి). అడ్మిన్ లేదా ఫైండర్ ఆమోదించిన తర్వాత QR కోడ్ లభిస్తుంది.",
    "hi": "AI मैच स्कोर केवल सुझाव हैं—वे स्वामित्व का प्रमाण नहीं हैं। 'Verify Ownership' पर क्लिक करें, निजी प्रश्नों का उत्तर दें (PIN/पासवर्ड न साझा करें), और अनुमोदन के बाद पिकअप QR कोड प्राप्त करें।",
}


class ChatbotAgent:
    """Conversational assistant connected to SmartFind AI's SQLite inventory."""

    name = "AI Chatbot Assistant"

    def respond(self, conn, message: str, language: str = "en") -> Dict:
        lang = language if language in ("en", "te", "hi") else "en"
        text = (message or "").strip()
        lower = text.lower()

        # 1. Greeting intent
        if not text or re.fullmatch(r"(hi|hello|hey|namaste|help|start)", lower):
            return {
                "reply": GREETING_REPLIES[lang],
                "items": [],
                "suggested_action": None,
            }

        # 2. Ownership verification / QR / safety inquiry
        if any(kw in lower for kw in ["verify", "verification", "claim", "qr", "proof", "ownership", "pin"]):
            return {
                "reply": VERIFICATION_REPLIES[lang],
                "items": [],
                "suggested_action": {"label": "Open Verification", "path": "/verify"},
            }

        # 3. Intent to report a lost or found item
        if any(kw in lower for kw in ["report lost", "i lost", "lost my", "missing my"]) and "search" not in lower:
            prefill = text
            action_path = f"/report-lost"
            reply_map = {
                "en": f"I can help you report that right away! Click below to open the Report Lost Item form and upload a photo so our AI agents can scan matches for: \"{prefill}\".",
                "te": f"మీరు పోగొట్టుకున్న వస్తువును వెంటనే రిపోర్ట్ చేయవచ్చు! క్రింది బటన్ పై క్లిక్ చేసి Report Lost Item ఫారమ్‌ను తెరవండి.",
                "hi": f"आप अपनी खोई हुई वस्तु की तुरंत रिपोर्ट कर सकते हैं! नीचे दिए बटन पर क्लिक करके Report Lost Item फ़ॉर्म खोलें।",
            }
            # Also search existing found items in case someone already turned it in!
            found_matches = self._search_items(conn, text, target_type="found")
            if found_matches:
                reply_map["en"] += f" Meanwhile, I spotted {len(found_matches)} found item(s) that might be related!"
            return {
                "reply": reply_map[lang],
                "items": found_matches,
                "suggested_action": {"label": "Report Lost Item", "path": action_path},
            }

        if any(kw in lower for kw in ["report found", "i found", "found a", "found an"]):
            reply_map = {
                "en": "Thank you for helping! Click below to open the Report Found Item form, pick the campus building on the map, and upload a photo.",
                "te": "సహాయం చేసినందుకు ధన్యవాదాలు! Report Found Item ఫారమ్‌ను తెరవడానికి క్రింది బటన్ నొక్కండి.",
                "hi": "मदद करने के लिए धन्यवाद! Report Found Item फ़ॉर्म खोलने के लिए नीचे क्लिक करें।",
            }
            lost_matches = self._search_items(conn, text, target_type="lost")
            return {
                "reply": reply_map[lang],
                "items": lost_matches,
                "suggested_action": {"label": "Report Found Item", "path": "/report-found"},
            }

        # 4. General search across lost and found reports
        matched_items = self._search_items(conn, text, target_type="all")

        # Optional Gemini conversational refinement when API key is present
        if Config.GEMINI_API_KEY:
            gemini_reply = self._ask_gemini(text, matched_items, lang)
            if gemini_reply:
                return {
                    "reply": gemini_reply,
                    "items": matched_items,
                    "suggested_action": {"label": "Browse All Items", "path": "/browse"} if matched_items else {"label": "Report Lost Item", "path": "/report-lost"},
                }

        if matched_items:
            msg_map = {
                "en": f"I searched our campus database and found {len(matched_items)} relevant report(s). Remember that matches are suggestions only until verified:",
                "te": f"క్యాంపస్ డేటాబేస్‌లో {len(matched_items)} సంబంధిత రిపోర్ట్‌లు కనిపించాయి:",
                "hi": f"कैंपस डेटाबेस में {len(matched_items)} संबंधित रिपोर्ट मिली हैं:",
            }
            return {
                "reply": msg_map[lang],
                "items": matched_items,
                "suggested_action": {"label": "Open AI Matching", "path": "/matching"},
            }

        no_match_map = {
            "en": "I didn't find an exact match in active campus reports yet. You can submit a Lost Item report with a photo so our Coordinator Agent alerts you as soon as a match arrives!",
            "te": "ప్రస్తుత రిపోర్ట్‌లలో సరిపోయే వస్తువు కనిపించలేదు. దయచేసి Lost Item రిపోర్ట్ సమర్పించండి, మ్యాచ్ దొరికిన వెంటనే మీకు అలర్ట్ వస్తుంది!",
            "hi": "सक्रिय रिपोर्ट में कोई सटीक मिलान नहीं मिला। कृपया फ़ोटो के साथ Lost Item रिपोर्ट दर्ज करें ताकि मिलान होने पर आपको तुरंत अलर्ट मिले!",
        }
        return {
            "reply": no_match_map[lang],
            "items": [],
            "suggested_action": {"label": "Report Lost Item", "path": "/report-lost"},
        }

    def _search_items(self, conn, query: str, target_type: str = "all") -> List[Dict]:
        stop = {"find", "search", "for", "my", "lost", "found", "item", "near", "around", "the", "a", "an", "in", "at", "on", "did", "anyone", "see", "report"}
        tokens = [t for t in re.findall(r"[a-z0-9]{2,}", query.lower()) if t not in stop]
        if not tokens:
            return []

        candidates = []
        if target_type in ("all", "found"):
            for r in conn.execute("SELECT id, item_name, category, description, found_location AS location, found_date AS date, status, image_path FROM found_items WHERE status != 'removed' ORDER BY id DESC").fetchall():
                d = dict(r)
                d["item_type"] = "found"
                candidates.append(d)
        if target_type in ("all", "lost"):
            for r in conn.execute("SELECT id, item_name, category, description, lost_location AS location, lost_date AS date, status, image_path FROM lost_items WHERE status != 'removed' ORDER BY id DESC").fetchall():
                d = dict(r)
                d["item_type"] = "lost"
                candidates.append(d)

        scored = []
        for item in candidates:
            hay = f"{item['item_name']} {item['category']} {item['description']} {item['location']}".lower()
            hits = sum(1 for tok in tokens if tok in hay)
            if hits > 0:
                scored.append(
                    (
                        hits,
                        {
                            "id": item["id"],
                            "item_type": item["item_type"],
                            "item_name": item["item_name"],
                            "category": item["category"],
                            "location": item["location"],
                            "date": item["date"],
                            "status": item["status"],
                            "image_url": f"/uploads/{item['image_path']}" if item.get("image_path") else "",
                        },
                    )
                )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [pair[1] for pair in scored[:4]]

    def _ask_gemini(self, user_message: str, items: List[Dict], language: str) -> str:
        lang_name = {"en": "English", "te": "Telugu", "hi": "Hindi"}.get(language, "English")
        context = ", ".join([f"{i['item_type'].upper()}: {i['item_name']} at {i['location']}" for i in items]) or "No direct items found."
        prompt = (
            f"You are SmartFind AI Campus Lost & Found Assistant. Reply concisely in {lang_name}. "
            "Never expose private emails or claim AI scores prove ownership. "
            f"Database matches found: {context}. User asked: {user_message}"
        )
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{Config.GEMINI_MODEL}:generateContent?key={Config.GEMINI_API_KEY}"
            )
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 180}},
                timeout=8,
            )
            if resp.status_code == 200:
                data = resp.json()
                txt = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                if txt:
                    return txt
        except Exception:
            pass
        return ""
