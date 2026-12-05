from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import cv2
import numpy as np
from PIL import Image

from app.core.config import get_settings


@dataclass
class ImageQualityReport:
    width_px: Optional[int]
    height_px: Optional[int]
    laplacian_variance: Optional[float]
    mean_brightness: Optional[float]
    contrast_stddev: Optional[float]
    is_blurry: bool
    is_low_light: bool
    is_overexposed: bool
    is_low_resolution: bool
    quality_grade: str
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "width_px": self.width_px,
            "height_px": self.height_px,
            "laplacian_variance": self.laplacian_variance,
            "mean_brightness": self.mean_brightness,
            "contrast_stddev": self.contrast_stddev,
            "is_blurry": self.is_blurry,
            "is_low_light": self.is_low_light,
            "is_overexposed": self.is_overexposed,
            "is_low_resolution": self.is_low_resolution,
            "quality_grade": self.quality_grade,
            "notes": self.notes,
        }


@dataclass
class VisionFindingCandidate:
    hazard_category: str
    title: str
    observation_description: str
    finding_stage: str  # detected_object | potential_concern | confirmed_finding
    model_name: str
    model_version: str
    model_confidence: Optional[float]
    bounding_box: Optional[Dict[str, Any]]
    image_quality: Dict[str, Any]
    uncertainty_info: Dict[str, Any]


def analyze_image_quality(image_path: Path) -> ImageQualityReport:
    """Compute real deterministic image quality metrics without modifying the original file."""
    notes: List[str] = []
    try:
        with Image.open(image_path) as pil_img:
            width, height = pil_img.size
    except Exception:
        return ImageQualityReport(
            width_px=None,
            height_px=None,
            laplacian_variance=None,
            mean_brightness=None,
            contrast_stddev=None,
            is_blurry=True,
            is_low_light=False,
            is_overexposed=False,
            is_low_resolution=True,
            quality_grade="unreadable",
            notes=["File could not be decoded as a supported raster image."],
        )

    img = cv2.imread(str(image_path))
    if img is None:
        return ImageQualityReport(
            width_px=width,
            height_px=height,
            laplacian_variance=None,
            mean_brightness=None,
            contrast_stddev=None,
            is_blurry=True,
            is_low_light=False,
            is_overexposed=False,
            is_low_resolution=width < 400 or height < 300,
            quality_grade="poor",
            notes=["OpenCV could not decode image pixel matrix."],
        )

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap_var = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 2)
    brightness = round(float(np.mean(gray)), 2)
    contrast = round(float(np.std(gray)), 2)

    is_blurry = lap_var < 60.0
    is_low_light = brightness < 55.0
    is_overexposed = brightness > 215.0
    is_low_res = width < 400 or height < 300

    if is_blurry:
        notes.append(f"Motion/focus blur detected (Laplacian variance={lap_var} < 60).")
    if is_low_light:
        notes.append(f"Low illumination detected (mean luminance={brightness} < 55).")
    if is_overexposed:
        notes.append(f"Overexposure detected (mean luminance={brightness} > 215).")
    if is_low_res:
        notes.append(f"Low image resolution ({width}x{height}px); small PPE items may not be discernible.")

    issues = sum([is_blurry, is_low_light, is_overexposed, is_low_res])
    grade = "good" if issues == 0 else ("fair" if issues == 1 else "poor")
    if not notes:
        notes.append("Image resolution, sharpness, and lighting are adequate for visual inspection.")

    return ImageQualityReport(
        width_px=width,
        height_px=height,
        laplacian_variance=lap_var,
        mean_brightness=brightness,
        contrast_stddev=contrast,
        is_blurry=is_blurry,
        is_low_light=is_low_light,
        is_overexposed=is_overexposed,
        is_low_resolution=is_low_res,
        quality_grade=grade,
        notes=notes,
    )


def extract_document_text(file_path: Path, mime_type: str) -> str:
    """Extract text from PDF (PyMuPDF) or DOCX (python-docx) inspection attachments."""
    if mime_type == "application/pdf" or file_path.suffix.lower() == ".pdf":
        import pymupdf

        texts: List[str] = []
        with pymupdf.open(str(file_path)) as doc:
            for page in doc:
                texts.append(page.get_text("text"))
        return "\n".join(texts).strip()
    if file_path.suffix.lower() == ".docx":
        from docx import Document

        doc = Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
    return ""


