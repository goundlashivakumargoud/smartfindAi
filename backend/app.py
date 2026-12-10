"""
Main Flask application for SmartFind AI.
Provides REST API endpoints for authentication, lost/found item reporting,
validated image uploads, multi-agent AI matching, ownership verification,
notifications, recovery tracking, and administrator management.
"""
import io
import json
import secrets
import time
import uuid
from functools import wraps
from pathlib import Path
from PIL import Image
import qrcode
from flask import Flask, Response, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from database import get_db_connection, init_db
from database.backup import export_safe_backup_dict
from database.seed import seed_database
from agents import CoordinatorAgent
from agents.chatbot_agent import ChatbotAgent
from agents.description_matching_agent import parse_natural_language_query
from agents.location_agent import CAMPUS_BUILDINGS, detect_campus_zone
from agents.ownership_verification_agent import sanitize_sensitive_text
from agents.task_runner import AgentTaskRunner
from security import log_audit_event, rate_limit


app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

# Ensure upload folder exists
Path(Config.UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

# Token serializer, Multi-Agent Coordinator, Chatbot, and Task Runner
serializer = URLSafeTimedSerializer(Config.SECRET_KEY)
coordinator = CoordinatorAgent()
chatbot_agent = ChatbotAgent()
task_runner = AgentTaskRunner()

# Initialize database and seed sample data at startup
init_db()
_init_conn = get_db_connection()
try:
    seed_database(_init_conn, coordinator)
finally:
    _init_conn.close()


# ---------------------------------------------------------------------------
# Authentication & Helper Utilities
# ---------------------------------------------------------------------------

def create_auth_token(user_row) -> str:
    return serializer.dumps({"id": user_row["id"], "role": user_row["role"], "email": user_row["email"]})


def get_current_user():
    """Extract and validate Bearer token from Authorization header if present."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = serializer.loads(token, max_age=Config.TOKEN_EXPIRY_SECONDS)
    except (BadSignature, SignatureExpired):
        return None

    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT id, name, email, role, is_verified, is_active, consent_accepted, created_at FROM users WHERE id = ?",
            (payload.get("id"),),
        ).fetchone()
        if not user or not user["is_active"]:
            return None
        d = dict(user)
        d["is_verified"] = bool(d.get("is_verified"))
        d["is_active"] = bool(d.get("is_active", 1))
        d["consent_accepted"] = bool(d.get("consent_accepted", 1))
        return d
    finally:
        conn.close()


@app.after_request
def apply_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), camera=()"
    return response


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return fn(user, *args, **kwargs)

    return wrapper


def roles_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required."}), 401
            if user.get("role") not in allowed_roles:
                return jsonify({"error": f"Requires one of roles: {', '.join(allowed_roles)}."}), 403
            return fn(user, *args, **kwargs)

        return wrapper

    return decorator


def admin_required(fn):
    return roles_required("admin")(fn)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def save_validated_image(file_storage) -> str:
    """
    Validate file extension, size limit, and actual image binary content using Pillow.
    Returns the stored filename or raises ValueError with a helpful error message.
    """
    if not file_storage or not file_storage.filename:
        return ""

    original = secure_filename(file_storage.filename)
    if not allowed_file(original):
        allowed = ", ".join(sorted(Config.ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported image format. Allowed formats: {allowed}.")

    raw_bytes = file_storage.read()
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded image file is empty.")
    if len(raw_bytes) > Config.MAX_CONTENT_LENGTH:
        raise ValueError(f"Image exceeds maximum allowed size of {Config.MAX_UPLOAD_MB} MB.")

    # Verify image integrity with Pillow
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except Exception:
        raise ValueError("Uploaded file is not a valid image or is corrupted.")

    ext = original.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    dest = Path(Config.UPLOAD_FOLDER) / unique_name
    dest.write_bytes(raw_bytes)
    return unique_name


def _safe_json_loads(raw: str, default):
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


def serialize_item(row, item_type: str, current_user=None, include_private_contact: bool = False) -> dict:
    """
    Convert a lost_items or found_items row into a safe JSON dict.
    Never exposes private email/contact details in public listings.
    """
    data = dict(row)
    vis = _safe_json_loads(data.get("visual_features_json"), {})
    is_owner_or_admin = bool(
        current_user
        and (current_user.get("role") == "admin" or current_user.get("id") == data.get("user_id"))
    )

    result = {
        "id": data["id"],
        "item_type": item_type,
        "user_id": data.get("user_id"),
        "item_name": data["item_name"],
        "category": data["category"],
        "description": data["description"],
        "image_url": f"/uploads/{data['image_path']}" if data.get("image_path") else "",
        "visual_summary": vis.get("visual_summary", ""),
        "dominant_colors": vis.get("dominant_colors", []),
        "visual_tags": vis.get("visual_tags", []),
        "analysis_mode": vis.get("analysis_mode", ""),
        "date": data["lost_date"] if item_type == "lost" else data["found_date"],
        "location": data["lost_location"] if item_type == "lost" else data["found_location"],
        "location_id": data.get("location_id", ""),
        "trust_score": data.get("trust_score", 100.0),
        "is_suspicious": bool(data.get("is_suspicious", 0)),
        "spam_flags": _safe_json_loads(data.get("spam_flags_json"), []),
        "status": data["status"],
        "created_at": data["created_at"],
    }

    # Only include contact details for authorized owner/admin views when requested
    if include_private_contact and is_owner_or_admin:
        result["contact_detail"] = (
            data.get("contact_email") if item_type == "lost" else data.get("finder_contact")
        )

    return result


# ---------------------------------------------------------------------------
# Static Uploads & Health
# ---------------------------------------------------------------------------

@app.route("/uploads/<path:filename>", methods=["GET"])
def serve_upload(filename):
    runtime_path = Path(Config.UPLOAD_FOLDER) / filename
    if runtime_path.exists():
        return send_from_directory(Config.UPLOAD_FOLDER, filename)
    return send_from_directory(Config.BUNDLED_UPLOAD_FOLDER, filename)


@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify(
        {
            "status": "ok",
            "service": "SmartFind AI Backend",
            "gemini_vision_configured": bool(Config.GEMINI_API_KEY),
        }
    )


@app.route("/api/stats", methods=["GET"])
def public_stats():
    conn = get_db_connection()
    try:
        lost_cnt = conn.execute("SELECT COUNT(*) AS c FROM lost_items WHERE status != 'removed'").fetchone()["c"]
        found_cnt = conn.execute("SELECT COUNT(*) AS c FROM found_items WHERE status != 'removed'").fetchone()["c"]
        match_cnt = conn.execute("SELECT COUNT(*) AS c FROM potential_matches WHERE status != 'dismissed'").fetchone()["c"]
        rec_cnt = conn.execute("SELECT COUNT(*) AS c FROM recovery_records WHERE status = 'completed'").fetchone()["c"]
        return jsonify(
            {
                "total_lost": lost_cnt,
                "total_found": found_cnt,
                "potential_matches": match_cnt,
                "recovered_items": rec_cnt,
                "gemini_vision_enabled": bool(Config.GEMINI_API_KEY),
            }
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Auth Endpoints
# ---------------------------------------------------------------------------

def _is_college_email(email: str) -> bool:
    if not Config.ALLOWED_COLLEGE_DOMAINS:
        return True
    lower = (email or "").lower().strip()
    return any(lower.endswith(suffix) for suffix in Config.ALLOWED_COLLEGE_DOMAINS)


@app.route("/api/auth/register", methods=["POST"])
@rate_limit(limit=25, window_seconds=60, bucket="auth_register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if data.get("consent_accepted") is False:
        return jsonify({"error": "You must accept the campus privacy and safety policy to register."}), 400

    if len(name) < 2:
        return jsonify({"error": "Please provide your full name (at least 2 characters)."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    college_email_valid = _is_college_email(email)
    if not college_email_valid and data.get("require_college_email"):
        domains = ", ".join(Config.ALLOWED_COLLEGE_DOMAINS)
        return jsonify({"error": f"Please use a valid college email ending with: {domains}"}), 400

    conn = get_db_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        role_row = conn.execute("SELECT id FROM roles WHERE name = 'student'").fetchone()
        pw_hash = generate_password_hash(password)
        verification_code = f"{secrets.randbelow(900000) + 100000}"
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role, role_id, is_verified, consent_accepted, verification_code, verification_sent_at)
            VALUES (?, ?, ?, 'student', ?, 0, 1, ?, datetime('now'))
            """,
            (name, email, pw_hash, role_row["id"] if role_row else None, verification_code),
        )
        new_uid = cursor.lastrowid

        delivery_status = coordinator.notification_agent.send_email_alert(
            conn,
            email,
            "SmartFind AI — Verify Your College Email",
            f"Hello {name},\n\nYour SmartFind AI college email verification code is: {verification_code}\n\nEnter this code in the app to verify your student account.",
            user_id=new_uid,
        )
        log_audit_event(conn, "auth.register", actor_user_id=new_uid, target_type="user", target_id=str(new_uid))
        conn.commit()

        user_row = conn.execute(
            "SELECT id, name, email, role, is_verified, created_at FROM users WHERE id = ?",
            (new_uid,),
        ).fetchone()
        user_dict = dict(user_row)
        user_dict["is_verified"] = bool(user_dict.get("is_verified"))

        token = create_auth_token(user_row)
        resp_body = {
            "token": token,
            "user": user_dict,
            "college_domain_valid": college_email_valid,
            "verification_sent": True,
            "delivery_status": delivery_status,
        }
        # Only expose code in response when SMTP is not configured (local/demo mode)
        if not Config.SMTP_HOST:
            resp_body["dev_verification_code"] = verification_code
        return jsonify(resp_body), 201
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
@rate_limit(limit=25, window_seconds=60, bucket="auth_login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    conn = get_db_connection()
    try:
        user_row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user_row or not check_password_hash(user_row["password_hash"], password):
            log_audit_event(conn, "auth.login_failed", target_type="user", details={"email": email})
            conn.commit()
            return jsonify({"error": "Invalid email or password."}), 401
        if not user_row["is_active"]:
            return jsonify({"error": "This account has been deactivated by an administrator."}), 403

        token = create_auth_token(user_row)
        safe_user = {
            "id": user_row["id"],
            "name": user_row["name"],
            "email": user_row["email"],
            "role": user_row["role"],
            "is_verified": bool(user_row["is_verified"]),
            "created_at": user_row["created_at"],
        }
        return jsonify({"token": token, "user": safe_user})
    finally:
        conn.close()


@app.route("/api/auth/send-verification", methods=["POST"])
@auth_required
def send_verification(current_user):
    code = f"{secrets.randbelow(900000) + 100000}"
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE users SET verification_code = ?, verification_sent_at = datetime('now') WHERE id = ?",
            (code, current_user["id"]),
        )
        delivery_status = coordinator.notification_agent.send_email_alert(
            conn,
            current_user["email"],
            "SmartFind AI — College Email Verification Code",
            f"Hello {current_user['name']},\n\nYour SmartFind AI verification code is: {code}",
            user_id=current_user["id"],
        )
        conn.commit()
        body = {"message": "Verification code sent to your email.", "delivery_status": delivery_status}
        if not Config.SMTP_HOST:
            body["dev_verification_code"] = code
        return jsonify(body)
    finally:
        conn.close()


