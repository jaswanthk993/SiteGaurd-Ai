from dataclasses import dataclass
from typing import Any, Dict, Tuple

from app.services.bootstrap_service import DEFAULT_RISK_MATRIX


@dataclass
class RiskResult:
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
    factors: Dict[str, Any]
    is_demonstration_matrix: bool = True


CATEGORY_BASELINE_FACTORS: Dict[str, Tuple[int, int, float, float]] = {
    # category_key: (likelihood, consequence, exposure, existing_controls_factor)
    "missing_hard_hat": (4, 4, 1.5, 1.0),
    "missing_safety_vest": (4, 3, 1.5, 1.0),
    "missing_safety_footwear": (3, 3, 1.5, 1.0),
    "working_at_height": (4, 5, 1.5, 1.0),
    "fall_protection": (4, 5, 1.5, 1.0),
    "scaffolding": (4, 5, 1.5, 1.0),
    "electrical_safety": (3, 5, 1.0, 1.0),
    "fire_safety": (3, 5, 1.0, 0.75),
    "equipment_safety": (3, 4, 1.5, 1.0),
    "restricted_area": (4, 4, 1.0, 1.0),
    "housekeeping": (3, 3, 1.5, 0.75),
    "manual_handling": (3, 3, 1.5, 0.75),
    "ppe_compliance": (4, 4, 1.5, 1.0),
    "general_hazard": (3, 3, 1.0, 1.0),
}


def normalize_category_key(category: str) -> str:
    return category.strip().lower().replace(" ", "_").replace("-", "_")


def suggest_baseline_factors(category: str, zone_risk_profile: str = "moderate", is_repeat: bool = False) -> Tuple[int, int, float, float]:
    key = normalize_category_key(category)
    likelihood, consequence, exposure, controls = CATEGORY_BASELINE_FACTORS.get(
        key, CATEGORY_BASELINE_FACTORS["general_hazard"]
    )
    if zone_risk_profile.lower() == "high":
        exposure = min(2.0, exposure + 0.5) if exposure < 2.0 else 2.0
    elif zone_risk_profile.lower() == "low":
        exposure = max(0.5, exposure - 0.5)
    if is_repeat:
        likelihood = min(5, likelihood + 1)
    return likelihood, consequence, exposure, controls


def calculate_risk(
    *,
    likelihood: int,
    consequence: int,
    exposure: float = 1.0,
    existing_controls_factor: float = 1.0,
    matrix_config: Dict[str, Any] | None = None,
    category: str = "general_hazard",
) -> RiskResult:
    if not (1 <= likelihood <= 5):
        raise ValueError("Likelihood must be between 1 and 5")
    if not (1 <= consequence <= 5):
        raise ValueError("Consequence must be between 1 and 5")
    if not (0.5 <= exposure <= 2.0):
        raise ValueError("Exposure modifier must be between 0.5 and 2.0")
    if not (0.5 <= existing_controls_factor <= 1.0):
        raise ValueError("Existing controls factor must be between 0.5 and 1.0")

    cfg = matrix_config or DEFAULT_RISK_MATRIX
    thresholds = cfg.get("severity_thresholds", DEFAULT_RISK_MATRIX["severity_thresholds"])

    raw_score = float(likelihood * consequence)
    final_score = round(raw_score * exposure * existing_controls_factor, 2)

    low_max = float(thresholds.get("low", {}).get("max", 5.0))
    mod_max = float(thresholds.get("moderate", {}).get("max", 11.99))
    high_max = float(thresholds.get("high", {}).get("max", 19.99))

    if final_score <= low_max:
        severity = "low"
        sla_hours = int(thresholds.get("low", {}).get("sla_hours", 168))
        response = "Schedule routine corrective action within 7 days and verify during next site walkthrough."
    elif final_score <= mod_max:
        severity = "moderate"
        sla_hours = int(thresholds.get("moderate", {}).get("sla_hours", 72))
        response = "Assign responsible supervisor for remediation within 72 hours with photographic proof."
    elif final_score <= high_max:
        severity = "high"
        sla_hours = int(thresholds.get("high", {}).get("sla_hours", 24))
        response = "Prioritize corrective intervention within 24 hours; notify Safety Manager and restrict exposure if needed."
    else:
        severity = "critical"
        sla_hours = int(thresholds.get("critical", {}).get("sla_hours", 4))
        response = "Immediate stop-work / immediate containment review required within 4 hours with mandatory human safety officer verification."

    explanation = (
        f"Deterministic calculation for '{category}': Likelihood ({likelihood}/5) × Consequence ({consequence}/5) "
        f"= Raw Score {raw_score:.1f}; adjusted by Exposure ({exposure}x) and Controls ({existing_controls_factor}x) "
        f"= Final Score {final_score:.2f} → Severity '{severity.upper()}' (SLA: {sla_hours}h). "
        "Note: Computed using configurable demonstration matrix, not an officially certified statutory standard."
    )

    return RiskResult(
        likelihood=likelihood,
        consequence=consequence,
        exposure=exposure,
        existing_controls_factor=existing_controls_factor,
        raw_score=raw_score,
        final_score=final_score,
        severity_level=severity,
        sla_hours=sla_hours,
        explanation=explanation,
        recommended_response=response,
        factors={
            "likelihood": likelihood,
            "consequence": consequence,
            "exposure": exposure,
            "existing_controls_factor": existing_controls_factor,
            "formula": cfg.get("formula", DEFAULT_RISK_MATRIX["formula"]),
            "sla_hours": sla_hours,
        },
        is_demonstration_matrix=True,
    )
