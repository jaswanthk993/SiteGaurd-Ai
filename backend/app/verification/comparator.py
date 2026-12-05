from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
import cv2
import numpy as np

from app.vision.pipeline import analyze_image_quality


@dataclass
class VerificationComparisonResult:
    outcome: str  # VERIFIED | REJECTED | INCONCLUSIVE
    explanation: str
    metrics: Dict[str, Any]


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


def compare_evidence(
    *,
    original_path: Optional[Path],
    original_sha256: Optional[str],
    corrective_path: Path,
    corrective_sha256: str,
    action_description: str,
    supervisor_notes: str = "",
) -> VerificationComparisonResult:
    """
    Deterministically compare original hazard evidence against corrective evidence.
    Never claims entire-site safety from an image comparison; human officer approval remains mandatory.
    """
    corr_quality = analyze_image_quality(corrective_path)
    if corr_quality.is_blurry or corr_quality.is_low_resolution or corr_quality.quality_grade in ("unreadable", "poor"):
        return VerificationComparisonResult(
            outcome="INCONCLUSIVE",
            explanation=(
                f"Corrective evidence image quality is '{corr_quality.quality_grade}' "
                f"({'; '.join(corr_quality.notes)}). Please upload a sharper, well-lit photograph."
            ),
            metrics={
                "corrective_quality": corr_quality.to_dict(),
                "duplicate_detected": False,
                "reason_code": "insufficient_image_quality",
            },
        )

    if original_sha256 and corrective_sha256 == original_sha256:
        return VerificationComparisonResult(
            outcome="REJECTED",
            explanation=(
                "Submitted corrective evidence is byte-for-byte identical (matching SHA-256 hash) "
                "to the original hazard photograph and does not demonstrate remediation."
            ),
            metrics={
                "corrective_quality": corr_quality.to_dict(),
                "duplicate_detected": True,
                "sha256_match": True,
                "reason_code": "duplicate_original_evidence",
            },
        )

    if not original_path or not original_path.exists():
        has_notes = len(supervisor_notes.strip()) >= 12
        outcome = "VERIFIED" if has_notes else "INCONCLUSIVE"
        explanation = (
            "No original raster image was attached to compare pixels against; corrective photo quality is adequate "
            "and supervisor remediation notes document the fix. Pending final safety officer approval."
            if has_notes
            else "No original raster image available and remediation notes are brief; human reviewer confirmation required."
        )
        return VerificationComparisonResult(
            outcome=outcome,
            explanation=explanation,
            metrics={
                "corrective_quality": corr_quality.to_dict(),
                "duplicate_detected": False,
                "original_image_available": False,
            },
        )

    orig_img = cv2.imread(str(original_path))
    corr_img = cv2.imread(str(corrective_path))
    if orig_img is None or corr_img is None:
        return VerificationComparisonResult(
            outcome="INCONCLUSIVE",
            explanation="One of the evidence files is not a raster image (e.g. PDF); manual verification review required.",
            metrics={"corrective_quality": corr_quality.to_dict(), "duplicate_detected": False},
        )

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

    metrics = {
        "corrective_quality": corr_quality.to_dict(),
        "ssim_score": ssim,
        "histogram_correlation": hist_corr,
        "phash_hamming_distance": phash_dist,
        "edge_change_ratio": edge_delta,
        "duplicate_detected": False,
        "original_image_available": True,
    }

    # Check if essentially the exact same photo re-encoded
    if phash_dist <= 2 and ssim >= 0.96:
        metrics["duplicate_detected"] = True
        metrics["reason_code"] = "near_identical_scene"
        return VerificationComparisonResult(
            outcome="REJECTED",
            explanation=(
                f"Submitted corrective image is visually near-identical to the original hazard image "
                f"(SSIM={ssim}, perceptual hash distance={phash_dist}). No remediation change is visible."
            ),
            metrics=metrics,
        )

    # Check if image appears completely unrelated (near-zero structural similarity + high perceptual hash divergence)
    if (hist_corr < 0.05 and ssim < 0.35) or (ssim < 0.08 and phash_dist >= 26):
        metrics["reason_code"] = "potentially_unrelated_scene"
        return VerificationComparisonResult(
            outcome="REJECTED",
            explanation=(
                f"Submitted corrective evidence shows almost no visual continuity with the original work area "
                f"(histogram correlation={hist_corr}, SSIM={ssim}) and appears unrelated to the hazard location."
            ),
            metrics=metrics,
        )

    # Otherwise check remediation notes + measurable change
    notes_lower = supervisor_notes.lower()
    irrelevant_markers = ("unrelated", "placeholder", "wrong photo", "test only")
    if any(m in notes_lower for m in irrelevant_markers):
        metrics["reason_code"] = "flagged_irrelevant_notes"
        return VerificationComparisonResult(
            outcome="REJECTED",
            explanation="Corrective submission notes indicate an irrelevant or placeholder image.",
            metrics=metrics,
        )

    if len(supervisor_notes.strip()) < 10 and (edge_delta < 0.03 and ssim > 0.88):
        metrics["reason_code"] = "ambiguous_change"
        return VerificationComparisonResult(
            outcome="INCONCLUSIVE",
            explanation=(
                f"Visual change is subtle (SSIM={ssim}, edge delta={edge_delta}) and detailed supervisor "
                "remediation notes were not provided. Additional evidence or clarification is requested."
            ),
            metrics=metrics,
        )

    metrics["reason_code"] = "remediation_supported"
    return VerificationComparisonResult(
        outcome="VERIFIED",
        explanation=(
            f"Before/after visual comparison confirms measurable remediation change in the target area "
            f"(SSIM={ssim}, histogram correlation={hist_corr}, perceptual distance={phash_dist}) with "
            f"{corr_quality.quality_grade} image quality. Ready for authorized Safety Manager closure decision."
        ),
        metrics=metrics,
    )
