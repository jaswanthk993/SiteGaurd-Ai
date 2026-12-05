export type Language = 'en' | 'ar';

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  role: string;
  job_title: string;
  preferred_language: Language;
  is_active: boolean;
  permissions: string[];
}

export interface SiteSummary {
  id: string;
  name: string;
  code: string;
  location: string;
  country: string;
  description: string;
  status: string;
  is_synthetic_demo: boolean;
  created_at: string;
  zones_count: number;
  inspections_count: number;
  unresolved_hazards_count: number;
  open_actions_count: number;
}

export interface ZoneItem {
  id: string;
  site_id: string;
  name: string;
  level_or_area: string;
  ppe_required: string;
  risk_profile: 'low' | 'moderate' | 'high';
  supervisor_id: string | null;
}

export interface InspectionItem {
  id: string;
  reference_code: string;
  site_id: string;
  site_name: string;
  zone_id: string | null;
  zone_name: string;
  inspector_id: string;
  inspector_name: string;
  inspection_type: string;
  status: string;
  inspected_at: string;
  summary_notes: string;
  worker_friendly_mode: boolean;
  is_synthetic_demo: boolean;
  evidence_count: number;
  hazard_count: number;
  created_at: string;
}

export interface EvidenceItem {
  id: string;
  evidence_code: string;
  inspection_id: string | null;
  hazard_id: string | null;
  corrective_action_id: string | null;
  uploaded_by: string;
  purpose: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width_px: number | null;
  height_px: number | null;
  quality_metrics: Record<string, unknown>;
  provenance_notes: string;
  is_immutable: boolean;
  created_at: string;
  file_url: string;
  annotated_preview_url?: string | null;
}

export interface RiskAssessmentItem {
  id: string;
  likelihood: number;
  consequence: number;
  exposure: number;
  existing_controls_factor: number;
  raw_score: number;
  final_score: number;
  severity_level: 'low' | 'moderate' | 'high' | 'critical';
  explanation: string;
  recommended_response: string;
  factors: Record<string, unknown>;
  is_demonstration_matrix: boolean;
}

export interface HazardItem {
  id: string;
  hazard_code: string;
  inspection_id: string;
  site_id: string;
  site_name: string;
  zone_id: string | null;
  zone_name: string;
  primary_evidence_id: string | null;
  category: string;
  title: string;
  observation_description: string;
  finding_stage: string;
  review_status: string;
  human_verification_status: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
  review_notes: string;
  detection_model_name: string;
  detection_model_version: string;
  model_confidence: number | null;
  bounding_box: Record<string, unknown> | null;
  image_quality: Record<string, unknown>;
  uncertainty: Record<string, unknown>;
  is_repeat_hazard: boolean;
  repeat_count: number;
  is_synthetic_demo: boolean;
  created_at: string;
  risk_assessment: RiskAssessmentItem | null;
}

export interface CorrectiveActionItem {
  id: string;
  action_code: string;
  hazard_id: string;
  site_id: string;
  site_name: string;
  zone_id: string | null;
  zone_name: string;
  title: string;
  description: string;
  responsible_role: string;
  priority: string;
  status: string;
  is_overdue: boolean;
  due_date: string;
  assigned_to_user_id: string | null;
  assigned_to_name: string | null;
  latest_verification_outcome: string | null;
  latest_reviewer_decision: string | null;
  is_synthetic_demo: boolean;
  created_at: string;
  closed_at: string | null;
}

export interface AgentExecutionItem {
  id: string;
  workflow_id: string;
  parent_execution_id: string | null;
  agent_name: string;
  trigger_type: string;
  target_entity_type: string;
  target_entity_id: string;
  status: string;
  retry_count: number;
  error_message: string | null;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  duration_ms?: number | null;
  created_at: string;
  tool_invocations: Array<{
    id: string;
    tool_name: string;
    status: string;
    duration_ms: number;
    error_message: string | null;
    created_at: string;
  }>;
}

export interface NotificationItem {
  id: string;
  event_type: string;
  title: string;
  message: string;
  entity_type: string;
  entity_id: string;
  is_read: boolean;
  created_at: string;
}
