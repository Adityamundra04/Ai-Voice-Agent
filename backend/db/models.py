"""
Database tables. Multi-tenant: every row has user_id and every
query must filter by it. Migrations: Alembic.
"""

import json
import uuid
from datetime import datetime
from typing import Any, Optional, List

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from backend.db.base import Base


class EmbeddingVector(TypeDecorator):
    """
    Stores 384-dimensional embedding vectors transparently as JSONB.
    Handles both list outputs from asyncpg/JSONB and string formats safely without crashing.
    """
    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if hasattr(value, "tolist"):
            return value.tolist()
        return list(value)

    def process_result_value(self, value: Any, dialect: Any) -> Optional[List[float]]:
        if value is None:
            return None
        if isinstance(value, list):
            return [float(x) for x in value]
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [float(x) for x in parsed]
            except Exception:
                return [float(x) for x in value.strip("[]").split(",") if x.strip()]
        return [float(x) for x in value]


def _uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    whatsapp_number: Mapped[str | None] = mapped_column(String(20))


class AgentProfile(TimestampMixin, Base):
    __tablename__ = "agent_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(60), default="Riya")
    greeting: Mapped[str | None] = mapped_column(Text)
    languages: Mapped[str] = mapped_column(String(20), default="hi,en")
    tone: Mapped[str | None] = mapped_column(String(60))
    rules: Mapped[str | None] = mapped_column(Text)
    relay_timeout_s: Mapped[int] = mapped_column(Integer, default=20)
    working_hours: Mapped[dict | None] = mapped_column(JSON)  # "10:00-19:00"
    max_call_s: Mapped[int] = mapped_column(Integer, default=300)
    # everything the owner can change from the dashboard (empty = use .env defaults)
    mode: Mapped[str] = mapped_column(String(10), default="personal")  # personal | business
    default_language: Mapped[str | None] = mapped_column(String(5))
    relay_enabled: Mapped[bool | None] = mapped_column(Boolean)
    rephrase: Mapped[bool | None] = mapped_column(Boolean)
    spam_check: Mapped[bool | None] = mapped_column(Boolean)
    vip_auto_transfer: Mapped[bool | None] = mapped_column(Boolean)
    working_days: Mapped[str | None] = mapped_column(String(40))
    meeting_minutes: Mapped[int | None] = mapped_column(Integer)
    tools: Mapped[dict | None] = mapped_column(JSON)  # {"calendar": true, "gmail": true, ...}


class PhoneNumber(TimestampMixin, Base):
    __tablename__ = "phone_numbers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    number: Mapped[str] = mapped_column(String(20), unique=True)
    forwarding_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Contact(TimestampMixin, Base):
    __tablename__ = "contacts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20), index=True)
    email: Mapped[str | None] = mapped_column(String(255))
    is_vip: Mapped[bool] = mapped_column(Boolean, default=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)


class Integration(TimestampMixin, Base):
    __tablename__ = "integrations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(20))  # google | whatsapp | telegram
    encrypted_tokens: Mapped[str | None] = mapped_column(Text)  # Fernet, ENCRYPTION_KEY
    scopes: Mapped[str | None] = mapped_column(Text)
    config: Mapped[dict | None] = mapped_column(JSON)  # non-secret settings, e.g. calendar_id, address


class Call(TimestampMixin, Base):
    __tablename__ = "calls"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider_call_id: Mapped[str | None] = mapped_column(String(80), index=True)
    caller_number: Mapped[str | None] = mapped_column(String(20), index=True)
    caller_name: Mapped[str | None] = mapped_column(String(120))
    purpose: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(5))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # relayed | transferred | message | booked | spam | failed
    outcome: Mapped[str | None] = mapped_column(String(20))
    recording_url: Mapped[str | None] = mapped_column(Text)


class CallTurn(Base):
    __tablename__ = "call_turns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    speaker: Mapped[str] = mapped_column(String(10))  # caller | agent | owner
    text: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    interrupted: Mapped[bool] = mapped_column(Boolean, default=False)