@app.route("/api/auth/verify-email", methods=["POST"])
@auth_required
def verify_email(current_user):
    data = request.get_json(silent=True) or {}
    code = str(data.get("code") or "").strip()
    if not code:
        return jsonify({"error": "Verification code is required."}), 400

    conn = get_db_connection()
    try:
        row = conn.execute("SELECT verification_code FROM users WHERE id = ?", (current_user["id"],)).fetchone()
        if not row or not row["verification_code"] or row["verification_code"] != code:
            return jsonify({"error": "Invalid verification code."}), 400

        conn.execute("UPDATE users SET is_verified = 1, verification_code = '' WHERE id = ?", (current_user["id"],))
        log_audit_event(conn, "auth.email_verified", actor_user_id=current_user["id"], target_type="user", target_id=str(current_user["id"]))
        conn.commit()
        updated = conn.execute(
            "SELECT id, name, email, role, is_verified, created_at FROM users WHERE id = ?",
            (current_user["id"],),
        ).fetchone()
        u = dict(updated)
        u["is_verified"] = bool(u["is_verified"])
        return jsonify({"message": "College email verified successfully!", "user": u})
    finally:
        conn.close()


@app.route("/api/auth/me", methods=["GET"])
@auth_required
def auth_me(current_user):
    return jsonify({"user": current_user})


# ---------------------------------------------------------------------------
# Lost & Found Items Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/items", methods=["GET"])
def list_items():
    """Browse and filter all public lost & found items (contact info stripped)."""
    current_user = get_current_user()
    item_type = request.args.get("type", "all").lower()
    category = request.args.get("category", "all").strip()
    status = request.args.get("status", "all").strip()
    query = request.args.get("q", "").strip().lower()

    conn = get_db_connection()
    try:
        items = []

        if item_type in ("all", "lost"):
            rows = conn.execute("SELECT * FROM lost_items WHERE status != 'removed' ORDER BY id DESC").fetchall()
            for r in rows:
                items.append(serialize_item(r, "lost", current_user))

        if item_type in ("all", "found"):
            rows = conn.execute("SELECT * FROM found_items WHERE status != 'removed' ORDER BY id DESC").fetchall()
            for r in rows:
                items.append(serialize_item(r, "found", current_user))

        # Apply search (with natural-language parsing) and attribute filters
        nl = parse_natural_language_query(query) if query else None
        filtered = []
        for item in items:
            if category and category.lower() != "all" and item["category"].lower() != category.lower():
                continue
            if status and status.lower() != "all" and item["status"].lower() != status.lower():
                continue
            if query:
                haystack = f"{item['item_name']} {item['category']} {item['description']} {item['location']}".lower()
                if query in haystack:
                    filtered.append(item)
                    continue
                # Natural-language keyword & zone fallback
                tokens = nl["tokens"] if nl else set()
                token_hits = sum(1 for tok in tokens if tok in haystack)
                zone_match = bool(nl and nl["zone_hint"] and detect_campus_zone(item["location"]) == nl["zone_hint"])
                if token_hits >= 1 or zone_match:
                    filtered.append(item)
                continue
            filtered.append(item)

        filtered.sort(key=lambda x: x["created_at"], reverse=True)
        return jsonify({"items": filtered})
    finally:
        conn.close()


@app.route("/api/items/<item_type>/<int:item_id>", methods=["GET"])
def get_item_detail(item_type, item_id):
    """Fetch public details and potential matches for one lost or found item."""
    if item_type not in ("lost", "found"):
        return jsonify({"error": "Invalid item type."}), 400

    current_user = get_current_user()
    table = "lost_items" if item_type == "lost" else "found_items"
    conn = get_db_connection()
    try:
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ? AND status != 'removed'", (item_id,)).fetchone()
        if not row:
            return jsonify({"error": "Item not found."}), 404

        item_data = serialize_item(row, item_type, current_user, include_private_contact=True)

        # Fetch related matches for this item
        col = "lost_item_id" if item_type == "lost" else "found_item_id"
        other_table = "found_items" if item_type == "lost" else "lost_items"
        other_col = "found_item_id" if item_type == "lost" else "lost_item_id"
        other_type = "found" if item_type == "lost" else "lost"

        match_rows = conn.execute(
            f"""
            SELECT pm.*
            FROM potential_matches pm
            WHERE pm.{col} = ? AND pm.status != 'dismissed'
            ORDER BY pm.confidence_score DESC
            """,
            (item_id,),
        ).fetchall()

        related_matches = []
        for m in match_rows:
            other_row = conn.execute(
                f"SELECT * FROM {other_table} WHERE id = ? AND status != 'removed'",
                (m[other_col],),
            ).fetchone()
            if not other_row:
                continue
            related_matches.append(
                {
                    "id": m["id"],
                    "confidence_score": m["confidence_score"],
                    "image_score": m["image_score"],
                    "text_score": m["text_score"],
                    "location_score": m["location_score"] if "location_score" in m.keys() else m["location_time_score"],
                    "time_score": m["time_score"] if "time_score" in m.keys() else m["location_time_score"],
                    "location_time_score": m["location_time_score"],
                    "reasons": _safe_json_loads(m["reasons_json"], []),
                    "status": m["status"],
                    "matched_item": serialize_item(other_row, other_type, current_user),
                }
            )

        return jsonify({"item": item_data, "matches": related_matches})
    finally:
        conn.close()


@app.route("/api/ai/analyze-image", methods=["POST"])
def analyze_uploaded_image():
    """Run Image Intelligence Agent on a photo prior to form submission for smart auto-suggestions."""
    file_storage = request.files.get("image")
    if not file_storage or not file_storage.filename:
        return jsonify({"error": "No image file provided."}), 400
    original = secure_filename(file_storage.filename)
    if not allowed_file(original):
        return jsonify({"error": "Unsupported image format."}), 400
    raw_bytes = file_storage.read()
    if len(raw_bytes) == 0 or len(raw_bytes) > Config.MAX_CONTENT_LENGTH:
        return jsonify({"error": f"Image must be between 1 byte and {Config.MAX_UPLOAD_MB} MB."}), 400
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except Exception:
        return jsonify({"error": "Uploaded file is not a valid image."}), 400

    analysis = coordinator.analyze_image_bytes(raw_bytes, original)
    return jsonify(
        {
            "analysis_mode": analysis.get("analysis_mode", "local_vision_fallback"),
            "visual_summary": analysis.get("visual_summary", ""),
            "dominant_colors": analysis.get("dominant_colors", []),
            "visual_tags": analysis.get("visual_tags", []),
            "suggested_category": analysis.get("suggested_category", "Other"),
            "suggested_title": analysis.get("suggested_title", ""),
        }
    )


