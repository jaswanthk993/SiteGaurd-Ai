"""
SiteGuard AI — Reproducible Evaluation Framework
Executes real benchmarks against:
  1. Computer Vision Pipeline (image quality telemetry + honest fallback check)
  2. Deterministic Risk Assessment Engine
  3. Verification Before/After Comparison Engine
  4. Multi-Agent Orchestration & Tool Governance
Never fabricates accuracy metrics; explicitly states limitations when optional weights are absent.
"""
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

import hashlib  # noqa: E402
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


def evaluate_vision_and_quality(tmp_dir: Path) -> dict:
    pipeline = VisionPipeline()
    status = pipeline.get_status()

    # Evaluate real OpenCV image quality gate (adequate vs degraded) across 6 synthetic samples
    samples = [
        ("sharp_no_hat.png", make_synthetic_scene(label="SHARP1", has_hardhat=False), False),
        ("sharp_with_hat.png", make_synthetic_scene(label="SHARP2", has_hardhat=True), False),
        ("sharp_scaffold.png", make_synthetic_scene(label="SHARP3", scaffold_bar=True), False),
        ("blurry_occluded.png", make_synthetic_scene(label="BLUR1", occluded=True, blurry=True), True),
        ("blurry_ppe.png", make_synthetic_scene(label="BLUR2", has_hardhat=False, blurry=True), True),
        ("blurry_multi.png", make_synthetic_scene(label="BLUR3", worker_count=2, blurry=True), True),
    ]

    latencies_ms = []
    tp = fp = tn = fn = 0
    for name, raw, expected_degraded in samples:
        p = tmp_dir / name
        p.write_bytes(raw)
        t0 = perf_counter()
        q = analyze_image_quality(p)
        cand = pipeline.analyze_evidence(image_path=p, observation_text="Evaluation sample")
        latencies_ms.append((perf_counter() - t0) * 1000.0)
        pred_degraded = q.is_blurry or q.is_low_resolution or q.quality_grade in ("poor", "unreadable")
        if expected_degraded and pred_degraded:
            tp += 1
        elif not expected_degraded and pred_degraded:
            fp += 1
        elif not expected_degraded and not pred_degraded:
            tn += 1
        else:
            fn += 1
        assert cand.model_confidence is None if not status["weights_installed"] else cand.model_confidence is not None

    return {
        "vision_adapter_status": status,
        "ppe_object_detection_evaluated": bool(status["weights_installed"]),
        "ppe_object_detection_note": (
            "PPE object-detection model precision/recall is NOT evaluated because no optional ONNX PPE weights are installed in models/. "
            "Quality gate metrics below are real measurements from OpenCV."
        ),
        "quality_gate_samples": len(samples),
        "quality_gate_confusion_matrix": {"tp_degraded": tp, "fp_degraded": fp, "tn_adequate": tn, "fn_adequate": fn},
        "quality_gate_metrics": _prf(tp, fp, fn),
        "mean_inference_ms": round(sum(latencies_ms) / len(latencies_ms), 2),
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
    ]
    passed = 0
    for l, c, e, ctrl, exp_score, exp_sev in cases:
        res = calculate_risk(likelihood=l, consequence=c, exposure=e, existing_controls_factor=ctrl)
        if res.final_score == exp_score and res.severity_level == exp_sev:
            passed += 1
    return {
        "total_cases": len(cases),
        "passed_cases": passed,
        "consistency_rate": round(passed / len(cases), 4),
    }


def evaluate_verification_comparator(tmp_dir: Path) -> dict:
    orig_bytes = make_synthetic_scene(label="ORIG", has_hardhat=False)
    orig_path = tmp_dir / "orig.png"
    orig_path.write_bytes(orig_bytes)
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()

    rem1 = make_synthetic_scene(label="REM1", has_hardhat=True, remediated=True)
    rem2 = make_synthetic_scene(label="REM2", has_hardhat=True, has_vest=True, remediated=True)
    blur = make_synthetic_scene(label="BLUR_VER", has_hardhat=True, blurry=True)
    ambig = make_synthetic_scene(label="ORIG", has_hardhat=False)  # duplicate!

    import numpy as np
    from PIL import Image
    from io import BytesIO
    rng = np.random.default_rng(42)
    unrel_img = Image.fromarray(rng.integers(160, 255, size=(400, 500, 3), dtype=np.uint8))
    ubuf = BytesIO()
    unrel_img.save(ubuf, format="PNG")
    unrelated = ubuf.getvalue()

    pairs = [
        ("valid_remediation_1.png", rem1, "Worker wearing compliant hard hat and vest.", "VERIFIED"),
        ("valid_remediation_2.png", rem2, "Hard hat issued and Zone B signage verified.", "VERIFIED"),
        ("duplicate_photo.png", ambig, "Re-uploaded original photo.", "REJECTED"),
        ("unrelated_noise.png", unrelated, "Wrong site photo.", "REJECTED"),
        ("blurry_proof.png", blur, "Blurry capture after fix.", "INCONCLUSIVE"),
    ]

    confusion: dict[str, dict[str, int]] = {
        o: {"VERIFIED": 0, "REJECTED": 0, "INCONCLUSIVE": 0} for o in ("VERIFIED", "REJECTED", "INCONCLUSIVE")
    }
    correct = 0
    for name, raw, notes, expected in pairs:
        p = tmp_dir / name
        p.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        res = compare_evidence(
            original_path=orig_path,
            original_sha256=orig_sha,
            corrective_path=p,
            corrective_sha256=sha,
            action_description="Issue compliant hard hat",
            supervisor_notes=notes,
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
        # Verify ToolRegistry blocks unauthorized call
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

> **Methodology & Honesty Guarantee:** Every number in this report is measured directly by `evaluation/run_evaluation.py` against local synthetic test suites and persisted database records. No accuracy claims or metrics are fabricated.

## 1. Computer Vision & Image Quality Pipeline

- **Active Mode:** `{v["vision_adapter_status"]["mode"]}` (`{v["vision_adapter_status"]["model_name"]}`)
- **PPE Weights Installed:** `{v["vision_adapter_status"]["weights_installed"]}`
- **PPE Object-Detection Limitation:** {v["ppe_object_detection_note"]}
- **OpenCV Image Quality Gate (n={v["quality_gate_samples"]} synthetic images):**
  - Precision (Degraded Detection): **{v["quality_gate_metrics"]["precision"]}**
  - Recall (Degraded Detection): **{v["quality_gate_metrics"]["recall"]}**
  - F1 Score: **{v["quality_gate_metrics"]["f1"]}**
  - Confusion Matrix: `{v["quality_gate_confusion_matrix"]}`
  - Mean Quality + Pipeline Analysis Time: **{v["mean_inference_ms"]} ms/image**

## 2. Deterministic Risk Assessment Engine

- **Test Cases Executed:** {r["total_cases"]}
- **Passed Cases:** {r["passed_cases"]}
- **Deterministic Rule Consistency Rate:** **{r["consistency_rate"] * 100:.1f}%**
- **Note:** Uses configurable demonstration matrix; not represented as an officially certified statutory safety standard.

## 3. Verification Before/After Evidence Comparator

- **Synthetic Evidence Pairs Evaluated:** {ver["total_pairs"]}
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
