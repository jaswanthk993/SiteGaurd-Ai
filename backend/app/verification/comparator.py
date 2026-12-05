from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import cv2
import numpy as np

from app.vision.pipeline import ImageQualityAnalyzer, ImageQualityReport


@dataclass
class VerificationComparisonResult:
    outcome: str  # VERIFIED | REJECTED | INCONCLUSIVE
    explanation: str
    metrics: Dict[str, Any]
    hazard_specific_requirements: List[Dict[str, Any]] = field(default_factory=list)
    uncertainty: List[str] = field(default_factory=list)
    additional_evidence_requests: List[str] = field(default_factory=list)


def _dhash(gray: np.ndarray, hash_size: int = 8) -> int:
    resized = cv2.resize(gray, (hash_size + 1, hash_size))
    diff = resized[:, 1:] > resized[:, :-1]
    val = 0
    for bit in diff.flatten():
        val = (val << 1) | int(bool(bit))
    return val


def _hamming_distance(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


def _structural_similarity(gray_a: np.ndarray, gray_b: np.ndarray) -> float:
    a = gray_a.astype(np.float64)
    b = gray_b.astype(np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    mu_a, mu_b = np.mean(a), np.mean(b)
    var_a, var_b = np.var(a), np.var(b)
    cov = np.mean((a - mu_a) * (b - mu_b))
    num = (2 * mu_a * mu_b + c1) * (2 * cov + c2)
    den = (mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2)
    if den == 0:
        return 0.0
    return round(float(num / den), 4)


class EvidenceQualityEvaluator:
    def evaluate(self, corrective_path: Path) -> ImageQualityReport:
        return ImageQualityAnalyzer().analyze(corrective_path)


class DuplicateEvidenceDetector:
    def check_exact_hash(self, original_sha256: Optional[str], corrective_sha256: str) -> bool:
        return bool(original_sha256 and corrective_sha256 == original_sha256)

    def check_visual_duplicate(self, ssim: float, phash_dist: int) -> bool:
        return phash_dist <= 2 and ssim >= 0.96


class SceneConsistencyEvaluator:
    def compute(self, original_path: Path, corrective_path: Path) -> Optional[Dict[str, Any]]:
        orig_img = cv2.imread(str(original_path))
        corr_img = cv2.imread(str(corrective_path))
        if orig_img is None or corr_img is None:
            return None

        target_size = (320, 240)
        orig_resized = cv2.resize(orig_img, target_size)
        corr_resized = cv2.resize(corr_img, target_size)

        orig_gray = cv2.cvtColor(orig_resized, cv2.COLOR_BGR2GRAY)
        corr_gray = cv2.cvtColor(corr_resized, cv2.COLOR_BGR2GRAY)

        ssim = _structural_similarity(orig_gray, corr_gray)
        phash_dist = _hamming_distance(_dhash(orig_gray), _dhash(corr_gray))

        orig_hsv = cv2.cvtColor(orig_resized, cv2.COLOR_BGR2HSV)
        corr_hsv = cv2.cvtColor(corr_resized, cv2.COLOR_BGR2HSV)
        hist_a = cv2.calcHist([orig_hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
        hist_b = cv2.calcHist([corr_hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
        cv2.normalize(hist_a, hist_a)
        cv2.normalize(hist_b, hist_b)
        hist_corr = round(float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL)), 4)

        edge_a = cv2.Canny(orig_gray, 80, 180)
        edge_b = cv2.Canny(corr_gray, 80, 180)
        edge_delta = round(float(np.mean(np.abs(edge_a.astype(np.float32) - edge_b.astype(np.float32))) / 255.0), 4)

        unrelated = (hist_corr < 0.05 and ssim < 0.35) or (ssim < 0.08 and phash_dist >= 26)
        return {
            "ssim_score": ssim,
            "histogram_correlation": hist_corr,
            "phash_hamming_distance": phash_dist,
            "edge_change_ratio": edge_delta,
            "appears_unrelated": unrelated,
        }


class HazardSpecificEvidenceValidator:
    """Validates hazard-category-specific evidence expectations rather than using one generic rule."""

    HAZARD_PROFILES: Dict[str, Dict[str, Any]] = {
        "missing_hard_hat": {
            "keywords": ("hard hat", "hardhat", "helmet", "ppe", "en397", "compliant", "wearing", "issued"),
            "requirements": [
                "Clear photograph showing affected worker/zone with compliant head protection.",
                "Adequate sharpness & lighting to inspect head PPE.",
                "Supervisor attestation of PPE issuance or briefing.",
            ],
            "missing_request": "Confirm worker PPE issuance and capture clear head-level visibility in the zone.",
        },
        "missing_safety_vest": {
            "keywords": ("vest", "hi-vis", "high-vis", "high visibility", "ppe", "wearing", "issued"),
            "requirements": [
                "Clear photograph showing high-visibility vest compliance in active zone.",
                "Adequate lighting to distinguish reflective vest.",
            ],
            "missing_request": "Confirm high-visibility vest compliance with clear torso visibility.",
        },
        "blocked_exit": {
            "keywords": ("cleared", "removed", "unobstructed", "exit", "egress", "open", "walkway", "pathway"),
            "requirements": [
                "Photograph showing emergency exit door and surrounding access path.",
                "Confirmation that all stored material/obstructions were removed.",
            ],
            "missing_request": "Provide wide-angle view of the cleared exit path and confirm obstruction removal.",
        },
        "housekeeping": {
            "keywords": ("cleared", "cleaned", "removed", "organized", "walkway", "debris", "tidy", "safe"),
            "requirements": [
                "Photograph showing cleared walkway/work zone.",
                "Supervisor confirmation of debris/trip-hazard removal.",
            ],
            "missing_request": "Document debris removal and unobstructed walkway access.",
        },
        "electrical_safety": {
            "keywords": ("repaired", "replaced", "isolated", "lockout", "tagout", "electrician", "qualified", "tested", "panel", "breaker", "insulated"),
            "requirements": [
                "Photographic evidence of cable/panel repair or replacement.",
                "Qualified electrician / maintenance isolation & test attestation.",
            ],
            "missing_request": "Electrical hazards cannot be verified by photo alone; attach qualified-person repair/isolation record in notes.",
        },
        "scaffolding": {
            "keywords": ("guardrail", "mid-rail", "toe", "scaffold", "tagged", "competent", "inspected", "secured", "bracing"),
            "requirements": [
                "Photograph showing installed guardrail/mid-rail/toe-board remediation.",
                "Competent-person inspection or updated green scaffold-tag confirmation.",
            ],
            "missing_request": "Scaffolding fixes require competent-person inspection / scaffold-tag confirmation in remediation notes.",
        },
        "working_at_height": {
            "keywords": ("harness", "lanyard", "anchor", "fall", "guardrail", "edge", "barrier", "certified"),
            "requirements": [
                "Photograph showing edge protection or compliant fall-arrest harness tie-off.",
                "Supervisor confirmation of anchor/harness inspection.",
            ],
            "missing_request": "Confirm fall-protection controls (guardrail/anchor/harness) in remediation notes.",
        },
    }

    def validate(self, *, hazard_category: str, supervisor_notes: str, quality: ImageQualityReport) -> tuple[bool, List[Dict[str, Any]], List[str]]:
        norm = hazard_category.strip().lower().replace(" ", "_")
        profile = self.HAZARD_PROFILES.get(norm)
        notes_lower = supervisor_notes.lower()

        if not profile:
            has_notes = len(supervisor_notes.strip()) >= 10
            reqs = [
                {"requirement": "Adequate image quality for human safety review", "satisfied": quality.quality_grade in ("good", "fair")},
                {"requirement": "Documented supervisor remediation description", "satisfied": has_notes},
            ]
            requests = [] if has_notes else ["Provide detailed supervisor remediation notes explaining the corrective action taken."]
            return has_notes, reqs, requests

        matched = any(k in notes_lower for k in profile["keywords"])
        reqs = [
            {"requirement": r, "satisfied": matched and quality.quality_grade in ("good", "fair")}
            for r in profile["requirements"]
        ]
        requests = [] if matched else [profile["missing_request"]]
        return matched, reqs, requests


class HumanApprovalGate:
    """Explicit safety invariant: VerificationAgent can never mark an action closed_verified."""

    ALLOWS_AUTONOMOUS_CLOSURE = False


class VerificationDecisionEngine:
    """Orchestrates EvidenceQuality, DuplicateDetector, SceneConsistency, and HazardSpecificValidator."""

    IRRELEVANT_NOTE_MARKERS = ("unrelated", "placeholder", "wrong photo", "test only")

    def __init__(self) -> None:
        self.quality_eval = EvidenceQualityEvaluator()
        self.dup_detector = DuplicateEvidenceDetector()
        self.scene_eval = SceneConsistencyEvaluator()
        self.hazard_validator = HazardSpecificEvidenceValidator()

    def evaluate(
        self,
        *,
        original_path: Optional[Path],
        original_sha256: Optional[str],
        corrective_path: Path,
        corrective_sha256: str,
        action_description: str,
        supervisor_notes: str = "",
        hazard_category: str = "general_hazard",
        required_evidence: str = "",
    ) -> VerificationComparisonResult:
        corr_quality = self.quality_eval.evaluate(corrective_path)
        evidence_refs = {
            "original_sha256": original_sha256,
            "corrective_sha256": corrective_sha256,
            "original_image_available": bool(original_path and original_path.exists()),
            "hazard_category": hazard_category,
            "required_evidence": required_evidence,
        }
        uncertainty = [
            "Visual similarity or visual difference alone cannot certify full workplace compliance.",
            "Human Safety Manager closure approval remains mandatory.",
        ]

        if corr_quality.is_blurry or corr_quality.is_low_resolution or corr_quality.quality_grade in ("unreadable", "poor"):
            return VerificationComparisonResult(
                outcome="INCONCLUSIVE",
                explanation=(
                    f"Corrective evidence image quality is '{corr_quality.quality_grade}' "
                    f"({'; '.join(corr_quality.notes)}). Cannot reliably verify remediation."
                ),
                metrics={
                    "corrective_quality": corr_quality.to_dict(),
                    "evidence_references": evidence_refs,
                    "duplicate_detected": False,
                    "reason_code": "insufficient_image_quality",
                },
                hazard_specific_requirements=[],
                uncertainty=uncertainty + corr_quality.notes,
                additional_evidence_requests=["Upload a sharper, adequately lit, higher-resolution corrective photograph."],
            )

        if self.dup_detector.check_exact_hash(original_sha256, corrective_sha256):
            return VerificationComparisonResult(
                outcome="REJECTED",
                explanation=(
                    "Submitted corrective evidence is byte-for-byte identical (matching SHA-256 hash) "
                    "to the original hazard photograph and does not demonstrate remediation."
                ),
                metrics={
                    "corrective_quality": corr_quality.to_dict(),
                    "evidence_references": evidence_refs,
                    "duplicate_detected": True,
                    "sha256_match": True,
                    "reason_code": "duplicate_original_evidence",
                },
                uncertainty=uncertainty,
                additional_evidence_requests=["Capture and upload a fresh photograph after remediation is performed."],
            )

        notes_lower = supervisor_notes.lower()
        if any(m in notes_lower for m in self.IRRELEVANT_NOTE_MARKERS):
            return VerificationComparisonResult(
                outcome="REJECTED",
                explanation="Corrective submission notes indicate an irrelevant or placeholder image.",
                metrics={
                    "corrective_quality": corr_quality.to_dict(),
                    "evidence_references": evidence_refs,
                    "duplicate_detected": False,
                    "reason_code": "flagged_irrelevant_notes",
                },
                uncertainty=uncertainty,
                additional_evidence_requests=["Submit genuine corrective evidence from the target work zone."],
            )

        scene_metrics: Optional[Dict[str, Any]] = None
        if original_path and original_path.exists():
            scene_metrics = self.scene_eval.compute(original_path, corrective_path)
            if scene_metrics is None:
                return VerificationComparisonResult(
                    outcome="INCONCLUSIVE",
                    explanation="One of the evidence files is not a raster image (e.g., PDF); manual verification review required.",
                    metrics={
                        "corrective_quality": corr_quality.to_dict(),
                        "evidence_references": evidence_refs,
                        "duplicate_detected": False,
                        "reason_code": "non_raster_evidence",
                    },
                    uncertainty=uncertainty,
                    additional_evidence_requests=["Provide a supporting photograph or complete manual safety officer review."],
                )

            if self.dup_detector.check_visual_duplicate(scene_metrics["ssim_score"], scene_metrics["phash_hamming_distance"]):
                return VerificationComparisonResult(
                    outcome="REJECTED",
                    explanation=(
                        f"Submitted corrective image is visually near-identical to the original hazard image "
                        f"(SSIM={scene_metrics['ssim_score']}, perceptual distance={scene_metrics['phash_hamming_distance']})."
                    ),
                    metrics={
                        "corrective_quality": corr_quality.to_dict(),
                        "evidence_references": evidence_refs,
                        **scene_metrics,
                        "duplicate_detected": True,
                        "reason_code": "near_identical_scene",
                    },
                    uncertainty=uncertainty,
                    additional_evidence_requests=["Upload a new photograph showing the completed corrective measure."],
                )

            if scene_metrics["appears_unrelated"]:
                return VerificationComparisonResult(
                    outcome="REJECTED",
                    explanation=(
                        f"Submitted corrective evidence shows minimal visual continuity with the original work area "
                        f"(histogram correlation={scene_metrics['histogram_correlation']}, SSIM={scene_metrics['ssim_score']}) "
                        "and appears unrelated to the hazard location."
                    ),
                    metrics={
                        "corrective_quality": corr_quality.to_dict(),
                        "evidence_references": evidence_refs,
                        **scene_metrics,
                        "duplicate_detected": False,
                        "reason_code": "potentially_unrelated_scene",
                    },
                    uncertainty=uncertainty,
                    additional_evidence_requests=["Upload a photograph clearly showing the original work zone after remediation."],
                )

        # Hazard-specific validation
        hz_ok, hz_reqs, hz_requests = self.hazard_validator.validate(
            hazard_category=hazard_category,
            supervisor_notes=supervisor_notes,
            quality=corr_quality,
        )

        combined_metrics: Dict[str, Any] = {
            "corrective_quality": corr_quality.to_dict(),
            "evidence_references": evidence_refs,
            "duplicate_detected": False,
            "hazard_specific_requirements": hz_reqs,
            "uncertainty": uncertainty,
            "additional_evidence_requests": hz_requests,
            "human_approval_required": not HumanApprovalGate.ALLOWS_AUTONOMOUS_CLOSURE,
        }
        if scene_metrics:
            combined_metrics.update(scene_metrics)

        if not hz_ok:
            combined_metrics["reason_code"] = "hazard_specific_evidence_incomplete"
            return VerificationComparisonResult(
                outcome="INCONCLUSIVE",
                explanation=(
                    f"Image quality is adequate, but hazard-specific requirements for '{hazard_category}' are incomplete: "
                    f"{' '.join(hz_requests)}"
                ),
                metrics=combined_metrics,
                hazard_specific_requirements=hz_reqs,
                uncertainty=uncertainty,
                additional_evidence_requests=hz_requests,
            )

        if scene_metrics and len(supervisor_notes.strip()) < 10 and (scene_metrics["edge_change_ratio"] < 0.03 and scene_metrics["ssim_score"] > 0.88):
            combined_metrics["reason_code"] = "ambiguous_change"
            return VerificationComparisonResult(
                outcome="INCONCLUSIVE",
                explanation=(
                    f"Visual change is subtle (SSIM={scene_metrics['ssim_score']}, edge delta={scene_metrics['edge_change_ratio']}) "
                    "and detailed supervisor remediation notes were not provided."
                ),
                metrics=combined_metrics,
                hazard_specific_requirements=hz_reqs,
                uncertainty=uncertainty,
                additional_evidence_requests=["Add clear remediation notes and a close-up photograph of the fix."],
            )

        combined_metrics["reason_code"] = "remediation_supported"
        scene_note = (
            f"Before/after comparison (SSIM={scene_metrics['ssim_score']}, hist={scene_metrics['histogram_correlation']}, pHash={scene_metrics['phash_hamming_distance']})"
            if scene_metrics
            else "Corrective photo quality adequate (no original raster baseline)"
        )
        return VerificationComparisonResult(
            outcome="VERIFIED",
            explanation=(
                f"{scene_note} and hazard-specific checks for '{hazard_category}' support remediation. "
                "Pending mandatory Safety Manager closure approval."
            ),
            metrics=combined_metrics,
            hazard_specific_requirements=hz_reqs,
            uncertainty=uncertainty,
            additional_evidence_requests=[],
        )


def compare_evidence(
    *,
    original_path: Optional[Path],
    original_sha256: Optional[str],
    corrective_path: Path,
    corrective_sha256: str,
    action_description: str,
    supervisor_notes: str = "",
    hazard_category: str = "general_hazard",
    required_evidence: str = "",
) -> VerificationComparisonResult:
    """Backward-compatible entry point delegating to VerificationDecisionEngine."""
    return VerificationDecisionEngine().evaluate(
        original_path=original_path,
        original_sha256=original_sha256,
        corrective_path=corrective_path,
        corrective_sha256=corrective_sha256,
        action_description=action_description,
        supervisor_notes=supervisor_notes,
        hazard_category=hazard_category,
        required_evidence=required_evidence,
    )