def _validate_image_bytes(file_storage):
    """Validate uploaded image in memory without writing to disk yet."""
    if not file_storage or not file_storage.filename:
        return None, ""
    original = secure_filename(file_storage.filename)
    if not allowed_file(original):
        allowed = ", ".join(sorted(Config.ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported image format. Allowed formats: {allowed}.")
    raw_bytes = file_storage.read()
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded image file is empty.")
    if len(raw_bytes) > Config.MAX_CONTENT_LENGTH:
        raise ValueError(f"Image exceeds maximum allowed size of {Config.MAX_UPLOAD_MB} MB.")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except Exception:
        raise ValueError("Uploaded file is not a valid image or is corrupted.")
    ext = original.rsplit(".", 1)[1].lower()
    return raw_bytes, ext


@app.route("/api/lost-items", methods=["POST"])
def create_lost_item():
    """Submit a new lost item report, detect duplicates, analyze image, and run AI matching."""
    current_user = get_current_user()
    form = request.form if request.form else (request.get_json(silent=True) or {})

    item_name = (form.get("item_name") or "").strip()
    category = (form.get("category") or "").strip()
    raw_desc = (form.get("description") or "").strip()
    lost_date = (form.get("lost_date") or "").strip()
    lost_location = (form.get("lost_location") or "").strip()
    location_id = (form.get("location_id") or "").strip()
    contact_email = (form.get("contact_email") or (current_user["email"] if current_user else "")).strip()
    force_submit = str(form.get("force_submit", "")).lower() in ("true", "1", "yes")

    if not all([item_name, category, raw_desc, lost_date, lost_location, contact_email]):
        return jsonify({"error": "All required fields (name, category, description, date, location, email) must be filled."}), 400

    description, redacted = sanitize_sensitive_text(raw_desc)

    try:
        raw_bytes, ext = _validate_image_bytes(request.files.get("image"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    visual_features = coordinator.analyze_image_bytes(raw_bytes, f"item.{ext}") if raw_bytes else {}

    conn = get_db_connection()
    try:
        if not force_submit:
            dups = coordinator.detect_duplicates(
                conn,
                "lost",
                {
                    "item_name": item_name,
                    "category": category,
                    "description": description,
                    "lost_location": lost_location,
                    "lost_date": lost_date,
                    "visual_features": visual_features,
                },
            )
            if dups:
                return (
                    jsonify(
                        {
                            "error": "A very similar lost item report already exists. Review possible duplicates or confirm to submit anyway.",
                            "duplicate_detected": True,
                            "duplicates": dups,
                        }
                    ),
                    409,
                )

        image_filename = ""
        if raw_bytes:
            Path(Config.UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)
            image_filename = f"{uuid.uuid4().hex}.{ext}"
            (Path(Config.UPLOAD_FOLDER) / image_filename).write_bytes(raw_bytes)

        trust = coordinator.evaluate_trust({"item_name": item_name, "description": description})
        cursor = conn.execute(
            """
            INSERT INTO lost_items
            (user_id, item_name, category, description, image_path, visual_features_json, lost_date, lost_location, location_id, contact_email, trust_score, is_suspicious, spam_flags_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"] if current_user else None,
                item_name,
                category,
                description,
                image_filename,
                json.dumps(visual_features),
                lost_date,
                lost_location,
                location_id,
                contact_email,
                trust["trust_score"],
                1 if trust["is_suspicious"] else 0,
                json.dumps(trust["flags"]),
            ),
        )
        new_id = cursor.lastrowid
        if image_filename:
            conn.execute(
                """
                INSERT INTO images (item_type, item_id, filename, mime_type, size_bytes, dhash, dominant_colors_json, visual_summary, analysis_mode)
                VALUES ('lost', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id,
                    image_filename,
                    f"image/{ext}",
                    len(raw_bytes),
                    visual_features.get("dhash", ""),
                    json.dumps(visual_features.get("dominant_colors", [])),
                    visual_features.get("visual_summary", ""),
                    visual_features.get("analysis_mode", "local_vision_fallback"),
                ),
            )
        task_id = task_runner.enqueue(conn, "matching_scan", {"target_type": "lost", "target_id": new_id})
        conn.commit()

        matches = coordinator.run_matching_scan(conn, target_type="lost", target_id=new_id, min_score=48.0)
        conn.execute(
            "UPDATE agent_tasks SET status = 'completed', attempts = 1, result_json = ?, completed_at = datetime('now') WHERE id = ?",
            (json.dumps({"matches_found": len(matches)}), task_id),
        )
        conn.commit()
        created_row = conn.execute("SELECT * FROM lost_items WHERE id = ?", (new_id,)).fetchone()

        return (
            jsonify(
                {
                    "message": "Lost item reported successfully.",
                    "sensitive_redacted": redacted,
                    "item": serialize_item(created_row, "lost", current_user, include_private_contact=True),
                    "matches_found": len(matches),
                    "top_matches": matches[:3],
                }
            ),
            201,
        )
    finally:
        conn.close()


@app.route("/api/found-items", methods=["POST"])
def create_found_item():
    """Submit a new found item report, detect duplicates, analyze image, and run AI matching."""
    current_user = get_current_user()
    form = request.form if request.form else (request.get_json(silent=True) or {})

    item_name = (form.get("item_name") or "").strip()
    category = (form.get("category") or "").strip()
    raw_desc = (form.get("description") or "").strip()
    found_date = (form.get("found_date") or "").strip()
    found_location = (form.get("found_location") or "").strip()
    location_id = (form.get("location_id") or "").strip()
    finder_contact = (form.get("finder_contact") or (current_user["email"] if current_user else "")).strip()
    force_submit = str(form.get("force_submit", "")).lower() in ("true", "1", "yes")

    if not all([item_name, category, raw_desc, found_date, found_location, finder_contact]):
        return jsonify({"error": "All required fields (name, category, description, date, location, contact) must be filled."}), 400

    description, redacted = sanitize_sensitive_text(raw_desc)

    try:
        raw_bytes, ext = _validate_image_bytes(request.files.get("image"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    visual_features = coordinator.analyze_image_bytes(raw_bytes, f"item.{ext}") if raw_bytes else {}

    conn = get_db_connection()
    try:
        if not force_submit:
            dups = coordinator.detect_duplicates(
                conn,
                "found",
                {
                    "item_name": item_name,
                    "category": category,
                    "description": description,
                    "found_location": found_location,
                    "found_date": found_date,
                    "visual_features": visual_features,
                },
            )
            if dups:
                return (
                    jsonify(
                        {
                            "error": "A very similar found item report already exists. Review possible duplicates or confirm to submit anyway.",
                            "duplicate_detected": True,
                            "duplicates": dups,
                        }
                    ),
                    409,
                )

        image_filename = ""
        if raw_bytes:
            Path(Config.UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)
            image_filename = f"{uuid.uuid4().hex}.{ext}"
            (Path(Config.UPLOAD_FOLDER) / image_filename).write_bytes(raw_bytes)

        trust = coordinator.evaluate_trust({"item_name": item_name, "description": description})
        cursor = conn.execute(
            """
            INSERT INTO found_items
            (user_id, item_name, category, description, image_path, visual_features_json, found_date, found_location, location_id, finder_contact, trust_score, is_suspicious, spam_flags_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"] if current_user else None,
                item_name,
                category,
                description,
                image_filename,
                json.dumps(visual_features),
                found_date,
                found_location,
                location_id,
                finder_contact,
                trust["trust_score"],
                1 if trust["is_suspicious"] else 0,
                json.dumps(trust["flags"]),
            ),
        )
        new_id = cursor.lastrowid
        if image_filename:
            conn.execute(
                """
                INSERT INTO images (item_type, item_id, filename, mime_type, size_bytes, dhash, dominant_colors_json, visual_summary, analysis_mode)
                VALUES ('found', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id,
                    image_filename,
                    f"image/{ext}",
                    len(raw_bytes),
                    visual_features.get("dhash", ""),
                    json.dumps(visual_features.get("dominant_colors", [])),
                    visual_features.get("visual_summary", ""),
                    visual_features.get("analysis_mode", "local_vision_fallback"),
                ),
            )
        task_id = task_runner.enqueue(conn, "matching_scan", {"target_type": "found", "target_id": new_id})
        conn.commit()

        matches = coordinator.run_matching_scan(conn, target_type="found", target_id=new_id, min_score=48.0)
        conn.execute(
            "UPDATE agent_tasks SET status = 'completed', attempts = 1, result_json = ?, completed_at = datetime('now') WHERE id = ?",
            (json.dumps({"matches_found": len(matches)}), task_id),
        )
        conn.commit()
        created_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (new_id,)).fetchone()

        return (
            jsonify(
                {
                    "message": "Found item reported successfully.",
                    "sensitive_redacted": redacted,
                    "item": serialize_item(created_row, "found", current_user, include_private_contact=True),
                    "matches_found": len(matches),
                    "top_matches": matches[:3],
                }
            ),
            201,
        )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# AI Matching Dashboard Endpoints
# ---------------------------------------------------------------------------

def _fetch_enriched_matches(conn, current_user=None):
    rows = conn.execute(
        """
        SELECT pm.*
        FROM potential_matches pm
        JOIN lost_items li ON pm.lost_item_id = li.id
        JOIN found_items fi ON pm.found_item_id = fi.id
        WHERE pm.status != 'dismissed'
          AND li.status != 'removed'
          AND fi.status != 'removed'
        ORDER BY pm.confidence_score DESC
        """
    ).fetchall()

    enriched = []
    for m in rows:
        lost_row = conn.execute("SELECT * FROM lost_items WHERE id = ?", (m["lost_item_id"],)).fetchone()
        found_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (m["found_item_id"],)).fetchone()
        if not lost_row or not found_row:
            continue
        enriched.append(
            {
                "id": m["id"],
                "confidence_score": m["confidence_score"],
                "image_score": m["image_score"],
                "text_score": m["text_score"],
                "location_score": m["location_score"] if "location_score" in m.keys() else m["location_time_score"],
                "time_score": m["time_score"] if "time_score" in m.keys() else m["location_time_score"],
                "location_time_score": m["location_time_score"],
                "reasons": _safe_json_loads(m["reasons_json"], []),
                "status": m["status"],
                "created_at": m["created_at"],
                "lost_item": serialize_item(lost_row, "lost", current_user),
                "found_item": serialize_item(found_row, "found", current_user),
            }
        )
    return enriched


@app.route("/api/matches", methods=["GET"])
def get_matches():
    current_user = get_current_user()
    conn = get_db_connection()
    try:
        matches = _fetch_enriched_matches(conn, current_user)
        return jsonify(
            {
                "matches": matches,
                "ownership_disclaimer": (
                    "AI similarity scores reflect visual, textual, and location/time overlap for discovery only. "
                    "A high confidence score is NOT proof of ownership."
                ),
            }
        )
    finally:
        conn.close()


@app.route("/api/matches/scan", methods=["POST"])
def trigger_match_scan():
    current_user = get_current_user()
    conn = get_db_connection()
    try:
        coordinator.run_matching_scan(conn, min_score=48.0)
        matches = _fetch_enriched_matches(conn, current_user)
        return jsonify(
            {
                "message": f"Multi-agent scan complete. {len(matches)} potential match(es) ranked.",
                "matches": matches,
            }
        )
    finally:
        conn.close()


@app.route("/api/matches/<int:match_id>/review", methods=["POST"])
@roles_required("staff", "admin")
def review_uncertain_match(current_user, match_id):
    """Allow staff or administrators to confirm or dismiss uncertain candidate matches."""
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip().lower()
    note = (data.get("note") or "").strip()
    if decision not in ("confirmed", "dismissed"):
        return jsonify({"error": "Decision must be 'confirmed' or 'dismissed'."}), 400

    conn = get_db_connection()
    try:
        m = conn.execute("SELECT id, status FROM potential_matches WHERE id = ?", (match_id,)).fetchone()
        if not m:
            return jsonify({"error": "Match not found."}), 404

        new_status = "dismissed" if decision == "dismissed" else m["status"]
        conn.execute(
            "UPDATE potential_matches SET status = ?, reviewed_by = ?, admin_review_note = ? WHERE id = ?",
            (new_status, current_user["id"], note, match_id),
        )
        log_audit_event(
            conn,
            f"match.{decision}",
            actor_user_id=current_user["id"],
            target_type="match",
            target_id=str(match_id),
            details={"note": note},
        )
        conn.commit()
        return jsonify({"message": f"Match #{match_id} marked as {decision}."})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Ownership Verification & Recovery Workflow Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/matches/<int:match_id>/questions", methods=["GET"])
def get_verification_questions(match_id):
    conn = get_db_connection()
    try:
        match_row = conn.execute("SELECT * FROM potential_matches WHERE id = ?", (match_id,)).fetchone()
        if not match_row:
            return jsonify({"error": "Match not found."}), 404

        lost_row = conn.execute("SELECT * FROM lost_items WHERE id = ?", (match_row["lost_item_id"],)).fetchone()
        found_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (match_row["found_item_id"],)).fetchone()
        if not lost_row or not found_row:
            return jsonify({"error": "Associated items not found."}), 404

        questions = coordinator.verification_agent.generate_questions(dict(lost_row), dict(found_row))
        return jsonify(
            {
                "match_id": match_id,
                "questions": questions,
                "privacy_notice": (
                    "Never enter passwords, device PINs, CVVs, or government identification numbers. "
                    "Private contact details remain hidden until verification is approved."
                ),
            }
        )
    finally:
        conn.close()


@app.route("/api/claims", methods=["POST"])
@auth_required
def submit_claim(current_user):
    data = request.get_json(silent=True) or {}
    match_id = data.get("match_id")
    raw_answers = data.get("answers") or []

    if not match_id or not isinstance(raw_answers, list) or len(raw_answers) == 0:
        return jsonify({"error": "Match ID and verification answers are required."}), 400

    conn = get_db_connection()
    try:
        match_row = conn.execute("SELECT * FROM potential_matches WHERE id = ?", (match_id,)).fetchone()
        if not match_row:
            return jsonify({"error": "Match not found."}), 404

        lost_row = conn.execute("SELECT * FROM lost_items WHERE id = ?", (match_row["lost_item_id"],)).fetchone()
        found_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (match_row["found_item_id"],)).fetchone()
        if not lost_row or not found_row:
            return jsonify({"error": "Associated lost/found items not found."}), 404

        # Prevent duplicate pending claim by the same user on the same match
        dup = conn.execute(
            "SELECT id FROM ownership_claims WHERE match_id = ? AND claimant_user_id = ? AND status = 'pending'",
            (match_id, current_user["id"]),
        ).fetchone()
        if dup:
            return jsonify({"error": "You already have a pending verification claim for this match."}), 409

        questions = coordinator.verification_agent.generate_questions(dict(lost_row), dict(found_row))
        sanitized_answers = []
        any_redacted = False
        for idx, q in enumerate(questions):
            ans_obj = raw_answers[idx] if idx < len(raw_answers) else {}
            raw_val = ans_obj.get("answer") if isinstance(ans_obj, dict) else ans_obj
            ans_text = str(raw_val or "").strip()
            cleaned_ans, was_redacted = sanitize_sensitive_text(ans_text)
            if was_redacted:
                any_redacted = True
            sanitized_answers.append({"id": q["id"], "question": q["question"], "answer": cleaned_ans})

        if not any(a["answer"] for a in sanitized_answers):
            return jsonify({"error": "Please answer at least one verification question."}), 400

        ai_notes = coordinator.verification_agent.assist_review(
            dict(lost_row), dict(found_row), questions, sanitized_answers
        )

        cursor = conn.execute(
            """
            INSERT INTO ownership_claims
            (match_id, lost_item_id, found_item_id, claimant_user_id, questions_json, answers_json, ai_review_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match_id,
                lost_row["id"],
                found_row["id"],
                current_user["id"],
                json.dumps(questions),
                json.dumps(sanitized_answers),
                ai_notes,
            ),
        )
        claim_id = cursor.lastrowid

        conn.execute("UPDATE potential_matches SET status = 'claimed' WHERE id = ?", (match_id,))

        # Notify the found-item reporter (if registered) and admins
        if found_row["user_id"]:
            coordinator.notification_agent.notify_claim_event(
                conn,
                found_row["user_id"],
                claim_id,
                "New Ownership Claim Submitted",
                f"{current_user['name']} submitted private verification answers for '{found_row['item_name']}'. Please review.",
                notif_type="claim",
                match_id=match_id,
            )

        admin_rows = conn.execute("SELECT id FROM users WHERE role = 'admin'").fetchall()
        for adm in admin_rows:
            if adm["id"] != found_row["user_id"]:
                coordinator.notification_agent.notify_claim_event(
                    conn,
                    adm["id"],
                    claim_id,
                    "Claim Awaiting Admin Review",
                    f"Ownership claim #{claim_id} for '{found_row['item_name']}' is pending review.",
                    notif_type="claim",
                    match_id=match_id,
                )

        conn.commit()
        return (
            jsonify(
                {
                    "message": "Ownership verification claim submitted for review.",
                    "claim_id": claim_id,
                    "sensitive_redacted": any_redacted,
                }
            ),
            201,
        )
    finally:
        conn.close()


@app.route("/api/claims", methods=["GET"])
@auth_required
def list_claims(current_user):
    """
    List ownership claims relevant to the user:
    - Admins see all claims.
    - Students see claims they submitted OR claims on found items they reported.
    """
    conn = get_db_connection()
    try:
        if current_user["role"] in ("admin", "staff"):
            rows = conn.execute(
                """
                SELECT oc.*, u.name AS claimant_name
                FROM ownership_claims oc
                JOIN users u ON oc.claimant_user_id = u.id
                ORDER BY oc.id DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT oc.*, u.name AS claimant_name
                FROM ownership_claims oc
                JOIN users u ON oc.claimant_user_id = u.id
                JOIN found_items fi ON oc.found_item_id = fi.id
                WHERE oc.claimant_user_id = ? OR fi.user_id = ?
                ORDER BY oc.id DESC
                """,
                (current_user["id"], current_user["id"]),
            ).fetchall()

        claims = []
        for r in rows:
            lost_row = conn.execute("SELECT * FROM lost_items WHERE id = ?", (r["lost_item_id"],)).fetchone()
            found_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (r["found_item_id"],)).fetchone()
            rec_row = conn.execute("SELECT * FROM recovery_records WHERE claim_id = ?", (r["id"],)).fetchone()

            is_finder = bool(found_row and found_row["user_id"] == current_user["id"])
            can_review = (
                r["status"] == "pending"
                and (current_user["role"] in ("admin", "staff") or is_finder)
                and r["claimant_user_id"] != current_user["id"]
            )

            recovery_data = dict(rec_row) if rec_row else None
            # Only share approved handover contact info to verified claim participants, staff, or admin
            if recovery_data and found_row and (
                current_user["role"] in ("admin", "staff")
                or r["claimant_user_id"] == current_user["id"]
                or is_finder
            ):
                recovery_data["coordination_contact"] = found_row["finder_contact"]

            claims.append(
                {
                    "id": r["id"],
                    "match_id": r["match_id"],
                    "claimant_user_id": r["claimant_user_id"],
                    "claimant_name": r["claimant_name"],
                    "questions": _safe_json_loads(r["questions_json"], []),
                    "answers": _safe_json_loads(r["answers_json"], []),
                    "ai_review_notes": r["ai_review_notes"],
                    "status": r["status"],
                    "reviewed_at": r["reviewed_at"],
                    "created_at": r["created_at"],
                    "can_review": can_review,
                    "lost_item": serialize_item(lost_row, "lost", current_user) if lost_row else None,
                    "found_item": serialize_item(found_row, "found", current_user) if found_row else None,
                    "recovery": recovery_data,
                }
            )
        return jsonify({"claims": claims})
    finally:
        conn.close()


@app.route("/api/claims/<int:claim_id>/review", methods=["POST"])
@auth_required
def review_claim(current_user, claim_id):
    """Authorized workflow to approve or reject a pending ownership claim."""
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip().lower()
    handover_notes = (data.get("handover_notes") or "").strip()

    if decision not in ("approved", "rejected"):
        return jsonify({"error": "Decision must be 'approved' or 'rejected'."}), 400

    conn = get_db_connection()
    try:
        claim = conn.execute("SELECT * FROM ownership_claims WHERE id = ?", (claim_id,)).fetchone()
        if not claim:
            return jsonify({"error": "Ownership claim not found."}), 404
        if claim["status"] != "pending":
            return jsonify({"error": "This claim has already been reviewed."}), 400

        found_row = conn.execute("SELECT * FROM found_items WHERE id = ?", (claim["found_item_id"],)).fetchone()
        is_finder = bool(found_row and found_row["user_id"] == current_user["id"])

        if current_user["role"] not in ("admin", "staff") and not is_finder:
            return jsonify({"error": "Only an administrator, campus staff, or the item finder can review this claim."}), 403
        if claim["claimant_user_id"] == current_user["id"] and current_user["role"] != "admin":
            return jsonify({"error": "Claimants cannot approve their own claim."}), 403

        conn.execute(
            """
            UPDATE ownership_claims
            SET status = ?, reviewed_by = ?, reviewed_at = datetime('now')
            WHERE id = ?
            """,
            (decision, current_user["id"], claim_id),
        )

        if decision == "approved":
            conn.execute("UPDATE potential_matches SET status = 'verified' WHERE id = ?", (claim["match_id"],))
            default_notes = handover_notes or "Meet at the Campus Student Union Lost & Found Desk with valid campus ID."
            recovery_code = f"SF-REC-{uuid.uuid4().hex[:10].upper()}"
            conn.execute(
                """
                INSERT INTO recovery_records
                (claim_id, lost_item_id, found_item_id, claimant_user_id, finder_user_id, recovery_code, status, handover_notes)
                VALUES (?, ?, ?, ?, ?, ?, 'scheduled', ?)
                """,
                (
                    claim_id,
                    claim["lost_item_id"],
                    claim["found_item_id"],
                    claim["claimant_user_id"],
                    found_row["user_id"] if found_row else None,
                    recovery_code,
                    default_notes,
                ),
            )
            coordinator.notification_agent.notify_claim_event(
                conn,
                claim["claimant_user_id"],
                claim_id,
                "Ownership Claim Approved!",
                f"Your claim for '{found_row['item_name']}' was approved (Recovery Code: {recovery_code}). Handover details: {default_notes}",
                notif_type="recovery",
                match_id=claim["match_id"],
            )
        else:
            conn.execute("UPDATE potential_matches SET status = 'pending' WHERE id = ?", (claim["match_id"],))
            coordinator.notification_agent.notify_claim_event(
                conn,
                claim["claimant_user_id"],
                claim_id,
                "Ownership Claim Update",
                f"Your ownership claim for '{found_row['item_name']}' was not approved after review.",
                notif_type="claim",
                match_id=claim["match_id"],
            )

        log_audit_event(
            conn,
            f"claim.{decision}",
            actor_user_id=current_user["id"],
            target_type="claim",
            target_id=str(claim_id),
            details={"found_item_id": claim["found_item_id"]},
        )
        conn.commit()
        return jsonify({"message": f"Claim #{claim_id} {decision}."})
    finally:
        conn.close()


@app.route("/api/recoveries/<int:recovery_id>/status", methods=["POST"])
@auth_required
def update_recovery_status(current_user, recovery_id):
    """Update recovery status (scheduled -> handed_over -> completed)."""
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    notes = (data.get("handover_notes") or "").strip()

    if new_status not in ("scheduled", "handed_over", "completed"):
        return jsonify({"error": "Invalid recovery status."}), 400

    conn = get_db_connection()
    try:
        rec = conn.execute("SELECT * FROM recovery_records WHERE id = ?", (recovery_id,)).fetchone()
        if not rec:
            return jsonify({"error": "Recovery record not found."}), 404

        allowed_users = {rec["claimant_user_id"], rec["finder_user_id"]}
        if current_user["role"] != "admin" and current_user["id"] not in allowed_users:
            return jsonify({"error": "Not authorized to update this recovery record."}), 403

        if notes:
            conn.execute("UPDATE recovery_records SET handover_notes = ? WHERE id = ?", (notes, recovery_id))

        if new_status == "completed":
            conn.execute(
                "UPDATE recovery_records SET status = 'completed', completed_at = datetime('now') WHERE id = ?",
                (recovery_id,),
            )
        else:
            conn.execute("UPDATE recovery_records SET status = ? WHERE id = ?", (new_status, recovery_id))

        if new_status in ("handed_over", "completed"):
            conn.execute("UPDATE lost_items SET status = 'recovered' WHERE id = ?", (rec["lost_item_id"],))
            conn.execute("UPDATE found_items SET status = 'recovered' WHERE id = ?", (rec["found_item_id"],))

        for target_uid in {rec["claimant_user_id"], rec["finder_user_id"]}:
            if target_uid:
                coordinator.notification_agent.notify_claim_event(
                    conn,
                    target_uid,
                    rec["claim_id"],
                    f"Recovery Status: {new_status.replace('_', ' ').title()}",
                    f"Recovery record #{recovery_id} has been marked as '{new_status.replace('_', ' ')}'.",
                    notif_type="recovery",
                )

        conn.commit()
        return jsonify({"message": f"Recovery status updated to '{new_status}'."})
    finally:
        conn.close()


@app.route("/api/recoveries/<int:recovery_id>/qr", methods=["GET"])
def get_recovery_qr(recovery_id):
    """Generate a scannable PNG QR code for an approved recovery record."""
    token = request.args.get("token", "").strip()
    user = get_current_user()
    if not user and token:
        try:
            payload = serializer.loads(token, max_age=Config.TOKEN_EXPIRY_SECONDS)
            conn_u = get_db_connection()
            try:
                u_row = conn_u.execute("SELECT id, name, email, role FROM users WHERE id = ?", (payload.get("id"),)).fetchone()
                user = dict(u_row) if u_row else None
            finally:
                conn_u.close()
        except (BadSignature, SignatureExpired):
            user = None

    if not user:
        return jsonify({"error": "Authentication required."}), 401

    conn = get_db_connection()
    try:
        rec = conn.execute("SELECT * FROM recovery_records WHERE id = ?", (recovery_id,)).fetchone()
        if not rec:
            return jsonify({"error": "Recovery record not found."}), 404
        allowed_users = {rec["claimant_user_id"], rec["finder_user_id"]}
        if user["role"] != "admin" and user["id"] not in allowed_users:
            return jsonify({"error": "Not authorized to view this QR code."}), 403

        code = rec["recovery_code"] or f"SF-REC-{rec['id']:06d}"
        if not rec["recovery_code"]:
            conn.execute("UPDATE recovery_records SET recovery_code = ? WHERE id = ?", (code, recovery_id))
            conn.commit()

        found_row = conn.execute("SELECT item_name FROM found_items WHERE id = ?", (rec["found_item_id"],)).fetchone()
        qr_payload = json.dumps(
            {
                "app": "SmartFind AI",
                "recovery_id": rec["id"],
                "recovery_code": code,
                "item": found_row["item_name"] if found_row else "Campus Item",
                "status": rec["status"],
            }
        )
        qr_img = qrcode.make(qr_payload)
        buf = io.BytesIO()
        qr_img.save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png", download_name=f"{code}.png")
    finally:
        conn.close()


@app.route("/api/recoveries/verify-qr", methods=["POST"])
@auth_required
def verify_recovery_qr(current_user):
    """Verify a presented recovery code (via QR scan or manual entry) and complete handover."""
    data = request.get_json(silent=True) or {}
    raw_code = (data.get("recovery_code") or "").strip()
    if raw_code.startswith("{"):
        parsed = _safe_json_loads(raw_code, {})
        raw_code = (parsed.get("recovery_code") or "").strip()

    if not raw_code:
        return jsonify({"error": "Recovery code is required."}), 400

    conn = get_db_connection()
    try:
        rec = conn.execute("SELECT * FROM recovery_records WHERE recovery_code = ?", (raw_code,)).fetchone()
        if not rec:
            return jsonify({"error": f"No recovery record found for code '{raw_code}'."}), 404

        if current_user["role"] not in ("admin", "staff") and current_user["id"] != rec["finder_user_id"]:
            return jsonify({"error": "Only an administrator, campus staff, or the item finder can verify handover QR codes."}), 403

        conn.execute(
            "UPDATE recovery_records SET status = 'completed', completed_at = datetime('now') WHERE id = ?",
            (rec["id"],),
        )
        conn.execute("UPDATE lost_items SET status = 'recovered' WHERE id = ?", (rec["lost_item_id"],))
        conn.execute("UPDATE found_items SET status = 'recovered' WHERE id = ?", (rec["found_item_id"],))

        for target_uid in {rec["claimant_user_id"], rec["finder_user_id"]}:
            if target_uid:
                coordinator.notification_agent.notify_claim_event(
                    conn,
                    target_uid,
                    rec["claim_id"],
                    "QR Handover Verified & Completed",
                    f"Recovery code {raw_code} was verified. The item has been officially marked as returned!",
                    notif_type="recovery",
                )
        log_audit_event(
            conn,
            "recovery.qr_verified",
            actor_user_id=current_user["id"],
            target_type="recovery",
            target_id=str(rec["id"]),
            details={"recovery_code": raw_code},
        )
        conn.commit()
        return jsonify({"message": f"QR code {raw_code} verified! Item marked as returned.", "recovery_id": rec["id"]})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Notifications Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/notifications", methods=["GET"])
def get_notifications():
    current_user = get_current_user()
    conn = get_db_connection()
    try:
        if current_user:
            rows = conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id = ? OR user_id IS NULL
                ORDER BY id DESC
                LIMIT 50
                """,
                (current_user["id"],),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id IS NULL
                ORDER BY id DESC
                LIMIT 20
                """
            ).fetchall()

        notifs = [dict(r) for r in rows]
        unread_count = sum(1 for n in notifs if n["is_read"] == 0 and n["user_id"] is not None)
        return jsonify({"notifications": notifs, "unread_count": unread_count})
    finally:
        conn.close()


@app.route("/api/notifications/preferences", methods=["GET", "PUT"])
@auth_required
def notification_preferences(current_user):
    conn = get_db_connection()
    try:
        if request.method == "GET":
            return jsonify({"preferences": coordinator.notification_agent.get_user_preferences(conn, current_user["id"])})

        data = request.get_json(silent=True) or {}
        in_app = 1 if data.get("in_app_enabled", True) else 0
        email_en = 1 if data.get("email_enabled", True) else 0
        rem_en = 1 if data.get("reminder_enabled", True) else 0

        existing = conn.execute(
            "SELECT id FROM notification_preferences WHERE user_id = ?", (current_user["id"],)
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE notification_preferences
                SET in_app_enabled = ?, email_enabled = ?, reminder_enabled = ?, updated_at = datetime('now')
                WHERE user_id = ?
                """,
                (in_app, email_en, rem_en, current_user["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO notification_preferences (user_id, in_app_enabled, email_enabled, reminder_enabled)
                VALUES (?, ?, ?, ?)
                """,
                (current_user["id"], in_app, email_en, rem_en),
            )
        conn.commit()
        return jsonify(
            {
                "message": "Notification preferences saved.",
                "preferences": {
                    "in_app_enabled": bool(in_app),
                    "email_enabled": bool(email_en),
                    "reminder_enabled": bool(rem_en),
                },
            }
        )
    finally:
        conn.close()


@app.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
@auth_required
def mark_notification_read(current_user, notif_id):
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notif_id, current_user["id"]),
        )
        conn.commit()
        return jsonify({"message": "Notification marked as read."})
    finally:
        conn.close()


@app.route("/api/notifications/read-all", methods=["POST"])
@auth_required
def mark_all_notifications_read(current_user):
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ?",
            (current_user["id"],),
        )
        conn.commit()
        return jsonify({"message": "All notifications marked as read."})
    finally:
        conn.close()


@app.route("/api/notifications/stream", methods=["GET"])
def stream_notifications():
    """Real-time Server-Sent Events stream for live in-app notification updates."""
    token = request.args.get("token", "").strip()
    user_id = None
    if token:
        try:
            payload = serializer.loads(token, max_age=Config.TOKEN_EXPIRY_SECONDS)
            user_id = payload.get("id")
        except (BadSignature, SignatureExpired):
            user_id = None

    def event_stream():
        # Emit current notification snapshot (3 quick cycles so WSGI/serverless closes cleanly)
        for _ in range(3):
            conn = get_db_connection()
            try:
                if user_id:
                    unread = conn.execute(
                        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND is_read = 0",
                        (user_id,),
                    ).fetchone()["c"]
                    latest = conn.execute(
                        "SELECT id, title, type FROM notifications WHERE user_id = ? OR user_id IS NULL ORDER BY id DESC LIMIT 1",
                        (user_id,),
                    ).fetchone()
                else:
                    unread = 0
                    latest = conn.execute(
                        "SELECT id, title, type FROM notifications WHERE user_id IS NULL ORDER BY id DESC LIMIT 1"
                    ).fetchone()
                payload_json = json.dumps(
                    {
                        "unread_count": unread,
                        "latest_id": latest["id"] if latest else 0,
                        "latest_title": latest["title"] if latest else "",
                    }
                )
            finally:
                conn.close()
            yield f"data: {payload_json}\n\n"
            time.sleep(5)

    return Response(event_stream(), mimetype="text/event-stream")


@app.route("/api/email-logs", methods=["GET"])
@auth_required
def get_email_logs(current_user):
    """Return email alert history (admins see all; students see only their own)."""
    conn = get_db_connection()
    try:
        if current_user["role"] == "admin":
            rows = conn.execute("SELECT * FROM email_logs ORDER BY id DESC LIMIT 50").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM email_logs WHERE user_id = ? ORDER BY id DESC LIMIT 30",
                (current_user["id"],),
            ).fetchall()
        return jsonify({"email_logs": [dict(r) for r in rows]})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Campus Map, Analytics, & AI Chatbot Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/campus/buildings", methods=["GET"])
def get_campus_buildings():
    """Return campus buildings with coordinates and live lost/found item counts."""
    conn = get_db_connection()
    try:
        lost_rows = conn.execute("SELECT id, item_name, category, lost_location, location_id, status FROM lost_items WHERE status != 'removed'").fetchall()
        found_rows = conn.execute("SELECT id, item_name, category, found_location, location_id, status FROM found_items WHERE status != 'removed'").fetchall()

        buildings = []
        for b in CAMPUS_BUILDINGS:
            b_lost = []
            b_found = []
            for r in lost_rows:
                if r["location_id"] == b["id"] or detect_campus_zone(r["lost_location"]) == b["zone"]:
                    b_lost.append({"id": r["id"], "item_name": r["item_name"], "category": r["category"], "status": r["status"], "item_type": "lost"})
            for r in found_rows:
                if r["location_id"] == b["id"] or detect_campus_zone(r["found_location"]) == b["zone"]:
                    b_found.append({"id": r["id"], "item_name": r["item_name"], "category": r["category"], "status": r["status"], "item_type": "found"})

            buildings.append(
                {
                    **b,
                    "lost_count": len(b_lost),
                    "found_count": len(b_found),
                    "items": (b_lost + b_found)[:6],
                }
            )
        return jsonify({"buildings": buildings})
    finally:
        conn.close()


@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    """Aggregate campus lost/found trends, category breakdowns, hotspots, and recovery metrics."""
    conn = get_db_connection()
    try:
        total_lost = conn.execute("SELECT COUNT(*) AS c FROM lost_items WHERE status != 'removed'").fetchone()["c"]
        total_found = conn.execute("SELECT COUNT(*) AS c FROM found_items WHERE status != 'removed'").fetchone()["c"]
        potential_matches = conn.execute("SELECT COUNT(*) AS c FROM potential_matches WHERE status != 'dismissed'").fetchone()["c"]
        pending_claims = conn.execute("SELECT COUNT(*) AS c FROM ownership_claims WHERE status = 'pending'").fetchone()["c"]
        approved_claims = conn.execute("SELECT COUNT(*) AS c FROM ownership_claims WHERE status = 'approved'").fetchone()["c"]
        completed_recoveries = conn.execute("SELECT COUNT(*) AS c FROM recovery_records WHERE status = 'completed'").fetchone()["c"]

        total_reports = total_lost + total_found
        recovery_rate = round((completed_recoveries / max(total_lost, 1)) * 100, 1) if total_lost else 0.0

        # By Category
        cat_map = {}
        for r in conn.execute("SELECT category, COUNT(*) AS c FROM lost_items WHERE status != 'removed' GROUP BY category").fetchall():
            cat_map.setdefault(r["category"], {"category": r["category"], "lost": 0, "found": 0})["lost"] = r["c"]
        for r in conn.execute("SELECT category, COUNT(*) AS c FROM found_items WHERE status != 'removed' GROUP BY category").fetchall():
            cat_map.setdefault(r["category"], {"category": r["category"], "lost": 0, "found": 0})["found"] = r["c"]

        # By Campus Zone / Building
        zone_map = {b["name"]: {"location": b["name"], "lost": 0, "found": 0} for b in CAMPUS_BUILDINGS}
        for r in conn.execute("SELECT lost_location FROM lost_items WHERE status != 'removed'").fetchall():
            z = detect_campus_zone(r["lost_location"])
            matched_b = next((b["name"] for b in CAMPUS_BUILDINGS if b["zone"] == z), "Other Campus Area")
            zone_map.setdefault(matched_b, {"location": matched_b, "lost": 0, "found": 0})["lost"] += 1
        for r in conn.execute("SELECT found_location FROM found_items WHERE status != 'removed'").fetchall():
            z = detect_campus_zone(r["found_location"])
            matched_b = next((b["name"] for b in CAMPUS_BUILDINGS if b["zone"] == z), "Other Campus Area")
            zone_map.setdefault(matched_b, {"location": matched_b, "lost": 0, "found": 0})["found"] += 1
        by_location = [v for v in zone_map.values() if v["lost"] + v["found"] > 0]
        by_location.sort(key=lambda x: x["lost"] + x["found"], reverse=True)

        # Match confidence distribution
        buckets = {"80-100%": 0, "60-79%": 0, "48-59%": 0}
        for r in conn.execute("SELECT confidence_score FROM potential_matches WHERE status != 'dismissed'").fetchall():
            s = r["confidence_score"]
            if s >= 80:
                buckets["80-100%"] += 1
            elif s >= 60:
                buckets["60-79%"] += 1
            else:
                buckets["48-59%"] += 1

        # Recent date trend
        date_map = {}
        for r in conn.execute("SELECT lost_date AS d, COUNT(*) AS c FROM lost_items WHERE status != 'removed' GROUP BY lost_date").fetchall():
            date_map.setdefault(r["d"], {"date": r["d"], "lost": 0, "found": 0})["lost"] = r["c"]
        for r in conn.execute("SELECT found_date AS d, COUNT(*) AS c FROM found_items WHERE status != 'removed' GROUP BY found_date").fetchall():
            date_map.setdefault(r["d"], {"date": r["d"], "lost": 0, "found": 0})["found"] = r["c"]
        recent_trend = sorted(date_map.values(), key=lambda x: x["date"])[-10:]

        return jsonify(
            {
                "summary": {
                    "total_lost": total_lost,
                    "total_found": total_found,
                    "total_reports": total_reports,
                    "potential_matches": potential_matches,
                    "pending_claims": pending_claims,
                    "approved_claims": approved_claims,
                    "completed_recoveries": completed_recoveries,
                    "recovery_rate_pct": recovery_rate,
                },
                "by_category": sorted(cat_map.values(), key=lambda x: x["lost"] + x["found"], reverse=True),
                "by_location": by_location,
                "match_confidence_buckets": [{"range": k, "count": v} for k, v in buckets.items()],
                "recent_trend": recent_trend,
            }
        )
    finally:
        conn.close()


@app.route("/api/chatbot", methods=["POST"])
def chatbot_endpoint():
    """AI Chatbot Assistant to search items, guide reporting, and answer questions."""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    language = (data.get("language") or "en").strip().lower()

    conn = get_db_connection()
    try:
        result = chatbot_agent.respond(conn, message, language)
        return jsonify(result)
    finally:
        conn.close()


@app.route("/api/support", methods=["GET", "POST"])
def support_tickets():
    """Submit or inspect campus feedback & support requests."""
    current_user = get_current_user()
    conn = get_db_connection()
    try:
        if request.method == "GET":
            if not current_user:
                return jsonify({"error": "Authentication required."}), 401
            if current_user["role"] == "admin":
                rows = conn.execute("SELECT * FROM support_tickets ORDER BY id DESC LIMIT 50").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM support_tickets WHERE user_id = ? ORDER BY id DESC LIMIT 20",
                    (current_user["id"],),
                ).fetchall()
            return jsonify({"tickets": [dict(r) for r in rows]})

        data = request.get_json(silent=True) or {}
        name = (data.get("name") or (current_user["name"] if current_user else "")).strip()
        email = (data.get("email") or (current_user["email"] if current_user else "")).strip()
        topic = (data.get("topic") or "General").strip()
        message = (data.get("message") or "").strip()
        if not name or not email or not message:
            return jsonify({"error": "Name, email, and message are required."}), 400

        cursor = conn.execute(
            "INSERT INTO support_tickets (user_id, name, email, topic, message) VALUES (?, ?, ?, ?, ?)",
            (current_user["id"] if current_user else None, name, email, topic, message),
        )
        conn.commit()
        return jsonify({"message": "Support request submitted. Our campus team will review it shortly.", "id": cursor.lastrowid}), 201
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Admin Dashboard Endpoints
# ---------------------------------------------------------------------------

@app.route("/api/admin/overview", methods=["GET"])
@admin_required
def admin_overview(current_user):
    conn = get_db_connection()
    try:
        total_lost = conn.execute("SELECT COUNT(*) AS c FROM lost_items WHERE status != 'removed'").fetchone()["c"]
        total_found = conn.execute("SELECT COUNT(*) AS c FROM found_items WHERE status != 'removed'").fetchone()["c"]
        potential_matches = conn.execute("SELECT COUNT(*) AS c FROM potential_matches WHERE status != 'dismissed'").fetchone()["c"]
        pending_claims = conn.execute("SELECT COUNT(*) AS c FROM ownership_claims WHERE status = 'pending'").fetchone()["c"]
        returned_items = conn.execute("SELECT COUNT(*) AS c FROM recovery_records WHERE status = 'completed'").fetchone()["c"]

        lost_rows = conn.execute("SELECT * FROM lost_items WHERE status != 'removed' ORDER BY id DESC").fetchall()
        found_rows = conn.execute("SELECT * FROM found_items WHERE status != 'removed' ORDER BY id DESC").fetchall()
        claim_rows = conn.execute(
            """
            SELECT oc.*, u.name AS claimant_name
            FROM ownership_claims oc
            JOIN users u ON oc.claimant_user_id = u.id
            ORDER BY oc.id DESC
            """
        ).fetchall()

        claims_list = []
        for r in claim_rows:
            lost_r = conn.execute("SELECT * FROM lost_items WHERE id = ?", (r["lost_item_id"],)).fetchone()
            found_r = conn.execute("SELECT * FROM found_items WHERE id = ?", (r["found_item_id"],)).fetchone()
            rec_r = conn.execute("SELECT * FROM recovery_records WHERE claim_id = ?", (r["id"],)).fetchone()
            claims_list.append(
                {
                    "id": r["id"],
                    "match_id": r["match_id"],
                    "claimant_name": r["claimant_name"],
                    "questions": _safe_json_loads(r["questions_json"], []),
                    "answers": _safe_json_loads(r["answers_json"], []),
                    "ai_review_notes": r["ai_review_notes"],
                    "status": r["status"],
                    "created_at": r["created_at"],
                    "lost_item": serialize_item(lost_r, "lost", current_user) if lost_r else None,
                    "found_item": serialize_item(found_r, "found", current_user) if found_r else None,
                    "recovery": dict(rec_r) if rec_r else None,
                }
            )

        lost_serialized = [serialize_item(r, "lost", current_user, include_private_contact=True) for r in lost_rows]
        found_serialized = [serialize_item(r, "found", current_user, include_private_contact=True) for r in found_rows]
        suspicious_items = [it for it in (lost_serialized + found_serialized) if it.get("is_suspicious")]
        all_matches = _fetch_enriched_matches(conn, current_user)
        uncertain_matches = [m for m in all_matches if m["confidence_score"] < 65.0]
        task_rows = conn.execute("SELECT * FROM agent_tasks ORDER BY id DESC LIMIT 30").fetchall()

        return jsonify(
            {
                "stats": {
                    "total_lost": total_lost,
                    "total_found": total_found,
                    "potential_matches": potential_matches,
                    "pending_claims": pending_claims,
                    "returned_items": returned_items,
                    "suspicious_count": len(suspicious_items),
                    "uncertain_match_count": len(uncertain_matches),
                    "gemini_vision_enabled": bool(Config.GEMINI_API_KEY),
                },
                "system_health": {
                    "database_dialect": getattr(conn, "dialect", "sqlite"),
                    "gemini_vision_enabled": bool(Config.GEMINI_API_KEY),
                    "smtp_configured": bool(Config.SMTP_HOST),
                    "rate_limit_enabled": bool(Config.RATE_LIMIT_ENABLED),
                    "active_agents": 10,
                },
                "lost_items": lost_serialized,
                "found_items": found_serialized,
                "suspicious_items": suspicious_items,
                "uncertain_matches": uncertain_matches,
                "agent_tasks": [dict(t) for t in task_rows],
                "claims": claims_list,
            }
        )
    finally:
        conn.close()


@app.route("/api/admin/items/<item_type>/<int:item_id>", methods=["DELETE"])
@admin_required
def admin_remove_item(current_user, item_type, item_id):
    if item_type not in ("lost", "found"):
        return jsonify({"error": "Invalid item type."}), 400

    table = "lost_items" if item_type == "lost" else "found_items"
    conn = get_db_connection()
    try:
        row = conn.execute(f"SELECT id FROM {table} WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return jsonify({"error": "Item not found."}), 404

        conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))
        log_audit_event(
            conn,
            "admin.item_removed",
            actor_user_id=current_user["id"],
            target_type=item_type,
            target_id=str(item_id),
        )
        conn.commit()
        return jsonify({"message": f"{item_type.title()} report #{item_id} removed."})
    finally:
        conn.close()


@app.route("/api/admin/items/<item_type>/<int:item_id>/trust", methods=["POST"])
@admin_required
def admin_clear_suspicious(current_user, item_type, item_id):
    """Clear suspicious/spam flag on a verified legitimate report."""
    if item_type not in ("lost", "found"):
        return jsonify({"error": "Invalid item type."}), 400
    table = "lost_items" if item_type == "lost" else "found_items"
    conn = get_db_connection()
    try:
        conn.execute(
            f"UPDATE {table} SET is_suspicious = 0, trust_score = 100.0, spam_flags_json = '[]' WHERE id = ?",
            (item_id,),
        )
        log_audit_event(
            conn,
            "admin.item_trust_cleared",
            actor_user_id=current_user["id"],
            target_type=item_type,
            target_id=str(item_id),
        )
        conn.commit()
        return jsonify({"message": f"{item_type.title()} report #{item_id} marked as trusted."})
    finally:
        conn.close()


@app.route("/api/admin/tasks", methods=["GET"])
@admin_required
def admin_list_tasks(current_user):
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT * FROM agent_tasks ORDER BY id DESC LIMIT 50").fetchall()
        return jsonify({"tasks": [dict(r) for r in rows]})
    finally:
        conn.close()


@app.route("/api/admin/tasks/run", methods=["POST"])
@roles_required("staff", "admin")
def admin_run_tasks(current_user):
    """Enqueue optional unclaimed item reminder sweep and execute pending/retrying tasks."""
    data = request.get_json(silent=True) or {}
    include_reminders = bool(data.get("include_reminders", True))
    days_threshold = int(data.get("days_threshold", 7))

    conn = get_db_connection()
    try:
        if include_reminders:
            task_runner.enqueue(conn, "unclaimed_reminder_sweep", {"days_threshold": days_threshold})
            conn.commit()
        processed = task_runner.process_pending(conn, coordinator)
        log_audit_event(
            conn,
            "admin.tasks_executed",
            actor_user_id=current_user["id"],
            target_type="agent_tasks",
            details={"count": len(processed)},
        )
        conn.commit()
        return jsonify({"message": f"Processed {len(processed)} background agent task(s).", "processed": processed})
    finally:
        conn.close()


@app.route("/api/admin/users", methods=["GET"])
@admin_required
def admin_list_users(current_user):
    conn = get_db_connection()
    try:
        rows = conn.execute(
            "SELECT id, name, email, role, is_verified, is_active, consent_accepted, created_at FROM users ORDER BY id DESC"
        ).fetchall()
        users = []
        for r in rows:
            d = dict(r)
            d["is_verified"] = bool(d.get("is_verified"))
            d["is_active"] = bool(d.get("is_active", 1))
            d["consent_accepted"] = bool(d.get("consent_accepted", 1))
            users.append(d)
        return jsonify({"users": users})
    finally:
        conn.close()


@app.route("/api/admin/users/<int:user_id>", methods=["PATCH"])
@admin_required
def admin_update_user(current_user, user_id):
    data = request.get_json(silent=True) or {}
    new_role = data.get("role")
    is_active = data.get("is_active")

    if user_id == current_user["id"] and (
        (new_role and new_role != "admin") or is_active is False
    ):
        return jsonify({"error": "Administrators cannot demote or deactivate their own active session."}), 400

    conn = get_db_connection()
    try:
        target = conn.execute("SELECT id, role, is_active FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            return jsonify({"error": "User not found."}), 404

        if new_role is not None:
            if new_role not in ("student", "staff", "admin"):
                return jsonify({"error": "Role must be student, staff, or admin."}), 400
            role_row = conn.execute("SELECT id FROM roles WHERE name = ?", (new_role,)).fetchone()
            conn.execute(
                "UPDATE users SET role = ?, role_id = ? WHERE id = ?",
                (new_role, role_row["id"] if role_row else None, user_id),
            )

        if is_active is not None:
            conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))

        log_audit_event(
            conn,
            "admin.user_updated",
            actor_user_id=current_user["id"],
            target_type="user",
            target_id=str(user_id),
            details={"role": new_role, "is_active": is_active},
        )
        conn.commit()
        return jsonify({"message": f"User #{user_id} updated."})
    finally:
        conn.close()


@app.route("/api/admin/audit-logs", methods=["GET"])
@admin_required
def admin_audit_logs(current_user):
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT al.*, u.name AS actor_name, u.email AS actor_email
            FROM audit_logs al
            LEFT JOIN users u ON al.actor_user_id = u.id
            ORDER BY al.id DESC
            LIMIT 100
            """
        ).fetchall()
        logs = []
        for r in rows:
            d = dict(r)
            d["details"] = _safe_json_loads(d.pop("details_json", "{}"), {})
            logs.append(d)
        return jsonify({"audit_logs": logs})
    finally:
        conn.close()


@app.route("/api/admin/backup", methods=["GET"])
@admin_required
def admin_backup_export(current_user):
    conn = get_db_connection()
    try:
        snapshot = export_safe_backup_dict(conn)
        log_audit_event(conn, "admin.backup_exported", actor_user_id=current_user["id"], target_type="database")
        conn.commit()
        return jsonify(snapshot)
    finally:
        conn.close()


@app.route("/api/privacy/export", methods=["GET"])
@auth_required
def export_my_privacy_data(current_user):
    """Allow students/users to download their own personal reports and claims safely."""
    conn = get_db_connection()
    try:
        lost = conn.execute("SELECT * FROM lost_items WHERE user_id = ?", (current_user["id"],)).fetchall()
        found = conn.execute("SELECT * FROM found_items WHERE user_id = ?", (current_user["id"],)).fetchall()
        claims = conn.execute(
            "SELECT id, match_id, status, created_at FROM ownership_claims WHERE claimant_user_id = ?",
            (current_user["id"],),
        ).fetchall()
        return jsonify(
            {
                "user": current_user,
                "lost_items": [serialize_item(r, "lost", current_user, include_private_contact=True) for r in lost],
                "found_items": [serialize_item(r, "found", current_user, include_private_contact=True) for r in found],
                "claims": [dict(c) for c in claims],
            }
        )
    finally:
        conn.close()


@app.route("/api/admin/announcements", methods=["POST"])
@admin_required
def admin_create_announcement(current_user):
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()

    if not title or not message:
        return jsonify({"error": "Announcement title and message are required."}), 400

    conn = get_db_connection()
    try:
        ann_id = coordinator.notification_agent.create_announcement(conn, title, message)
        conn.commit()
        return jsonify({"message": "Campus announcement published.", "id": ann_id}), 201
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
