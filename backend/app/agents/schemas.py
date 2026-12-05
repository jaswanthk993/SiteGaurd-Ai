from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---- Tool I/O Contracts ----

class AnalyzeEvidenceVisionInput(BaseModel):
    evidence_id: str
    observation_text: str = ""
    inspection_type: str = "PPE Compliance"


class AnalyzeEvidenceVisionOutput(BaseModel):
    hazard_category: str
    title: str
    observation_description: str
    finding_stage: str
    model_name: str
    model_version: str
    model_confidence: Optional[float] = None
    bounding_box: Optional[Dict[str, Any]] = None
    image_quality: Dict[str, Any]
    uncertainty_info: Dict[str, Any]


class CreateHazardRecordInput(BaseModel):
    inspection_id: str
    site_id: str
    zone_id: Optional[str] = None
    primary_evidence_id: Optional[str] = None
    category: str
    title: str
    observation_description: str
    finding_stage: str = "potential_concern"
    detection_model_name: str
    detection_model_version: str
    model_confidence: Optional[float] = None
    bounding_box: Optional[Dict[str, Any]] = None
    image_quality: Dict[str, Any] = Field(default_factory=dict)
    uncertainty_info: Dict[str, Any] = Field(default_factory=dict)
    is_synthetic_demo: bool = False


class CreateHazardRecordOutput(BaseModel):
    hazard_id: str
    hazard_code: str
    is_repeat_hazard: bool
    repeat_count: int


class ComputeDeterministicRiskInput(BaseModel):
    hazard_id: str
    likelihood: Optional[int] = Field(default=None, ge=1, le=5)
    consequence: Optional[int] = Field(default=None, ge=1, le=5)
    exposure: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    existing_controls_factor: Optional[float] = Field(default=None, ge=0.5, le=1.0)


class ComputeDeterministicRiskOutput(BaseModel):
    risk_assessment_id: str
    hazard_id: str
    likelihood: int
    consequence: int
    exposure: float
    existing_controls_factor: float
    raw_score: float
    final_score: float
    severity_level: str
    sla_hours: int
    explanation: str
    recommended_response: str


class ProposeCorrectiveActionInput(BaseModel):
    hazard_id: str
    custom_description: Optional[str] = None


class ProposeCorrectiveActionOutput(BaseModel):
    action_id: str
    action_code: str
    priority: str
    responsible_role: str
    due_date: datetime
    status: str


class CompareEvidenceInput(BaseModel):
    action_id: str
    corrective_evidence_id: str
    supervisor_notes: str = ""
    agent_execution_id: Optional[str] = None


class CompareEvidenceOutput(BaseModel):
    verification_record_id: str
    outcome: str
    explanation: str
    metrics: Dict[str, Any]
    new_action_status: str


class NotifyRolesInput(BaseModel):
    role_names: List[str]
    event_type: str
    title: str
    message: str
    entity_type: str = ""
    entity_id: str = ""


class NotifyRolesOutput(BaseModel):
    notifications_sent: int


class RecordFollowUpInput(BaseModel):
    action_id: str
    event_type: str
    message: str
    triggered_by: str = "agent"


class RecordFollowUpOutput(BaseModel):
    follow_up_id: str


class AnalyzeRepeatHazardInput(BaseModel):
    site_id: str
    zone_id: Optional[str] = None
    category: str
    exclude_hazard_id: Optional[str] = None


class AnalyzeRepeatHazardOutput(BaseModel):
    total_prior_occurrences: int
    zone_occurrences: int
    prior_confirmed_count: int
    unresolved_actions_count: int
    recurrence_pattern: str  # isolated | zone_recurring | site_wide_chronic
    historical_summary: str


# ---- Agent Structured Outputs ----

class InspectionAgentOutput(BaseModel):
    inspection_id: str
    reference_code: str
    evidence_count: int
    observation_count: int
    missing_information: List[str]
    ready_for_hazard_analysis: bool


class HazardIntelligenceOutput(BaseModel):
    inspection_id: str
    hazards_created: List[str]
    requires_human_review: bool
    summary: str


class RiskAssessmentAgentOutput(BaseModel):
    hazard_id: str
    risk_assessment_id: str
    final_score: float
    severity_level: str
    sla_hours: int


class CorrectiveActionAgentOutput(BaseModel):
    hazard_id: str
    action_id: str
    action_code: str
    status: str
    requires_human_assignment: bool


class VerificationAgentOutput(BaseModel):
    action_id: str
    verification_record_id: str
    outcome: str
    requires_human_closure_approval: bool
    explanation: str
