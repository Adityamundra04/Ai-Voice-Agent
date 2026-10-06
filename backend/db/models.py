"""
Database tables (SRS section 8). Multi-tenant: every row has user_id and every
query must filter by it (SRS SEC-10). Migrations: Alembic (Week 3).
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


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
    working_hours: Mapped[dict | None] = mapped_column(JSON)
    max_call_s: Mapped[int] = mapped_column(Integer, default=300)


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
    channel: Mapped[str] = mapped_column(String(10))  # whatsapp | sms | telegram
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
    actor: Mapped[str] = mapped_column(String(40))  # owner | agent | system
    action: Mapped[str] = mapped_column(String(60))
    details: Mapped[dict | None] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
