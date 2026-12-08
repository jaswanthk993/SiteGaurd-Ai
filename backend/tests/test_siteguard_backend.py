from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import safe_resolve_storage_file
from app.database.session import SessionLocal
from app.main import create_app
from app.models.governance import AgentExecution
from app.orchestration.engine import ORCHESTRATOR
from app.orchestration.tools import ToolPermissionError
from app.risk.engine import calculate_risk
from tests.helpers import reset_test_database


def _make_png_bytes(color=(30, 80, 140), width=640, height=480, draw_box=False, blur=False) -> bytes:
    img = Image.new("RGB", (width, height), color)
    draw = ImageDraw.Draw(img)
    # Add texture/edges so Laplacian sharpness is realistic
    for x in range(20, width - 20, 40):
        draw.line([(x, 20), (x, height - 20)], fill=(220, 220, 220), width=2)
    draw.rectangle([180, 120, 320, 380], fill=(180, 130, 90), outline=(255, 255, 255), width=3)
    if draw_box:
        # Draw yellow hard hat / remediation barrier
        draw.ellipse([215, 75, 285, 130], fill=(250, 210, 20), outline=(40, 40, 40), width=3)
        draw.rectangle([100, 320, 540, 360], fill=(240, 140, 20), outline=(20, 20, 20), width=3)
    if blur:
        from PIL import ImageFilter
        img = img.filter(ImageFilter.GaussianBlur(radius=9))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    reset_test_database()
    app = create_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str = "SiteGuard123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_production_secret_key_posture():
    from app.core.config import Settings

    weak = Settings(env="production", secret_key="change-me-to-a-long-random-secret-at-least-32-chars")
    with pytest.raises(RuntimeError):
        weak.validate_security_posture()

    short = Settings(env="production", secret_key="too-short")
    with pytest.raises(RuntimeError):
        short.validate_security_posture()

    strong = Settings(env="production", secret_key="A9f!kL2pQ8zX4mR7wT1vY6nB3cH5jD0s")
    strong.validate_security_posture()


def test_deterministic_risk_calculation():
    r1 = calculate_risk(likelihood=4, consequence=4, exposure=1.5, existing_controls_factor=1.0, category="missing_hard_hat")
    r2 = calculate_risk(likelihood=4, consequence=4, exposure=1.5, existing_controls_factor=1.0, category="missing_hard_hat")
    assert r1.raw_score == 16.0
    assert r1.final_score == 24.0
    assert r1.severity_level == "critical"
    assert r1 == r2
    assert r1.is_demonstration_matrix is True


def test_path_traversal_and_upload_security(client: TestClient):
    base = get_settings().evidence_dir
    with pytest.raises(ValueError):
        safe_resolve_storage_file(base, "../secret.txt")
    with pytest.raises(ValueError):
        safe_resolve_storage_file(base, "sub/file.png")

    token = _login(client, "inspector@siteguard.ai")
    headers = {"Authorization": f"Bearer {token}"}
    # Spoofed EXE renamed to .jpg must be rejected by magic-byte check
    resp = client.post(
        "/api/v1/evidence/upload",
        headers=headers,
        files={"file": ("malware.jpg", b"MZ\x90\x00THIS_IS_EXE", "image/jpeg")},
        data={"purpose": "inspection_original"},
    )
    assert resp.status_code == 400
    assert "JPEG" in resp.json()["detail"]


def test_tool_registry_permission_enforcement():
    db = SessionLocal()
    try:
        ex = AgentExecution(
            workflow_id="test-wf",
            agent_name="SupervisorProxyAgent",
            trigger_type="test",
            status="running",
        )
        db.add(ex)
        db.flush()
        with pytest.raises(ToolPermissionError):
            ORCHESTRATOR.registry.invoke(
                db,
                execution_id=ex.id,
                agent_name="InspectionAgent",
                tool_name="compute_deterministic_risk",
                raw_input={"hazard_id": "nonexistent"},
            )
    finally:
        db.rollback()
        db.close()


