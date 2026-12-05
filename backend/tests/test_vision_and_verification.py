from io import BytesIO
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from app.verification.comparator import HazardSpecificEvidenceValidator, compare_evidence
from app.vision.pipeline import (
    DetectionBox,
    EvidenceProvenanceService,
    ImageQualityAnalyzer,
    PPEObjectDetector,
    VisionPipeline,
)


def _write_test_img(path: Path, low_light: bool = False) -> None:
    color = (15, 18, 22) if low_light else (200, 210, 220)
    im = Image.new("RGB", (640, 480), color)
    d = ImageDraw.Draw(im)
    if not low_light:
        for x in range(20, 620, 50):
            d.line([(x, 10), (x, 470)], fill=(120, 130, 140), width=2)
    im.save(path, format="PNG")


def test_modular_image_quality_and_low_light_detection(tmp_path: Path):
    good = tmp_path / "good.png"
    dark = tmp_path / "dark.png"
    _write_test_img(good, low_light=False)
    _write_test_img(dark, low_light=True)

    analyzer = ImageQualityAnalyzer()
    q_good = analyzer.analyze(good)
    q_dark = analyzer.analyze(dark)
    assert q_good.quality_grade == "good"
    assert q_dark.is_low_light is True
    assert q_dark.quality_grade in ("fair", "poor")


def test_generic_coco_manifest_rejected_by_ppe_detector(tmp_path: Path):
    # Ensure a generic COCO manifest without PPE tokens is never treated as a PPE detector
    (tmp_path / "ppe_detector.onnx").write_bytes(b"not-real-onnx")
    (tmp_path / "ppe_manifest.json").write_text(
        json.dumps({"model_name": "coco-only", "classes": ["person", "bicycle", "car"]}),
        encoding="utf-8",
    )
    det = PPEObjectDetector(models_dir=tmp_path)
    assert det.is_available is False
    assert det.load_error is not None

    pipeline = VisionPipeline(models_dir=tmp_path)
    assert pipeline.get_status()["weights_installed"] is False


def test_annotated_preview_generated_only_with_detections(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SITEGUARD_STORAGE_DIR", str(tmp_path / "storage"))
    from app.core.config import get_settings

    get_settings.cache_clear()
    src = tmp_path / "src.png"
    _write_test_img(src)

    assert EvidenceProvenanceService.render_annotated_preview(source_path=src, evidence_id="ev-none", detections=[]) is None
    out = EvidenceProvenanceService.render_annotated_preview(
        source_path=src,
        evidence_id="ev-det",
        detections=[DetectionBox(label="no-helmet", confidence=0.88, x=100, y=50, width=80, height=80)],
    )
    assert out is not None and out.exists()
    get_settings.cache_clear()


def test_hazard_specific_scaffolding_and_blocked_exit_verification(tmp_path: Path):
    orig = tmp_path / "orig.png"
    corr = tmp_path / "corr.png"
    _write_test_img(orig)
    _write_test_img(corr)
    im2 = Image.open(corr)
    d = ImageDraw.Draw(im2)
    d.rectangle([50, 220, 590, 250], fill=(40, 150, 80), outline=(20, 20, 20), width=4)
    im2.save(corr, format="PNG")

    res_inc = compare_evidence(
        original_path=orig,
        original_sha256="aaa",
        corrective_path=corr,
        corrective_sha256="bbb",
        action_description="Install scaffold mid-rail",
        supervisor_notes="Fixed area.",
        hazard_category="scaffolding",
    )
    assert res_inc.outcome == "INCONCLUSIVE"
    assert len(res_inc.additional_evidence_requests) == 1

    res_ok = compare_evidence(
        original_path=orig,
        original_sha256="aaa",
        corrective_path=corr,
        corrective_sha256="bbb",
        action_description="Install scaffold mid-rail",
        supervisor_notes="Mid-rail and toe-board installed and scaffold green-tagged by competent person.",
        hazard_category="scaffolding",
    )
    assert res_ok.outcome == "VERIFIED"
