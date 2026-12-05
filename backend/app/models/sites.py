from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.auth import new_uuid, utcnow


class ConstructionSite(Base):
    __tablename__ = "construction_sites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str] = mapped_column(String(120), default="United Arab Emirates", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    zones: Mapped[List["ConstructionZone"]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )
    contractors: Mapped[List["Contractor"]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )
    safety_rules: Mapped[List["SafetyRuleConfiguration"]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )


class ConstructionZone(Base):
    __tablename__ = "construction_zones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    site_id: Mapped[str] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    level_or_area: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    ppe_required: Mapped[str] = mapped_column(String(255), default="Hard hat, Safety vest, Safety footwear", nullable=False)
    risk_profile: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)
    supervisor_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    site: Mapped["ConstructionSite"] = relationship(back_populates="zones")


class Contractor(Base):
    __tablename__ = "contractors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    site_id: Mapped[str] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    trade_specialty: Mapped[str] = mapped_column(String(120), default="General Civil", nullable=False)
    contact_name: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    site: Mapped["ConstructionSite"] = relationship(back_populates="contractors")


class SafetyRuleConfiguration(Base):
    __tablename__ = "safety_rule_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    site_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("construction_sites.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    risk_matrix_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    inspection_categories_json: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    disclaimer_text: Mapped[str] = mapped_column(
        Text,
        default=(
            "Configurable demonstration risk matrix for decision support only. "
            "Not an officially certified municipal or statutory safety standard."
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    site: Mapped[Optional["ConstructionSite"]] = relationship(back_populates="safety_rules")
