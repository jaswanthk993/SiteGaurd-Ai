from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ---- Auth & Users ----

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


class UserSummary(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    job_title: str
    preferred_language: str
    is_active: bool
    permissions: List[str] = Field(default_factory=list)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class CreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8)
    role_name: str
    job_title: str = ""
    preferred_language: str = "en"


class UpdateUserRequest(BaseModel):
    role_name: Optional[str] = None
    is_active: Optional[bool] = None
    job_title: Optional[str] = None
    preferred_language: Optional[str] = None


class PreferencesUpdateRequest(BaseModel):
    preferred_language: str = Field(pattern="^(en|ar)$")


# ---- Sites, Zones, Contractors, Rules ----

class SiteCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=50)
    location: str = Field(min_length=2, max_length=255)
    country: str = "United Arab Emirates"
    description: str = ""
    status: str = "active"
    is_synthetic_demo: bool = False


class SiteUpdateRequest(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class ZoneCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    level_or_area: str = ""
    ppe_required: str = "Hard hat, Safety vest, Safety footwear"
    risk_profile: str = Field(default="moderate", pattern="^(low|moderate|high)$")
    supervisor_id: Optional[str] = None


class ContractorCreateRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    trade_specialty: str = "General Civil"
    contact_name: str = ""
    contact_phone: str = ""
    contact_email: str = ""


class SafetyRuleCreateRequest(BaseModel):
    site_id: Optional[str] = None
    name: str = Field(min_length=2, max_length=160)
    version: str = "1.0.0"
    risk_matrix_json: Dict[str, Any]
    inspection_categories_json: List[str]
    disclaimer_text: Optional[str] = None


# ---- Inspections ----

class InspectionCreateRequest(BaseModel):
    site_id: str
    zone_id: Optional[str] = None
    inspection_type: str = Field(min_length=2, max_length=80)
    inspected_at: Optional[datetime] = None
    summary_notes: str = ""
    worker_friendly_mode: bool = False
    status: str = Field(default="draft", pattern="^(draft|submitted)$")
    initial_observation: Optional[str] = None
    is_synthetic_demo: bool = False


class InspectionUpdateRequest(BaseModel):
    zone_id: Optional[str] = None
    inspection_type: Optional[str] = None
    summary_notes: Optional[str] = None
    worker_friendly_mode: Optional[bool] = None


class ObservationCreateRequest(BaseModel):
    category: str = "general"
    observation_text: str = Field(min_length=3)
    location_detail: str = ""


# ---- Hazards & Risk ----

class ManualHazardCreateRequest(BaseModel):
    inspection_id: str
    primary_evidence_id: Optional[str] = None
    category: str
    title: str = Field(min_length=3, max_length=220)
    observation_description: str = Field(min_length=5)


class AnalyzeEvidenceRequest(BaseModel):
    inspection_id: str
    evidence_id: str
    observation_text: str = ""


class HazardReviewRequest(BaseModel):
    decision: str = Field(pattern="^(confirmed|rejected|needs_clarification)$")
    review_notes: str = ""


class RiskReassessRequest(BaseModel):
    likelihood: int = Field(ge=1, le=5)
    consequence: int = Field(ge=1, le=5)
    exposure: float = Field(ge=0.5, le=2.0)
    existing_controls_factor: float = Field(ge=0.5, le=1.0)


# ---- Corrective Actions & Verification ----

class ProposeActionRequest(BaseModel):
    custom_description: Optional[str] = None


class AssignActionRequest(BaseModel):
    assigned_to_user_id: str
    due_date: Optional[datetime] = None
    notes: str = ""


class UpdateActionStatusRequest(BaseModel):
    status: str = Field(pattern="^(in_progress)$")
    progress_note: str = Field(min_length=3)


class CloseActionRequest(BaseModel):
    decision: str = Field(pattern="^(closure_approved|closure_rejected)$")
    closure_notes: str = Field(min_length=3)
    override_inconclusive: bool = False


class GenerateReportRequest(BaseModel):
    report_type: str = Field(pattern="^(inspection|corrective_action|verification|site_summary|audit)$")
    target_id: Optional[str] = None
