"""
SQLAlchemy ORM models for SmartFind AI.
Supports both PostgreSQL (via DATABASE_URL) in production and SQLite locally.
Models: Role, User, LostItem, FoundItem, ImageAsset, AIMatch, OwnershipClaim,
Notification, RecoveryRecord, AuditLog, AgentTask, NotificationPreference,
EmailLog, and SupportTicket.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import declarative_base


Base = declarative_base()


def utcnow_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(32), nullable=False, unique=True)  # student, staff, admin
    description = Column(String(255), nullable=False, default="", server_default=text("''"))
    permissions_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="student", server_default=text("'student'"))
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True)
    is_verified = Column(Integer, nullable=False, default=0, server_default=text("0"))
    is_active = Column(Integer, nullable=False, default=1, server_default=text("1"))
    consent_accepted = Column(Integer, nullable=False, default=1, server_default=text("1"))
    verification_code = Column(String(16), nullable=False, default="", server_default=text("''"))
    verification_sent_at = Column(String(32), nullable=False, default="", server_default=text("''"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class LostItem(Base):
    __tablename__ = "lost_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    item_name = Column(String(180), nullable=False)
    category = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    image_path = Column(String(255), nullable=False, default="", server_default=text("''"))
    visual_features_json = Column(Text, nullable=False, default="{}", server_default=text("'{}'"))
    lost_date = Column(String(20), nullable=False)
    lost_location = Column(String(180), nullable=False)
    location_id = Column(String(64), nullable=False, default="", server_default=text("''"))
    contact_email = Column(String(180), nullable=False)
    trust_score = Column(Float, nullable=False, default=100.0, server_default=text("100.0"))
    is_suspicious = Column(Integer, nullable=False, default=0, server_default=text("0"))
    spam_flags_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    status = Column(String(32), nullable=False, default="open", server_default=text("'open'"), index=True)
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class FoundItem(Base):
    __tablename__ = "found_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    item_name = Column(String(180), nullable=False)
    category = Column(String(80), nullable=False)
    description = Column(Text, nullable=False)
    image_path = Column(String(255), nullable=False, default="", server_default=text("''"))
    visual_features_json = Column(Text, nullable=False, default="{}", server_default=text("'{}'"))
    found_date = Column(String(20), nullable=False)
    found_location = Column(String(180), nullable=False)
    location_id = Column(String(64), nullable=False, default="", server_default=text("''"))
    finder_contact = Column(String(180), nullable=False)
    trust_score = Column(Float, nullable=False, default=100.0, server_default=text("100.0"))
    is_suspicious = Column(Integer, nullable=False, default=0, server_default=text("0"))
    spam_flags_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    status = Column(String(32), nullable=False, default="open", server_default=text("'open'"), index=True)
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class ImageAsset(Base):
    __tablename__ = "images"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_type = Column(String(16), nullable=False)  # lost | found
    item_id = Column(Integer, nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    mime_type = Column(String(64), nullable=False, default="image/png", server_default=text("'image/png'"))
    size_bytes = Column(Integer, nullable=False, default=0, server_default=text("0"))
    dhash = Column(String(32), nullable=False, default="", server_default=text("''"))
    dominant_colors_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    visual_summary = Column(Text, nullable=False, default="", server_default=text("''"))
    analysis_mode = Column(String(48), nullable=False, default="local_vision_fallback", server_default=text("'local_vision_fallback'"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class AIMatch(Base):
    __tablename__ = "potential_matches"
    __table_args__ = (UniqueConstraint("lost_item_id", "found_item_id", name="uq_lost_found_pair"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    lost_item_id = Column(Integer, ForeignKey("lost_items.id", ondelete="CASCADE"), nullable=False)
    found_item_id = Column(Integer, ForeignKey("found_items.id", ondelete="CASCADE"), nullable=False)
    confidence_score = Column(Float, nullable=False, index=True)
    image_score = Column(Float, nullable=False, default=0.0, server_default=text("0.0"))
    text_score = Column(Float, nullable=False, default=0.0, server_default=text("0.0"))
    location_score = Column(Float, nullable=False, default=0.0, server_default=text("0.0"))
    time_score = Column(Float, nullable=False, default=0.0, server_default=text("0.0"))
    location_time_score = Column(Float, nullable=False, default=0.0, server_default=text("0.0"))
    reasons_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    status = Column(String(32), nullable=False, default="pending", server_default=text("'pending'"))
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    admin_review_note = Column(Text, nullable=False, default="", server_default=text("''"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class OwnershipClaim(Base):
    __tablename__ = "ownership_claims"

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(Integer, ForeignKey("potential_matches.id", ondelete="CASCADE"), nullable=False)
    lost_item_id = Column(Integer, ForeignKey("lost_items.id", ondelete="CASCADE"), nullable=False)
    found_item_id = Column(Integer, ForeignKey("found_items.id", ondelete="CASCADE"), nullable=False)
    claimant_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    questions_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    answers_json = Column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    ai_review_notes = Column(Text, nullable=False, default="", server_default=text("''"))
    status = Column(String(32), nullable=False, default="pending", server_default=text("'pending'"))
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(String(32), nullable=True)
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    match_id = Column(Integer, ForeignKey("potential_matches.id", ondelete="SET NULL"), nullable=True)
    claim_id = Column(Integer, ForeignKey("ownership_claims.id", ondelete="SET NULL"), nullable=True)
    type = Column(String(32), nullable=False, default="match", server_default=text("'match'"))
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class RecoveryRecord(Base):
    __tablename__ = "recovery_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("ownership_claims.id", ondelete="CASCADE"), nullable=False, unique=True)
    lost_item_id = Column(Integer, ForeignKey("lost_items.id", ondelete="CASCADE"), nullable=False)
    found_item_id = Column(Integer, ForeignKey("found_items.id", ondelete="CASCADE"), nullable=False)
    claimant_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    finder_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recovery_code = Column(String(48), nullable=False, default="", server_default=text("''"))
    status = Column(String(32), nullable=False, default="scheduled", server_default=text("'scheduled'"))
    handover_notes = Column(Text, nullable=False, default="", server_default=text("''"))
    completed_at = Column(String(32), nullable=True)
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(120), nullable=False, index=True)
    target_type = Column(String(64), nullable=False, default="", server_default=text("''"))
    target_id = Column(String(64), nullable=False, default="", server_default=text("''"))
    ip_address = Column(String(64), nullable=False, default="", server_default=text("''"))
    details_json = Column(Text, nullable=False, default="{}", server_default=text("'{}'"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_type = Column(String(64), nullable=False, index=True)
    payload_json = Column(Text, nullable=False, default="{}", server_default=text("'{}'"))
    status = Column(String(24), nullable=False, default="pending", server_default=text("'pending'"), index=True)
    attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    max_attempts = Column(Integer, nullable=False, default=3, server_default=text("3"))
    last_error = Column(Text, nullable=False, default="", server_default=text("''"))
    result_json = Column(Text, nullable=False, default="{}", server_default=text("'{}'"))
    scheduled_for = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))
    completed_at = Column(String(32), nullable=True)
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    in_app_enabled = Column(Integer, nullable=False, default=1, server_default=text("1"))
    email_enabled = Column(Integer, nullable=False, default=1, server_default=text("1"))
    reminder_enabled = Column(Integer, nullable=False, default=1, server_default=text("1"))
    updated_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class EmailLog(Base):
    __tablename__ = "email_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    recipient_email = Column(String(180), nullable=False)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    delivery_status = Column(String(48), nullable=False, default="logged_locally", server_default=text("'logged_locally'"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), nullable=False)
    topic = Column(String(120), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="open", server_default=text("'open'"))
    created_at = Column(String(32), nullable=False, default=utcnow_str, server_default=text("CURRENT_TIMESTAMP"))
