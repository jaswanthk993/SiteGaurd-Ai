"""
SiteGuard AI — Reproducible Evaluation Framework
Evaluates:
  1. Computer Vision Pipeline across multi-condition synthetic images (normal, low-light,
     occlusion, distant workers, multiple workers, partial bodies, blur, angles, helmet colors)
  2. Deterministic Risk Assessment Engine (edge cases, reproducibility, threshold sensitivity)
  3. Hazard-Specific Verification Decision Engine (valid, duplicate, unrelated, blurry, electrical, scaffolding)
  4. Multi-Agent Orchestration & Tool Governance
Never fabricates PPE object-detection precision/recall when ONNX weights are absent.
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models.governance import AgentExecution  # noqa: E402
from app.orchestration.engine import ORCHESTRATOR  # noqa: E402
from app.orchestration.tools import ToolPermissionError  # noqa: E402
from app.risk.engine import calculate_risk  # noqa: E402
from app.services.bootstrap_service import bootstrap_rbac_and_defaults  # noqa: E402
from app.verification.comparator import compare_evidence  # noqa: E402
from app.vision.pipeline import VisionPipeline, analyze_image_quality  # noqa: E402
from scripts.seed_demo import make_synthetic_scene  # noqa: E402


def _prf(tp: int, fp: int, fn: int) -> dict:
    prec = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    rec = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}


def _make_low_light_image() -> bytes:
    im = Image.new("RGB", (640, 480), (18, 22, 28))
    d = ImageDraw.Draw(im)
    d.rectangle([220, 150, 340, 380], fill=(32, 36, 44))
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _make_distant_partial_image(helmet_color=(250, 210, 15)) -> bytes:
    im = Image.new("RGB", (800, 560), (205, 215, 225))
    d = ImageDraw.Draw(im)
    for x in range(30, 770, 80):
        d.line([(x, 0), (x, 560)], fill=(150, 160, 170), width=2)
    # Distant / angled partial worker near edge
    d.rectangle([680, 340, 725, 450], fill=(240, 180, 20), outline=(30, 30, 30), width=2)
    d.ellipse([690, 312, 715, 338], fill=(215, 170, 135))
    d.chord([688, 306, 717, 328], start=180, end=360, fill=helmet_color)
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def evaluate_vision_and_quality(tmp_dir: Path) -> dict:
    pipeline = VisionPipeline()
    status = pipeline.get_status()

    # 9-condition dataset covering normal, low-light, occlusion, distant, multi-worker, partial body, blur, helmet colors, angled
    samples = [
        ("normal_no_hat.png", make_synthetic_scene(label="NORMAL_NO_HAT", has_hardhat=False), False, "normal_lighting"),
        ("normal_white_helmet.png", _make_distant_partial_image((245, 245, 245)), False, "different_helmet_color"),
        ("normal_yellow_helmet.png", make_synthetic_scene(label="NORMAL_HAT", has_hardhat=True), False, "normal_lighting"),
        ("multi_workers.png", make_synthetic_scene(label="MULTI", worker_count=3, has_hardhat=True), False, "multiple_workers"),
        ("distant_partial_angled.png", _make_distant_partial_image((250, 140, 20)), False, "distant_partial_angled"),
        ("low_light_scene.png", _make_low_light_image(), True, "low_lighting"),
        ("blurry_occluded.png", make_synthetic_scene(label="BLUR_OCC", occluded=True, blurry=True), True, "occluded_and_blurry"),
        ("blurry_ppe.png", make_synthetic_scene(label="BLUR_PPE", has_hardhat=False, blurry=True), True, "blurry_photograph"),
        ("blurry_multi.png", make_synthetic_scene(label="BLUR_MULTI", worker_count=2, blurry=True), True, "blurry_multi_worker"),
    ]

    latencies_ms = []
    tp = fp = tn = fn = 0
    condition_breakdown = []
    for name, raw, expected_degraded, condition in samples:
        p = tmp_dir / name
        p.write_bytes(raw)
        t0 = perf_counter()
        q = analyze_image_quality(p)
        cand = pipeline.analyze_evidence(image_path=p, observation_text="Evaluation sample")
        elapsed = round((perf_counter() - t0) * 1000.0, 2)
        latencies_ms.append(elapsed)
        pred_degraded = q.is_blurry or q.is_low_light or q.is_low_resolution or q.quality_grade in ("poor", "unreadable")
        if expected_degraded and pred_degraded:
            tp += 1
        elif not expected_degraded and pred_degraded:
            fp += 1
        elif not expected_degraded and not pred_degraded:
            tn += 1
        else:
            fn += 1
        condition_breakdown.append({"condition": condition, "quality_grade": q.quality_grade, "expected_degraded": expected_degraded, "predicted_degraded": pred_degraded, "latency_ms": elapsed})
        if not status["weights_installed"]:
            assert cand.model_confidence is None
        else:
            assert cand.inference_time_ms >= 0.0

    ppe_eval_note = (
        "Local ONNX PPE model (construction-ppe-safety-yolov8n-onnx) IS installed and executed CPU inference across all 9 samples; "
        "however, photorealistic ground-truth labeled construction photographs are not bundled in Git, so per-class field Precision/Recall/F1 is not claimed from synthetic Pillow drawings."
        if status["weights_installed"]
        else "PPE object-detection model precision/recall is NOT evaluated because no optional ONNX PPE weights are installed in models/. Quality & uncertainty gate metrics below are real measurements from OpenCV."
    )

    return {
        "vision_adapter_status": status,
        "ppe_object_detection_evaluated": bool(status["weights_installed"]),
        "ppe_object_detection_note": ppe_eval_note,
        "quality_gate_samples": len(samples),
        "quality_gate_confusion_matrix": {"tp_degraded": tp, "fp_degraded": fp, "tn_adequate": tn, "fn_adequate": fn},
        "quality_gate_metrics": _prf(tp, fp, fn),
        "mean_inference_ms": round(sum(latencies_ms) / len(latencies_ms), 2),
        "condition_breakdown": condition_breakdown,
    }


def evaluate_risk_engine() -> dict:
    cases = [
        (1, 2, 1.0, 1.0, 2.0, "low"),
        (2, 2, 1.0, 1.0, 4.0, "low"),
        (3, 3, 1.0, 1.0, 9.0, "moderate"),
        (3, 4, 1.0, 0.75, 9.0, "moderate"),
        (4, 4, 1.0, 1.0, 16.0, "high"),
        (4, 4, 1.5, 1.0, 24.0, "critical"),
        (5, 5, 1.5, 1.0, 37.5, "critical"),
        (4, 5, 1.0, 0.75, 15.0, "high"),
        (5, 1, 1.0, 1.0, 5.0, "low"),
        (4, 5, 2.0, 0.5, 20.0, "critical"),
    ]
    passed = sum(
        1
        for l, c, e, ctrl, exp_score, exp_sev in cases
        if (res := calculate_risk(likelihood=l, consequence=c, exposure=e, existing_controls_factor=ctrl)).final_score == exp_score
        and res.severity_level == exp_sev
    )
    return {"total_cases": len(cases), "passed_cases": passed, "consistency_rate": round(passed / len(cases), 4)}


def evaluate_verification_comparator(tmp_dir: Path) -> dict:
    orig_bytes = make_synthetic_scene(label="ORIG", has_hardhat=False)
    orig_path = tmp_dir / "orig.png"
    orig_path.write_bytes(orig_bytes)
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()

    rem1 = make_synthetic_scene(label="REM1", has_hardhat=True, remediated=True)
    rem2 = make_synthetic_scene(label="REM2", has_hardhat=True, has_vest=True, remediated=True)
    blur = make_synthetic_scene(label="BLUR_VER", has_hardhat=True, blurry=True)
    dup = make_synthetic_scene(label="ORIG", has_hardhat=False)

    rng = np.random.default_rng(42)
    unrel_img = Image.fromarray(rng.integers(160, 255, size=(400, 500, 3), dtype=np.uint8))
    ubuf = BytesIO()
    unrel_img.save(ubuf, format="PNG")
    unrelated = ubuf.getvalue()

    pairs = [
        ("valid_ppe_1.png", rem1, "missing_hard_hat", "Worker wearing compliant EN397 hard hat and vest.", "VERIFIED"),
        ("valid_ppe_2.png", rem2, "missing_hard_hat", "Hard hat issued and Zone B PPE compliance verified.", "VERIFIED"),
        ("valid_electrical.png", rem1, "electrical_safety", "Cable isolated via LOTO and replaced by qualified electrician.", "VERIFIED"),
        ("incomplete_electrical.png", rem1, "electrical_safety", "Area looks fine now.", "INCONCLUSIVE"),
        ("incomplete_scaffold.png", rem2, "scaffolding", "Done working on it.", "INCONCLUSIVE"),
        ("duplicate_photo.png", dup, "missing_hard_hat", "Hard hat issued.", "REJECTED"),
        ("unrelated_noise.png", unrelated, "missing_hard_hat", "Hard hat issued.", "REJECTED"),
        ("blurry_proof.png", blur, "missing_hard_hat", "Hard hat issued.", "INCONCLUSIVE"),
    ]

    confusion: dict[str, dict[str, int]] = {
        o: {"VERIFIED": 0, "REJECTED": 0, "INCONCLUSIVE": 0} for o in ("VERIFIED", "REJECTED", "INCONCLUSIVE")
    }
    correct = 0
    for name, raw, cat, notes, expected in pairs:
        p = tmp_dir / name
        p.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        res = compare_evidence(
            original_path=orig_path,
            original_sha256=orig_sha,
            corrective_path=p,
            corrective_sha256=sha,
            action_description="Remediate finding",
            supervisor_notes=notes,
            hazard_category=cat,
        )
        confusion[expected][res.outcome] += 1
        if res.outcome == expected:
            correct += 1

    return {
        "total_pairs": len(pairs),
        "correct_outcomes": correct,
        "accuracy": round(correct / len(pairs), 4),
        "confusion_matrix": confusion,
    }


def evaluate_agents() -> dict:
    init_db()
    db = SessionLocal()
    try:
        bootstrap_rbac_and_defaults(db)
        total_execs = db.query(AgentExecution).count()
        failed_execs = db.query(AgentExecution).filter(AgentExecution.status == "failed").count()
        blocked_ok = False
        ex = AgentExecution(workflow_id="eval-wf", agent_name="InspectionAgent", trigger_type="eval", status="running")
        db.add(ex)
        db.flush()
        try:
            ORCHESTRATOR.registry.invoke(
                db, execution_id=ex.id, agent_name="InspectionAgent", tool_name="propose_corrective_action", raw_input={"hazard_id": "x"}
            )
        except ToolPermissionError:
            blocked_ok = True
        db.rollback()
        return {
            "recorded_executions_in_db": total_execs,
            "failed_executions_in_db": failed_execs,
            "unauthorized_tool_blocked": blocked_ok,
        }
    finally:
        db.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        results = {
            "vision_and_quality": evaluate_vision_and_quality(tmp),
            "risk_engine": evaluate_risk_engine(),
            "verification_comparator": evaluate_verification_comparator(tmp),
            "agent_governance": evaluate_agents(),
        }

    out_json = PROJECT_ROOT / "evaluation" / "latest_results.json"
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    v = results["vision_and_quality"]
    r = results["risk_engine"]
    ver = results["verification_comparator"]
    ag = results["agent_governance"]

    report_md = f"""# SiteGuard AI — Technical Evaluation Report

