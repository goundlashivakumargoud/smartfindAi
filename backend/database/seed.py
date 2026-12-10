"""
Database seeding helper for SmartFind AI.
Creates demo accounts, sample lost & found items with generated Pillow images,
initial multi-agent matches, and a welcome campus announcement when the database is empty.
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw
from werkzeug.security import generate_password_hash
from config import Config


def _create_sample_image(filename: str, bg_color: tuple, accent_color: tuple, shape: str) -> str:
    """Create a clean, deterministic sample item image if not already bundled."""
    bundled_path = Path(Config.BUNDLED_UPLOAD_FOLDER) / filename
    if bundled_path.exists():
        return filename

    upload_dir = Path(Config.UPLOAD_FOLDER)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / filename

    img = Image.new("RGB", (480, 360), (241, 245, 249))
    draw = ImageDraw.Draw(img)

    # Soft studio card background
    draw.rounded_rectangle([24, 24, 456, 336], radius=24, fill=(255, 255, 255), outline=(203, 213, 225), width=3)

    if shape == "headphones":
        draw.arc([150, 75, 330, 255], start=180, end=360, fill=bg_color, width=20)
        draw.rounded_rectangle([135, 165, 180, 265], radius=16, fill=bg_color, outline=accent_color, width=4)
        draw.rounded_rectangle([300, 165, 345, 265], radius=16, fill=bg_color, outline=accent_color, width=4)
    elif shape == "bottle":
        draw.rounded_rectangle([195, 75, 285, 105], radius=8, fill=accent_color)
        draw.rounded_rectangle([180, 102, 300, 295], radius=22, fill=bg_color, outline=accent_color, width=4)
        draw.rectangle([184, 175, 296, 205], fill=accent_color)
    elif shape == "wallet":
        draw.rounded_rectangle([130, 115, 350, 255], radius=18, fill=bg_color, outline=accent_color, width=4)
        draw.line([135, 160, 345, 160], fill=accent_color, width=3)
        draw.rounded_rectangle([275, 172, 352, 204], radius=8, fill=accent_color)
    elif shape == "backpack":
        draw.arc([205, 65, 275, 120], start=180, end=360, fill=accent_color, width=10)
        draw.rounded_rectangle([155, 95, 325, 285], radius=30, fill=bg_color, outline=accent_color, width=4)
        draw.rounded_rectangle([180, 185, 300, 265], radius=14, fill=accent_color)
    else:
        draw.rounded_rectangle([150, 100, 330, 260], radius=20, fill=bg_color, outline=accent_color, width=4)

    img.save(file_path, format="PNG")
    return filename


def seed_database(conn, coordinator_agent) -> None:
    """Populate initial demo data if the users table is empty."""
    existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
    if existing_users > 0:
        return

    # 1. Demo Users (marked verified for immediate testing, linked to RBAC roles)
    role_rows = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM roles").fetchall()}
    users = [
        ("Campus Admin", "admin@smartfind.edu", generate_password_hash("Admin@123"), "admin", role_rows.get("admin"), 1),
        ("Desk Staff", "staff@smartfind.edu", generate_password_hash("Staff@123"), "staff", role_rows.get("staff"), 1),
        ("Alex Rivera", "alex@smartfind.edu", generate_password_hash("Student@123"), "student", role_rows.get("student"), 1),
        ("Priya Sharma", "priya@smartfind.edu", generate_password_hash("Student@123"), "student", role_rows.get("student"), 1),
    ]
    conn.executemany(
        "INSERT INTO users (name, email, password_hash, role, role_id, is_verified) VALUES (?, ?, ?, ?, ?, ?)",
        users,
    )
    conn.commit()

    alex_id = conn.execute("SELECT id FROM users WHERE email = 'alex@smartfind.edu'").fetchone()["id"]
    priya_id = conn.execute("SELECT id FROM users WHERE email = 'priya@smartfind.edu'").fetchone()["id"]

    # 2. Sample Images
    img_lost_hp = _create_sample_image("sample_lost_headphones.png", (24, 52, 104), (148, 163, 184), "headphones")
    img_found_hp = _create_sample_image("sample_found_headphones.png", (28, 58, 114), (160, 174, 192), "headphones")
    img_lost_bottle = _create_sample_image("sample_lost_bottle.png", (175, 185, 198), (37, 99, 235), "bottle")
    img_found_bottle = _create_sample_image("sample_found_bottle.png", (168, 178, 192), (30, 64, 175), "bottle")
    img_lost_wallet = _create_sample_image("sample_lost_wallet.png", (32, 34, 38), (100, 116, 139), "wallet")
    img_found_bag = _create_sample_image("sample_found_backpack.png", (120, 76, 48), (68, 44, 28), "backpack")

    # 3. Sample Lost Items
    lost_samples = [
        (
            alex_id,
            "Sony WH-1000XM5 Wireless Headphones",
            "Electronics",
            "Midnight navy blue over-ear noise cancelling headphones with a small silver scratch on the left earcup.",
            img_lost_hp,
            "2026-12-08",
            "Central Library 2nd Floor",
            "alex@smartfind.edu",
        ),
        (
            alex_id,
            "Silver Hydro Flask Water Bottle 32oz",
            "Water Bottles & Accessories",
            "Brushed silver stainless steel insulated bottle with a blue cap and a robotics club sticker.",
            img_lost_bottle,
            "2026-12-09",
            "Engineering Block Lab 204",
            "alex@smartfind.edu",
        ),
        (
            priya_id,
            "Black Leather Cardholder Wallet",
            "ID & Wallet",
            "Slim black leather cardholder wallet containing transit card and library pass, left near seating area.",
            img_lost_wallet,
            "2026-12-09",
            "Campus Cafeteria",
            "priya@smartfind.edu",
        ),
    ]

    for row in lost_samples:
        vis = json.dumps(coordinator_agent.analyze_image(row[4]))
        conn.execute(
            """
            INSERT INTO lost_items
            (user_id, item_name, category, description, image_path, visual_features_json, lost_date, lost_location, contact_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (row[0], row[1], row[2], row[3], row[4], vis, row[5], row[6], row[7]),
        )

    # 4. Sample Found Items
    found_samples = [
        (
            priya_id,
            "Dark Blue Over-Ear Wireless Headphones",
            "Electronics",
            "Found navy blue Sony wireless headphones on a study desk near the window. Has a faint mark on one earcup.",
            img_found_hp,
            "2026-12-08",
            "Main Library Reading Room",
            "priya@smartfind.edu",
        ),
        (
            priya_id,
            "Silver Stainless Insulated Bottle",
            "Water Bottles & Accessories",
            "Silver 32oz metal flask with blue lid and club decal left next to workstation 12.",
            img_found_bottle,
            "2026-12-09",
            "CS & Engineering Building",
            "priya@smartfind.edu",
        ),
        (
            alex_id,
            "Brown Canvas Campus Backpack",
            "Bags & Backpacks",
            "Medium brown canvas backpack left near the bleachers after evening intramurals.",
            img_found_bag,
            "2026-12-07",
            "Sports Complex",
            "alex@smartfind.edu",
        ),
    ]

    for row in found_samples:
        vis = json.dumps(coordinator_agent.analyze_image(row[4]))
        conn.execute(
            """
            INSERT INTO found_items
            (user_id, item_name, category, description, image_path, visual_features_json, found_date, found_location, finder_contact)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (row[0], row[1], row[2], row[3], row[4], vis, row[5], row[6], row[7]),
        )

    conn.commit()

    # 5. Run Coordinator Agent to generate initial ranked matches & notifications
    coordinator_agent.run_matching_scan(conn, min_score=48.0)

    # 6. Welcome Campus Announcement
    coordinator_agent.notification_agent.create_announcement(
        conn,
        "Welcome to SmartFind AI Campus Lost & Found",
        (
            "SmartFind AI uses a 6-agent AI pipeline to help connect lost and found items across campus. "
            "Remember: AI match scores are advisory only and never replace proper ownership verification."
        ),
    )
    conn.commit()
