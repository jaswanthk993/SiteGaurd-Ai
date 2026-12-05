from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from time import perf_counter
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
class DetectionBox:
    label: str
    confidence: float
    x: int
    y: int
    width: int
    height: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "confidence": self.confidence,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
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
    detections: List[Dict[str, Any]] = field(default_factory=list)
    inference_time_ms: float = 0.0


class ImageQualityAnalyzer:
    """Deterministic OpenCV + Pillow image quality evaluator."""

    def analyze(self, image_path: Optional[Path]) -> ImageQualityReport:
        if not image_path or not image_path.exists():
            return ImageQualityReport(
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


def analyze_image_quality(image_path: Path) -> ImageQualityReport:
    """Backward-compatible wrapper around ImageQualityAnalyzer."""
    return ImageQualityAnalyzer().analyze(image_path)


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


class PPEObjectDetector:
    """
    Optional local CPU ONNX PPE detector (onnxruntime primary, OpenCV DNN fallback).
    Refuses to run or fabricate PPE predictions unless verified PPE weights & manifest exist.
    """

    PPE_CLASS_TOKENS = {
        "helmet",
        "hard_hat",
        "hardhat",
        "no-helmet",
        "no_helmet",
        "no-hardhat",
        "no_hardhat",
        "vest",
        "safety_vest",
        "no-vest",
        "no_vest",
    }

    def __init__(self, models_dir: Optional[Path] = None) -> None:
        self.models_dir = models_dir or get_settings().models_path
        self.onnx_path = self.models_dir / "ppe_detector.onnx"
        self.manifest_path = self.models_dir / "ppe_manifest.json"
        self.manifest: Optional[Dict[str, Any]] = None
        self._ort_session = None
        self._cv_net = None
        self.runtime_backend: str = "none"
        self.load_error: Optional[str] = None
        self._load_model()

    def _load_model(self) -> None:
        if not (self.onnx_path.exists() and self.manifest_path.exists()):
            return
        try:
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            classes = {str(c).lower() for c in manifest.get("classes", [])}
            if not classes.intersection(self.PPE_CLASS_TOKENS):
                self.load_error = "Manifest classes do not declare PPE labels; generic object models cannot be used as PPE detectors."
                return
            try:
                import onnxruntime as ort

                self._ort_session = ort.InferenceSession(str(self.onnx_path), providers=["CPUExecutionProvider"])
                self.runtime_backend = "onnxruntime_cpu"
            except Exception:
                self._cv_net = cv2.dnn.readNetFromONNX(str(self.onnx_path))
                self.runtime_backend = "opencv_dnn_cpu"
            self.manifest = manifest
        except Exception as exc:
            self.load_error = str(exc)
            self._ort_session = None
            self._cv_net = None
            self.manifest = None

    @property
    def is_available(self) -> bool:
        return self.manifest is not None and (self._ort_session is not None or self._cv_net is not None)

    def detect(self, image_path: Path, confidence_override: Optional[float] = None) -> tuple[List[DetectionBox], float]:
        """Run actual CPU ONNX inference and NMS; returns (detections, inference_ms)."""
        if not self.is_available or self.manifest is None:
            return [], 0.0
        img = cv2.imread(str(image_path))
        if img is None:
            return [], 0.0

        t0 = perf_counter()
        input_size = int(self.manifest.get("input_size", 640))
        conf_thresh = float(
            confidence_override if confidence_override is not None else self.manifest.get("confidence_threshold", 0.35)
        )
        nms_thresh = float(self.manifest.get("nms_threshold", 0.45))
        classes: List[str] = list(self.manifest.get("classes", []))

        h, w = img.shape[:2]
        blob = cv2.dnn.blobFromImage(img, 1 / 255.0, (input_size, input_size), swapRB=True, crop=False)

        if self._ort_session is not None:
            input_name = self._ort_session.get_inputs()[0].name
            outputs = self._ort_session.run(None, {input_name: blob})[0]
        elif self._cv_net is not None:
            self._cv_net.setInput(blob)
            outputs = self._cv_net.forward()
        else:
            return [], 0.0

        preds = np.squeeze(outputs)
        if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
            preds = preds.T
        if preds.ndim == 1:
            preds = np.expand_dims(preds, axis=0)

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
                left = max(0, int((cx - bw / 2) * x_scale))
                top = max(0, int((cy - bh / 2) * y_scale))
                boxes.append([left, top, max(1, int(bw * x_scale)), max(1, int(bh * y_scale))])
                scores.append(score)
                class_ids.append(cid)

        indices = cv2.dnn.NMSBoxes(boxes, scores, conf_thresh, nms_thresh)
        detections: List[DetectionBox] = []
        if len(indices) > 0:
            for raw_idx in np.array(indices).flatten():
                idx = int(raw_idx)
                bx, by, bw, bh = boxes[idx]
                detections.append(
                    DetectionBox(
                        label=classes[class_ids[idx]],
                        confidence=round(float(scores[idx]), 4),
                        x=bx,
                        y=by,
                        width=bw,
                        height=bh,
                    )
                )
        detections.sort(key=lambda d: d.confidence, reverse=True)
        elapsed_ms = round((perf_counter() - t0) * 1000.0, 2)
        return detections, elapsed_ms


class HazardObservationProcessor:
    """Maps structured inspector text and inspection type into canonical hazard categories."""

    RULES = [
        (("hard hat", "hardhat", "helmet"), "missing_hard_hat", "Potential Missing Hard Hat in PPE Zone"),
        (("vest", "high-vis", "hi-vis", "high visibility"), "missing_safety_vest", "Potential Missing High-Visibility Safety Vest"),
        (("boot", "footwear", "shoe"), "missing_safety_footwear", "Potential Missing Protective Footwear"),
        (("scaffold", "guardrail", "toe board"), "scaffolding", "Potential Scaffolding / Guardrail Safety Concern"),
        (("harness", "lanyard", "edge", "height", "fall"), "working_at_height", "Potential Working-at-Height / Fall-Protection Concern"),
        (("cable", "electrical", "panel", "wiring", "exposed"), "electrical_safety", "Potential Electrical Safety Concern"),
        (("exit", "egress", "escape route"), "blocked_exit", "Potential Blocked Emergency Exit / Egress Path"),
        (("debris", "clutter", "blocked", "obstruction", "housekeeping", "trip"), "housekeeping", "Potential Housekeeping / Walkway Obstruction Concern"),
        (("restricted", "barrier", "unauthorized", "exclusion"), "restricted_area", "Potential Unauthorized Entry into Restricted Area"),
        (("fire", "extinguisher", "flammable"), "fire_safety", "Potential Fire Safety Concern"),
    ]

    def infer(self, observation_text: str, inspection_type: str) -> tuple[str, str]:
        text = observation_text.lower()
        for keywords, category, title in self.RULES:
            if any(k in text for k in keywords):
                return category, title
        norm_type = inspection_type.lower().replace(" ", "_")
        return norm_type or "general_hazard", f"Potential {inspection_type} Safety Concern"


class UncertaintyEvaluator:
    """Evaluates and explicitly discloses CV and inspection evidence uncertainty."""

    def evaluate(
        self,
        *,
        quality: ImageQualityReport,
        has_model_detections: bool,
        observation_text: str,
        detections: List[DetectionBox],
    ) -> Dict[str, Any]:
        limitations: List[str] = []
        if not has_model_detections:
            limitations.append(
                "No local PPE detection weights (models/ppe_detector.onnx) are installed or no PPE class met threshold; automated pixel-level PPE detection did not confirm this finding."
            )
        limitations.append("A single photograph cannot establish full site context, unseen angles, or continuous compliance.")

        if quality.quality_grade in ("poor", "fair", "unreadable"):
            limitations.extend(quality.notes)
        if not observation_text.strip():
            limitations.append(
                "No written inspector observation was supplied; additional human description or clearer photo is recommended."
            )
        if detections and detections[0].confidence < 0.55:
            limitations.append(
                f"Top detection confidence ({detections[0].confidence:.2f}) is moderate/low; occlusion or camera angle may affect accuracy."
            )

        recommend_more = quality.quality_grade in ("poor", "unreadable") or (
            not has_model_detections and not observation_text.strip()
        )
        return {
            "confidence_available": has_model_detections,
            "requires_human_review": True,
            "recommend_additional_evidence": recommend_more,
            "limitations": limitations,
            "safety_disclaimer": (
                "Missed detection does not prove PPE compliance, and a visible helmet alone does not confirm full compliance."
            ),
        }


class EvidenceProvenanceService:
    """Preserves immutable evidence provenance and writes separate annotated preview images."""

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        return hashlib.sha256(file_path.read_bytes()).hexdigest()

    @staticmethod
    def render_annotated_preview(
        *,
        source_path: Path,
        evidence_id: str,
        detections: List[DetectionBox],
    ) -> Optional[Path]:
        """Create a separate annotated preview only when actual model detections exist; never modifies source_path."""
        if not detections or not source_path.exists():
            return None
        img = cv2.imread(str(source_path))
        if img is None:
            return None

        for det in detections:
            is_violation = "no" in det.label.lower() or "missing" in det.label.lower()
            color = (30, 40, 220) if is_violation else (40, 160, 40)
            p1 = (det.x, det.y)
            p2 = (det.x + det.width, det.y + det.height)
            cv2.rectangle(img, p1, p2, color, 2)
            label_txt = f"{det.label} ({det.confidence:.2f})"
            cv2.putText(img, label_txt, (det.x, max(18, det.y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

        out_path = get_settings().previews_dir / f"{evidence_id}_annotated.png"
        cv2.imwrite(str(out_path), img)
        return out_path


class VisionPipeline:
    """
    Modular CV pipeline coordinating:
      ImageQualityAnalyzer -> PPEObjectDetector -> HazardObservationProcessor -> UncertaintyEvaluator -> EvidenceProvenanceService
    """

    def __init__(self, models_dir: Optional[Path] = None) -> None:
        self.quality_analyzer = ImageQualityAnalyzer()
        self.detector = PPEObjectDetector(models_dir=models_dir)
        self.observation_processor = HazardObservationProcessor()
        self.uncertainty_evaluator = UncertaintyEvaluator()
        self.provenance_service = EvidenceProvenanceService()

    def get_status(self) -> Dict[str, Any]:
        if self.detector.is_available and self.detector.manifest is not None:
            return {
                "mode": "local_onnx_ppe",
                "runtime_backend": self.detector.runtime_backend,
                "model_name": self.detector.manifest.get("model_name", "custom-ppe-onnx"),
                "model_version": self.detector.manifest.get("model_version", "1.0.0"),
                "license": self.detector.manifest.get("license", "unspecified"),
                "supported_classes": self.detector.manifest.get("classes", []),
                "weights_installed": True,
            }
        return {
            "mode": "honest_observation_fallback",
            "runtime_backend": "opencv_quality_only",
            "model_name": "quality-and-human-observation-fallback",
            "model_version": "1.1.0",
            "license": "Apache-2.0 / Built-in OpenCV Quality Analyzer",
            "supported_classes": [],
            "weights_installed": False,
            "load_error": self.detector.load_error,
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
        evidence_id: Optional[str] = None,
        confidence_override: Optional[float] = None,
    ) -> VisionFindingCandidate:
        t_start = perf_counter()
        quality = self.quality_analyzer.analyze(image_path)

        detections: List[DetectionBox] = []
        inf_ms = 0.0
        if self.detector.is_available and image_path and image_path.exists():
            detections, inf_ms = self.detector.detect(image_path, confidence_override=confidence_override)

        if detections and self.detector.manifest is not None:
            mappings: Dict[str, str] = dict(self.detector.manifest.get("hazard_mappings", {}))
            # Prioritize safety violation classes (e.g., NO-Hardhat, NO-Safety Vest) over neutral/compliant detections
            violation_dets = [
                d for d in detections if d.label.lower().startswith("no-") or "missing" in d.label.lower()
            ]
            primary = violation_dets[0] if violation_dets else detections[0]
            hazard_cat = mappings.get(primary.label.lower(), "ppe_compliance")
            if not violation_dets and observation_text.strip():
                obs_cat, _ = self.observation_processor.infer(observation_text, inspection_type)
                if obs_cat != "ppe_compliance":
                    hazard_cat = obs_cat

            if evidence_id and image_path:
                self.provenance_service.render_annotated_preview(
                    source_path=image_path, evidence_id=evidence_id, detections=detections
                )
            uncertainty = self.uncertainty_evaluator.evaluate(
                quality=quality,
                has_model_detections=True,
                observation_text=observation_text,
                detections=detections,
            )
            class_counts: Dict[str, int] = {}
            for d in detections:
                class_counts[d.label] = class_counts.get(d.label, 0) + 1
            counts_summary = ", ".join(f"{k}: {v}" for k, v in class_counts.items())

            return VisionFindingCandidate(
                hazard_category=hazard_cat,
                title=(
                    f"Potential {hazard_cat.replace('_', ' ')} ({primary.label})"
                    if violation_dets
                    else f"PPE Scene Analysis ({counts_summary})"
                ),
                observation_description=(
                    f"Local ONNX PPE model ({self.detector.runtime_backend}) detected {len(detections)} object(s) "
                    f"[{counts_summary}]; primary='{primary.label}' (confidence {primary.confidence:.2f}). "
                    f"{observation_text}".strip()
                ),
                finding_stage="potential_concern" if violation_dets else "detected_object",
                model_name=str(self.detector.manifest.get("model_name", "custom-ppe-onnx")),
                model_version=str(self.detector.manifest.get("model_version", "1.0.0")),
                model_confidence=primary.confidence,
                bounding_box=primary.to_dict(),
                image_quality=quality.to_dict(),
                uncertainty_info=uncertainty,
                detections=[d.to_dict() for d in detections],
                inference_time_ms=inf_ms,
            )

        category, title = self.observation_processor.infer(observation_text, inspection_type)
        uncertainty = self.uncertainty_evaluator.evaluate(
            quality=quality,
            has_model_detections=False,
            observation_text=observation_text,
            detections=[],
        )
        desc_parts = [
            f"Inspector observation: {observation_text.strip()}"
            if observation_text.strip()
            else f"Submitted visual evidence under '{inspection_type}' queued for human safety review.",
            f"Image quality assessment: {quality.quality_grade.upper()} ({quality.width_px or '?'}x{quality.height_px or '?'}px).",
        ]
        total_ms = round((perf_counter() - t_start) * 1000.0, 2)
        return VisionFindingCandidate(
            hazard_category=category,
            title=title,
            observation_description=" ".join(desc_parts),
            finding_stage="potential_concern",
            model_name="quality-and-human-observation-fallback",
            model_version="1.1.0",
            model_confidence=None,
            bounding_box=None,
            image_quality=quality.to_dict(),
            uncertainty_info=uncertainty,
            detections=[],
            inference_time_ms=total_ms,
        )