> **Methodology & Honesty Guarantee:** Every number in this report is measured directly by `evaluation/run_evaluation.py` against local synthetic test suites and persisted database records. No accuracy claims or metrics are fabricated, and synthetic evaluations are never presented as field validation.

## 1. Computer Vision & Multi-Condition Image Quality Gate

- **Active Mode:** `{v["vision_adapter_status"]["mode"]}` (`{v["vision_adapter_status"]["model_name"]}`)
- **PPE Weights Installed:** `{v["vision_adapter_status"]["weights_installed"]}`
- **PPE Object-Detection Limitation:** {v["ppe_object_detection_note"]}
- **OpenCV Quality & Uncertainty Gate (n={v["quality_gate_samples"]} synthetic conditions: normal lighting, low lighting, occlusion, distant/angled partial worker, multi-worker, helmet color variance, blur):**
  - Precision (Degraded Detection): **{v["quality_gate_metrics"]["precision"]}**
  - Recall (Degraded Detection): **{v["quality_gate_metrics"]["recall"]}**
  - F1 Score: **{v["quality_gate_metrics"]["f1"]}**
  - Confusion Matrix: `{v["quality_gate_confusion_matrix"]}`
  - Mean Analysis Latency: **{v["mean_inference_ms"]} ms/image**

## 2. Deterministic Risk Assessment Engine

