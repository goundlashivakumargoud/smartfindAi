"""
Main Flask application for SmartFind AI.
Provides REST API endpoints for authentication, lost/found item reporting,
validated image uploads, multi-agent AI matching, ownership verification,
notifications, recovery tracking, and administrator management.
"""
import io
import json
import uuid
from functools import wraps
from pathlib import Path
from PIL import Image
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from database import get_db_connection, init_db
from database.seed import seed_database
from agents import CoordinatorAgent
from agents.ownership_verification_agent import sanitize_sensitive_text


app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

# Ensure upload folder exists
Path(Config.UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)

# Token serializer and Multi-Agent Coordinator
serializer = URLSafeTimedSerializer(Config.SECRET_KEY)
coordinator = CoordinatorAgent()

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
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?",
            (payload.get("id"),),
        ).fetchone()
        return dict(user) if user else None
    finally:
        conn.close()


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return fn(user, *args, **kwargs)

    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Administrator privileges required."}), 403
        return fn(user, *args, **kwargs)

    return wrapper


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

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if len(name) < 2:
        return jsonify({"error": "Please provide your full name (at least 2 characters)."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    conn = get_db_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        pw_hash = generate_password_hash(password)
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'student')",
            (name, email, pw_hash),
        )
        conn.commit()
        user_row = conn.execute(
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

        token = create_auth_token(user_row)
        return jsonify({"token": token, "user": dict(user_row)}), 201
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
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
            return jsonify({"error": "Invalid email or password."}), 401

        token = create_auth_token(user_row)
        safe_user = {
            "id": user_row["id"],
            "name": user_row["name"],
            "email": user_row["email"],
            "role": user_row["role"],
            "created_at": user_row["created_at"],
        }
        return jsonify({"token": token, "user": safe_user})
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

        # Apply search and attribute filters
        filtered = []
        for item in items:
            if category and category.lower() != "all" and item["category"].lower() != category.lower():
                continue
            if status and status.lower() != "all" and item["status"].lower() != status.lower():
                continue
            if query:
                haystack = f"{item['item_name']} {item['category']} {item['description']} {item['location']}".lower()
                if query not in haystack:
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
                    "location_time_score": m["location_time_score"],
                    "reasons": _safe_json_loads(m["reasons_json"], []),
                    "status": m["status"],
                    "matched_item": serialize_item(other_row, other_type, current_user),
                }
            )

        return jsonify({"item": item_data, "matches": related_matches})
    finally:
        conn.close()


@app.route("/api/lost-items", methods=["POST"])
def create_lost_item():
    """Submit a new lost item report, analyze its image, and run AI matching."""
    current_user = get_current_user()
    form = request.form if request.form else (request.get_json(silent=True) or {})

    item_name = (form.get("item_name") or "").strip()
    category = (form.get("category") or "").strip()
    raw_desc = (form.get("description") or "").strip()
    lost_date = (form.get("lost_date") or "").strip()
    lost_location = (form.get("lost_location") or "").strip()
    contact_email = (form.get("contact_email") or (current_user["email"] if current_user else "")).strip()

    if not all([item_name, category, raw_desc, lost_date, lost_location, contact_email]):
        return jsonify({"error": "All required fields (name, category, description, date, location, email) must be filled."}), 400

    description, redacted = sanitize_sensitive_text(raw_desc)

    try:
        image_filename = save_validated_image(request.files.get("image"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    visual_features = coordinator.analyze_image(image_filename) if image_filename else {}

    conn = get_db_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO lost_items
            (user_id, item_name, category, description, image_path, visual_features_json, lost_date, lost_location, contact_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                contact_email,
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid

        # Trigger multi-agent matching scan immediately
        matches = coordinator.run_matching_scan(conn, target_type="lost", target_id=new_id, min_score=48.0)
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
    """Submit a new found item report, analyze its image, and run AI matching."""
    current_user = get_current_user()
    form = request.form if request.form else (request.get_json(silent=True) or {})

    item_name = (form.get("item_name") or "").strip()
    category = (form.get("category") or "").strip()
    raw_desc = (form.get("description") or "").strip()
    found_date = (form.get("found_date") or "").strip()
    found_location = (form.get("found_location") or "").strip()
    finder_contact = (form.get("finder_contact") or (current_user["email"] if current_user else "")).strip()

    if not all([item_name, category, raw_desc, found_date, found_location, finder_contact]):
        return jsonify({"error": "All required fields (name, category, description, date, location, contact) must be filled."}), 400

    description, redacted = sanitize_sensitive_text(raw_desc)

    try:
        image_filename = save_validated_image(request.files.get("image"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    visual_features = coordinator.analyze_image(image_filename) if image_filename else {}

    conn = get_db_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO found_items
            (user_id, item_name, category, description, image_path, visual_features_json, found_date, found_location, finder_contact)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                finder_contact,
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid

        # Trigger multi-agent matching scan immediately
        matches = coordinator.run_matching_scan(conn, target_type="found", target_id=new_id, min_score=48.0)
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
        if current_user["role"] == "admin":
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
                and (current_user["role"] == "admin" or is_finder)
                and r["claimant_user_id"] != current_user["id"]
            )

            recovery_data = dict(rec_row) if rec_row else None
            # Only share approved handover contact info to verified claim participants or admin
            if recovery_data and found_row and (
                current_user["role"] == "admin"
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

        if current_user["role"] != "admin" and not is_finder:
            return jsonify({"error": "Only an administrator or the item finder can review this claim."}), 403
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
            conn.execute(
                """
                INSERT INTO recovery_records
                (claim_id, lost_item_id, found_item_id, claimant_user_id, finder_user_id, status, handover_notes)
                VALUES (?, ?, ?, ?, ?, 'scheduled', ?)
                """,
                (
                    claim_id,
                    claim["lost_item_id"],
                    claim["found_item_id"],
                    claim["claimant_user_id"],
                    found_row["user_id"] if found_row else None,
                    default_notes,
                ),
            )
            coordinator.notification_agent.notify_claim_event(
                conn,
                claim["claimant_user_id"],
                claim_id,
                "Ownership Claim Approved!",
                f"Your claim for '{found_row['item_name']}' was approved. Handover details: {default_notes}",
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

        return jsonify(
            {
                "stats": {
                    "total_lost": total_lost,
                    "total_found": total_found,
                    "potential_matches": potential_matches,
                    "pending_claims": pending_claims,
                    "returned_items": returned_items,
                    "gemini_vision_enabled": bool(Config.GEMINI_API_KEY),
                },
                "lost_items": [serialize_item(r, "lost", current_user, include_private_contact=True) for r in lost_rows],
                "found_items": [serialize_item(r, "found", current_user, include_private_contact=True) for r in found_rows],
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
        conn.commit()
        return jsonify({"message": f"{item_type.title()} report #{item_id} removed."})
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
