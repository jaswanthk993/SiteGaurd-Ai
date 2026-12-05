from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.auth import new_uuid, utcnow


class CorrectiveAction(Base):
    __tablename__ = "corrective_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    action_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    hazard_id: Mapped[str] = mapped_column(
        ForeignKey("hazards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_id: Mapped[str] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("construction_zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    responsible_role: Mapped[str] = mapped_column(String(64), default="Supervisor", nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="high", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), default="proposed", nullable=False, index=True)
    proposed_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    required_evidence_description: Mapped[str] = mapped_column(Text, nullable=False)
    escalation_conditions: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    assignments: Mapped[List["ActionAssignment"]] = relationship(
        back_populates="action", cascade="all, delete-orphan"
    )
    follow_ups: Mapped[List["FollowUpEvent"]] = relationship(
        back_populates="action", cascade="all, delete-orphan"
    )
    verifications: Mapped[List["VerificationRecord"]] = relationship(
        back_populates="action", cascade="all, delete-orphan"
    )


class ActionAssignment(Base):
    __tablename__ = "action_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    action_id: Mapped[str] = mapped_column(
        ForeignKey("corrective_actions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_to_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_by_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    action: Mapped["CorrectiveAction"] = relationship(back_populates="assignments")


class FollowUpEvent(Base):
    __tablename__ = "follow_up_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    action_id: Mapped[str] = mapped_column(
        ForeignKey("corrective_actions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(40), default="agent", nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    action: Mapped["CorrectiveAction"] = relationship(back_populates="follow_ups")


class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    action_id: Mapped[str] = mapped_column(
        ForeignKey("corrective_actions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_evidence_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True
    )
    corrective_evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_files.id", ondelete="RESTRICT"), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    comparison_metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    agent_execution_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_decision: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    reviewer_comments: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    action: Mapped["CorrectiveAction"] = relationship(back_populates="verifications")