class VisionPipeline:
    """Modular CV inference pipeline with strict anti-fabrication guarantees."""

    PPE_CLASS_TOKENS = {"helmet", "hard_hat", "hardhat", "no-helmet", "no_helmet", "vest", "safety_vest", "no-vest", "no_vest"}

    def __init__(self, models_dir: Optional[Path] = None) -> None:
        self.models_dir = models_dir or get_settings().models_path
        self.onnx_path = self.models_dir / "ppe_detector.onnx"
        self.manifest_path = self.models_dir / "ppe_manifest.json"
        self._manifest: Optional[Dict[str, Any]] = None
        self._net = None
        self._load_optional_onnx()

    def _load_optional_onnx(self) -> None:
        if not (self.onnx_path.exists() and self.manifest_path.exists()):
            return
        try:
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            classes = {str(c).lower() for c in manifest.get("classes", [])}
            if not classes.intersection(self.PPE_CLASS_TOKENS):
                # Refuse to pretend a generic COCO model is a PPE detector
                return
            self._net = cv2.dnn.readNetFromONNX(str(self.onnx_path))
            self._manifest = manifest
        except Exception:
            self._net = None
            self._manifest = None

    def get_status(self) -> Dict[str, Any]:
        if self._net is not None and self._manifest is not None:
            return {
                "mode": "local_onnx_ppe",
                "model_name": self._manifest.get("model_name", "custom-ppe-onnx"),
                "model_version": self._manifest.get("model_version", "1.0.0"),
                "license": self._manifest.get("license", "unspecified"),
                "supported_classes": self._manifest.get("classes", []),
                "weights_installed": True,
            }
        return {
            "mode": "honest_observation_fallback",
            "model_name": "quality-and-human-observation-fallback",
            "model_version": "1.0.0",
            "license": "Apache-2.0 / Built-in OpenCV Quality Analyzer",
            "supported_classes": [],
            "weights_installed": False,
            "note": (
                "No PPE object-detection ONNX weights found in models/. "
                "Image quality telemetry runs locally via OpenCV; PPE classification requires human review or optional ONNX PPE weights."
            ),
        }

    def analyze_evidence(
        self,
        *,
        image_path: Optional[Path],
        observation_text: str = "",
        inspection_type: str = "PPE Compliance",
    ) -> VisionFindingCandidate:
        quality = (
            analyze_image_quality(image_path)
            if image_path and image_path.exists()
            else ImageQualityReport(
                width_px=None,
                height_px=None,
                laplacian_variance=None,
                mean_brightness=None,
                contrast_stddev=None,
                is_blurry=False,
                is_low_light=False,
                is_overexposed=False,
                is_low_resolution=False,
                quality_grade="no_image",
                notes=["No raster image provided; analysis grounded on structured inspector observation."],
            )
        )

        # If a valid PPE ONNX model is installed, execute genuine OpenCV DNN inference
        if self._net is not None and self._manifest is not None and image_path and image_path.exists():
            onnx_candidate = self._run_onnx_inference(image_path, quality, observation_text)
            if onnx_candidate is not None:
                return onnx_candidate

        # Honest fallback: derive structured concern from inspector observation + image quality,
        # NEVER fabricating a bounding box or model confidence score.
        category, title = self._infer_category_from_observation(observation_text, inspection_type)
        uncertainty_reasons = [
            "No local PPE detection weights (models/ppe_detector.onnx) are installed; automated pixel-level PPE bounding-box detection was not performed.",
            "A single photograph cannot establish full site context or continuous compliance.",
        ]
        if quality.quality_grade in ("poor", "fair", "unreadable"):
            uncertainty_reasons.extend(quality.notes)
        if not observation_text.strip():
            uncertainty_reasons.append(
                "No written inspector observation was supplied; additional human description or clearer photo is recommended."
            )

        desc_parts = []
        if observation_text.strip():
            desc_parts.append(f"Inspector observation: {observation_text.strip()}")
        else:
            desc_parts.append(
                f"Submitted visual evidence under '{inspection_type}' queued for human safety review."
            )
        desc_parts.append(
            f"Image quality assessment: {quality.quality_grade.upper()} ({quality.width_px or '?'}x{quality.height_px or '?'}px)."
        )

        return VisionFindingCandidate(
            hazard_category=category,
            title=title,
            observation_description=" ".join(desc_parts),
            finding_stage="potential_concern",
            model_name="quality-and-human-observation-fallback",
            model_version="1.0.0",
            model_confidence=None,
            bounding_box=None,
            image_quality=quality.to_dict(),
            uncertainty_info={
                "confidence_available": False,
                "requires_human_review": True,
                "recommend_additional_evidence": quality.quality_grade in ("poor", "unreadable") or not observation_text.strip(),
                "limitations": uncertainty_reasons,
                "safety_disclaimer": (
                    "Missed detection does not prove PPE compliance, and a visible helmet alone does not confirm full compliance."
                ),
            },
        )

    def _run_onnx_inference(
        self, image_path: Path, quality: ImageQualityReport, observation_text: str
    ) -> Optional[VisionFindingCandidate]:
        img = cv2.imread(str(image_path))
        if img is None or self._net is None or self._manifest is None:
            return None
        input_size = int(self._manifest.get("input_size", 640))
        conf_thresh = float(self._manifest.get("confidence_threshold", 0.35))
        nms_thresh = float(self._manifest.get("nms_threshold", 0.45))
        classes: List[str] = list(self._manifest.get("classes", []))
        mappings: Dict[str, str] = dict(self._manifest.get("hazard_mappings", {}))

        h, w = img.shape[:2]
        blob = cv2.dnn.blobFromImage(img, 1 / 255.0, (input_size, input_size), swapRB=True, crop=False)
        self._net.setInput(blob)
        outputs = self._net.forward()
        preds = np.squeeze(outputs)
        if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
            preds = preds.T

        boxes, scores, class_ids = [], [], []
        x_scale, y_scale = w / input_size, h / input_size
        for row in preds:
            if len(row) < 4 + len(classes):
                continue
            cls_scores = row[4 : 4 + len(classes)]
            cid = int(np.argmax(cls_scores))
            score = float(cls_scores[cid])
            if score >= conf_thresh:
                cx, cy, bw, bh = row[:4]
                left = int((cx - bw / 2) * x_scale)
                top = int((cy - bh / 2) * y_scale)
                boxes.append([left, top, int(bw * x_scale), int(bh * y_scale)])
                scores.append(score)
                class_ids.append(cid)

        indices = cv2.dnn.NMSBoxes(boxes, scores, conf_thresh, nms_thresh)
        if len(indices) == 0:
            return None

        best_idx = int(np.array(indices).flatten()[0])
        best_class = classes[class_ids[best_idx]]
        best_score = round(float(scores[best_idx]), 4)
        bx, by, bw, bh = boxes[best_idx]
        hazard_cat = mappings.get(best_class.lower(), "ppe_compliance")

        return VisionFindingCandidate(
            hazard_category=hazard_cat,
            title=f"Potential {hazard_cat.replace('_', ' ')} ({best_class})",
            observation_description=(
                f"Local ONNX PPE model detected '{best_class}' (confidence {best_score:.2f}). "
                f"{observation_text}".strip()
            ),
            finding_stage="potential_concern",
            model_name=str(self._manifest.get("model_name", "custom-ppe-onnx")),
            model_version=str(self._manifest.get("model_version", "1.0.0")),
            model_confidence=best_score,
            bounding_box={"x": bx, "y": by, "width": bw, "height": bh, "label": best_class},
            image_quality=quality.to_dict(),
            uncertainty_info={
                "confidence_available": True,
                "requires_human_review": True,
                "recommend_additional_evidence": quality.quality_grade == "poor",
                "limitations": quality.notes + ["Detected object requires human verification before confirming safety finding."],
                "safety_disclaimer": "Automated detection is decision-support only and subject to occlusion, lighting, and camera angle.",
            },
        )

    @staticmethod
    def _infer_category_from_observation(observation_text: str, inspection_type: str) -> tuple[str, str]:
        text = observation_text.lower()
        if any(k in text for k in ("hard hat", "hardhat", "helmet")):
            return "missing_hard_hat", "Potential Missing Hard Hat in PPE Zone"
        if any(k in text for k in ("vest", "high-vis", "hi-vis", "high visibility")):
            return "missing_safety_vest", "Potential Missing High-Visibility Safety Vest"
        if any(k in text for k in ("boot", "footwear", "shoe")):
            return "missing_safety_footwear", "Potential Missing Protective Footwear"
        if any(k in text for k in ("scaffold", "guardrail", "toe board")):
            return "scaffolding", "Potential Scaffolding / Guardrail Safety Concern"
        if any(k in text for k in ("harness", "lanyard", "edge", "height", "fall")):
            return "working_at_height", "Potential Working-at-Height / Fall-Protection Concern"
        if any(k in text for k in ("cable", "electrical", "panel", "wiring", "exposed")):
            return "electrical_safety", "Potential Electrical Safety Concern"
        if any(k in text for k in ("debris", "clutter", "blocked", "obstruction", "housekeeping", "trip")):
            return "housekeeping", "Potential Housekeeping / Walkway Obstruction Concern"
        if any(k in text for k in ("restricted", "barrier", "unauthorized", "exclusion")):
            return "restricted_area", "Potential Unauthorized Entry into Restricted Area"
        if any(k in text for k in ("fire", "extinguisher", "flammable")):
            return "fire_safety", "Potential Fire Safety Concern"

        norm_type = inspection_type.lower().replace(" ", "_")
        return norm_type or "general_hazard", f"Potential {inspection_type} Safety Concern"