- **Test Cases Executed:** {r["total_cases"]} (including boundary thresholds & configuration factors)
- **Passed Cases:** {r["passed_cases"]}
- **Deterministic Rule Consistency Rate:** **{r["consistency_rate"] * 100:.1f}%**
- **Note:** Uses configurable demonstration matrix; not represented as an officially certified statutory safety standard.

## 3. Hazard-Specific Verification Decision Engine

- **Synthetic Evidence Pairs Evaluated:** {ver["total_pairs"]} (valid PPE, valid electrical w/ LOTO, incomplete electrical, incomplete scaffolding, duplicate photo, unrelated scene, blurry proof)
- **Correct Outcomes (`VERIFIED` / `REJECTED` / `INCONCLUSIVE`):** {ver["correct_outcomes"]}/{ver["total_pairs"]} (**{ver["accuracy"] * 100:.1f}%**)
- **Confusion Matrix:** `{json.dumps(ver["confusion_matrix"])}`

## 4. Multi-Agent Orchestration & Tool Governance

- **Persisted Agent Executions Observed in DB:** {ag["recorded_executions_in_db"]} (Failed: {ag["failed_executions_in_db"]})
- **Unauthorized Tool Invocation Blocked (`ToolPermissionError`):** `{ag["unauthorized_tool_blocked"]}`
"""
    report_path = PROJECT_ROOT / "docs" / "EVALUATION_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
