from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.auth import new_uuid, utcnow


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    reference_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    site_id: Mapped[str] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("construction_zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    inspector_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    inspection_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    summary_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    worker_friendly_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    observations: Mapped[List["InspectionObservation"]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )
    hazards: Mapped[List["Hazard"]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )


class InspectionObservation(Base):
    __tablename__ = "inspection_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    inspection_id: Mapped[str] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    observation_text: Mapped[str] = mapped_column(Text, nullable=False)
    location_detail: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    extracted_from_document: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    inspection: Mapped["Inspection"] = relationship(back_populates="observations")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    evidence_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    inspection_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("inspections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    hazard_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("hazards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    corrective_action_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("corrective_actions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(48), default="inspection_original", nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    width_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height_px: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quality_metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provenance_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Hazard(Base):
    __tablename__ = "hazards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    hazard_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    inspection_id: Mapped[str] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_id: Mapped[str] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("construction_zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    primary_evidence_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("evidence_files.id", ondelete="SET NULL", use_alter=True, name="fk_hazard_primary_evidence"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    observation_description: Mapped[str] = mapped_column(Text, nullable=False)
    finding_stage: Mapped[str] = mapped_column(String(40), default="potential_concern", nullable=False, index=True)
    review_status: Mapped[str] = mapped_column(String(40), default="pending_review", nullable=False, index=True)
    human_verification_status: Mapped[str] = mapped_column(String(40), default="unreviewed", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    detection_model_name: Mapped[str] = mapped_column(String(120), default="manual-observation", nullable=False)
    detection_model_version: Mapped[str] = mapped_column(String(48), default="1.0.0", nullable=False)
    model_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bounding_box_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    image_quality_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    uncertainty_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_repeat_hazard: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    repeat_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    inspection: Mapped["Inspection"] = relationship(back_populates="hazards")
    risk_assessment: Mapped[Optional["RiskAssessment"]] = relationship(
        back_populates="hazard", uselist=False, cascade="all, delete-orphan"
    )


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    hazard_id: Mapped[str] = mapped_column(
        ForeignKey("hazards.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    rule_config_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("safety_rule_configurations.id", ondelete="SET NULL"), nullable=True
    )
    assessed_by_agent: Mapped[str] = mapped_column(String(80), default="RiskAssessmentAgent", nullable=False)
    likelihood: Mapped[int] = mapped_column(Integer, nullable=False)
    consequence: Mapped[int] = mapped_column(Integer, nullable=False)
    exposure: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    existing_controls_factor: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    raw_score: Mapped[float] = mapped_column(Float, nullable=False)
    final_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    severity_level: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_response: Mapped[str] = mapped_column(Text, nullable=False)
    factors_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_demonstration_matrix: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    hazard: Mapped["Hazard"] = relationship(back_populates="risk_assessment")