class RelayMessage(Base):
    __tablename__ = "relay_messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    direction: Mapped[str] = mapped_column(String(3))  # out | in
    channel: Mapped[str] = mapped_column(String(40))  # twilio_whatsapp | sms | telegram (comma list)
    body: Mapped[str] = mapped_column(Text)
    provider_msg_id: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str | None] = mapped_column(String(20))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MessageTaken(TimestampMixin, Base):
    __tablename__ = "messages_taken"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    caller_name: Mapped[str | None] = mapped_column(String(120))
    callback_number: Mapped[str | None] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    urgency: Mapped[str | None] = mapped_column(String(10))
    handled: Mapped[bool] = mapped_column(Boolean, default=False)


class Booking(TimestampMixin, Base):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    calendar_event_id: Mapped[str | None] = mapped_column(String(255))
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attendee_name: Mapped[str | None] = mapped_column(String(120))
    attendee_email: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="confirmed")


class CallMetrics(Base):
    __tablename__ = "call_metrics"
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    stages: Mapped[dict] = mapped_column(JSON)  # {"stt": {"p50":..,"p95":..}, ...}
    barge_ins: Mapped[int] = mapped_column(Integer, default=0)


class CallCost(Base):
    __tablename__ = "call_costs"
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    asr_seconds: Mapped[float] = mapped_column(Float, default=0)
    llm_tokens: Mapped[int] = mapped_column(Integer, default=0)
    tts_chars: Mapped[int] = mapped_column(Integer, default=0)
    telephony_minutes: Mapped[float] = mapped_column(Float, default=0)
    messages: Mapped[int] = mapped_column(Integer, default=0)
    total_inr: Mapped[float] = mapped_column(Float, default=0)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    actor: Mapped[str] = mapped_column(String(255))  # email of the person, or owner | agent | system
    action: Mapped[str] = mapped_column(String(60))
    details: Mapped[dict | None] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------- Login ----------------
class LoginCode(Base):
    """One-time login codes (email OTP). Only a hash of the code is stored."""
    __tablename__ = "login_codes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)


class Membership(TimestampMixin, Base):
    """Staff who can log in to a business account. business_id = the owner's user id."""
    __tablename__ = "memberships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    business_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str | None] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10), default="staff")  # admin | staff


# ---------------- Business mode ----------------
class BusinessProfile(TimestampMixin, Base):
    __tablename__ = "business_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(40))  # clinic | salon | coaching | other
    address: Mapped[str | None] = mapped_column(Text)
    about: Mapped[str | None] = mapped_column(Text)
    hours: Mapped[dict | None] = mapped_column(JSON)  # {"mon": "10:00-19:00", ..., "sun": ""}
    services: Mapped[list | None] = mapped_column(JSON)  # [{"name", "minutes", "price"}]
    fees_note: Mapped[str | None] = mapped_column(Text)
    slot_capacity: Mapped[int] = mapped_column(Integer, default=1)  # parallel appointments
    booking_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    faq_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    staff_phone: Mapped[str | None] = mapped_column(String(20))  # transfer target
    staff_whatsapp: Mapped[str | None] = mapped_column(Text)  # comma list, handoff messages
    followup_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    followup_text: Mapped[str | None] = mapped_column(Text)


class Appointment(TimestampMixin, Base):
    __tablename__ = "appointments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    call_id: Mapped[str | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"), index=True)
    service: Mapped[str] = mapped_column(String(120))
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    customer_name: Mapped[str | None] = mapped_column(String(120))
    customer_phone: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="confirmed")  # confirmed | cancelled | done
    notes: Mapped[str | None] = mapped_column(Text)


class KBDocument(TimestampMixin, Base):
    __tablename__ = "kb_documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    chars: Mapped[int] = mapped_column(Integer, default=0)
    chunks: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="processing", nullable=False)


class KBChunk(Base):
    __tablename__ = "kb_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("kb_documents.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    idx: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[Optional[List[float]]] = mapped_column(EmbeddingVector, nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    page_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class ConversationEvent(TimestampMixin, Base):
    """Unified conversation event model for complete call history."""
    __tablename__ = "conversation_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    event_type: Mapped[str] = mapped_column(String(30))  # transcript, agent_response, owner_reply, system_event, rag_status, etc.
    speaker: Mapped[str] = mapped_column(String(20))  # caller, agent, owner, system
    message: Mapped[str] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    delivery_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, delivered, failed
    source: Mapped[Optional[str]] = mapped_column(String(30))  # rag, relay, llm, calendar, etc.
    event_metadata: Mapped[Optional[dict]] = mapped_column(JSON)