def test_end_to_end_closed_loop_workflow(client: TestClient):
    mgr_token = _login(client, "manager@siteguard.ai")
    insp_token = _login(client, "inspector@siteguard.ai")
    rev_token = _login(client, "reviewer@siteguard.ai")
    sup_token = _login(client, "supervisor@siteguard.ai")

    mgr_h = {"Authorization": f"Bearer {mgr_token}"}
    insp_h = {"Authorization": f"Bearer {insp_token}"}
    rev_h = {"Authorization": f"Bearer {rev_token}"}
    sup_h = {"Authorization": f"Bearer {sup_token}"}

    # 1. Create site & zone (RBAC: inspector cannot create site)
    forbidden_site = client.post(
        "/api/v1/sites",
        headers=insp_h,
        json={"name": "Unauthorized", "code": "UNAUTH", "location": "Dubai"},
    )
    assert forbidden_site.status_code == 403

    site_resp = client.post(
        "/api/v1/sites",
        headers=mgr_h,
        json={
            "name": "Dubai Tower Test Project",
            "code": "DT-TEST-01",
            "location": "Dubai, United Arab Emirates",
            "is_synthetic_demo": True,
        },
    )
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    zone_resp = client.post(
        f"/api/v1/sites/{site_id}/zones",
        headers=mgr_h,
        json={"name": "Zone B, Level 3", "level_or_area": "Level 3", "risk_profile": "high"},
    )
    assert zone_resp.status_code == 201
    zone_id = zone_resp.json()["id"]

    # 2. Create draft inspection & upload original hazard evidence
    insp_resp = client.post(
        "/api/v1/inspections",
        headers=insp_h,
        json={
            "site_id": site_id,
            "zone_id": zone_id,
            "inspection_type": "PPE Compliance",
            "summary_notes": "Worker observed without a hard hat in designated PPE zone.",
            "status": "draft",
        },
    )
    assert insp_resp.status_code == 201
    insp_id = insp_resp.json()["id"]

    orig_img = _make_png_bytes(draw_box=False)
    ev_resp = client.post(
        "/api/v1/evidence/upload",
        headers=insp_h,
        files={"file": ("worker_no_helmet.png", orig_img, "image/png")},
        data={"purpose": "inspection_original", "inspection_id": insp_id},
    )
    assert ev_resp.status_code == 201
    ev_id = ev_resp.json()["id"]

    # 3. Submit inspection -> Coordinator + Inspection + Hazard + Risk agents execute
    sub_resp = client.post(f"/api/v1/inspections/{insp_id}/submit", headers=insp_h)
    assert sub_resp.status_code == 200
    orch = sub_resp.json()["orchestration"]
    assert len(orch["hazards_created"]) == 1
    hazard_id = orch["hazards_created"][0]

    # Verify honest CV behavior (either genuine ONNX confidence or None when fallback is used)
    hz_detail = client.get(f"/api/v1/hazards/{hazard_id}", headers=rev_h).json()["hazard"]
    assert hz_detail["finding_stage"] in ("potential_concern", "detected_object")
    if hz_detail["detection_model_name"] == "quality-and-human-observation-fallback":
        assert hz_detail["model_confidence"] is None
    else:
        assert 0.0 < float(hz_detail["model_confidence"]) <= 1.0
    assert hz_detail["risk_assessment"]["severity_level"] in ("high", "critical")

    # 4. Human Review confirms hazard -> CorrectiveActionAgent proposes action
    rev_resp = client.post(
        f"/api/v1/hazards/{hazard_id}/review",
        headers=rev_h,
        json={"decision": "confirmed", "review_notes": "Confirmed missing hard hat in Zone B Level 3."},
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["finding_stage"] == "confirmed_finding"

    actions = client.get(f"/api/v1/actions?site_id={site_id}", headers=mgr_h).json()
    assert len(actions) == 1
    action_id = actions[0]["id"]
    assert actions[0]["status"] == "proposed"

    # Cannot close before evidence + verification
    premature_close = client.post(
        f"/api/v1/actions/{action_id}/close",
        headers=mgr_h,
        json={"decision": "closure_approved", "closure_notes": "Skipping"},
    )
    assert premature_close.status_code == 400

    # 5. Assign to supervisor
    users = client.get("/api/v1/users?role=Supervisor", headers=mgr_h).json()
    sup_id = users[0]["id"]
    assign_resp = client.post(
        f"/api/v1/actions/{action_id}/assign",
        headers=mgr_h,
        json={"assigned_to_user_id": sup_id, "notes": "Immediate PPE issuance required."},
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["status"] == "assigned"

    # 6. Duplicate original photo as corrective evidence -> REJECTED by VerificationAgent
    dup_ver = client.post(
        f"/api/v1/actions/{action_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("reupload.png", orig_img, "image/png")},
        data={"supervisor_notes": "Re-uploading same photo."},
    )
    assert dup_ver.status_code == 200
    assert dup_ver.json()["verification_output"]["outcome"] == "REJECTED"

    # 7. Blurry photo -> INCONCLUSIVE by VerificationAgent
    blurry_img = _make_png_bytes(draw_box=True, blur=True)
    blur_ver = client.post(
        f"/api/v1/actions/{action_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("blurry.png", blurry_img, "image/png")},
        data={"supervisor_notes": "Hard hat provided."},
    )
    assert blur_ver.status_code == 200
    assert blur_ver.json()["verification_output"]["outcome"] == "INCONCLUSIVE"

    # 8. Valid crisp remediation photo -> VERIFIED by VerificationAgent (still awaiting human closure!)
    fixed_img = _make_png_bytes(color=(45, 95, 150), draw_box=True, blur=False)
    ok_ver = client.post(
        f"/api/v1/actions/{action_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("fixed_ppe.png", fixed_img, "image/png")},
        data={"supervisor_notes": "Worker issued compliant hard hat and zone signage verified."},
    )
    assert ok_ver.status_code == 200
    assert ok_ver.json()["verification_output"]["outcome"] == "VERIFIED"

    # 9. Supervisor CANNOT approve closure (RBAC 403)
    sup_close = client.post(
        f"/api/v1/actions/{action_id}/close",
        headers=sup_h,
        json={"decision": "closure_approved", "closure_notes": "Self-closing"},
    )
    assert sup_close.status_code == 403

    # 10. Safety Manager approves closure
    mgr_close = client.post(
        f"/api/v1/actions/{action_id}/close",
        headers=mgr_h,
        json={"decision": "closure_approved", "closure_notes": "Verified PPE compliance photo."},
    )
    assert mgr_close.status_code == 200
    assert mgr_close.json()["status"] == "closed_verified"

    # 11. PDF Reports & Analytics & Audit Trail
    for rtype in ("inspection", "corrective_action", "verification", "site_summary", "audit"):
        pdf_resp = client.post("/api/v1/reports/generate", headers=mgr_h, json={"report_type": rtype})
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")

    analytics = client.get("/api/v1/dashboard/analytics", headers=mgr_h).json()
    assert analytics["kpis"]["verified_closures"] >= 1
    assert analytics["data_provenance"]["has_synthetic_demo_data"] is True
