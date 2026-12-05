from datetime import datetime, timedelta, timezone
from io import BytesIO
from PIL import Image, ImageDraw, ImageFilter
import pytest
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import create_app
from app.models.workflow import CorrectiveAction
from app.risk.engine import calculate_risk
from tests.helpers import reset_test_database


@pytest.fixture(scope="module")
def client():
    reset_test_database()
    app = create_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "SiteGuard123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _img(color=(30, 80, 140), box=False, blur=False) -> bytes:
    im = Image.new("RGB", (640, 480), color)
    d = ImageDraw.Draw(im)
    for x in range(25, 620, 45):
        d.line([(x, 20), (x, 460)], fill=(220, 220, 220), width=2)
    d.rectangle([180, 120, 320, 380], fill=(180, 130, 90), outline=(255, 255, 255), width=3)
    if box:
        d.ellipse([215, 75, 285, 130], fill=(250, 210, 20), outline=(40, 40, 40), width=3)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(radius=8))
    b = BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


def test_acceptance_suite_1_through_20(client: TestClient):
    insp_h = _login(client, "inspector@siteguard.ai")
    rev_h = _login(client, "reviewer@siteguard.ai")
    mgr_h = _login(client, "manager@siteguard.ai")
    sup_h = _login(client, "supervisor@siteguard.ai")

    # Setup site & zone
    site = client.post(
        "/api/v1/sites",
        headers=mgr_h,
        json={"name": "Dubai Tower Acceptance Site", "code": "ACC-DXB", "location": "Dubai, UAE"},
    ).json()
    zone = client.post(
        f"/api/v1/sites/{site['id']}/zones",
        headers=mgr_h,
        json={"name": "Zone B, Level 3", "level_or_area": "Level 3", "risk_profile": "high"},
    ).json()

    # TEST 1: Valid inspection created & saved
    insp = client.post(
        "/api/v1/inspections",
        headers=insp_h,
        json={
            "site_id": site["id"],
            "zone_id": zone["id"],
            "inspection_type": "PPE Compliance",
            "summary_notes": "Worker observed without hard hat in Zone B Level 3.",
            "status": "draft",
        },
    )
    assert insp.status_code == 201
    insp_id = insp.json()["id"]

    # TEST 2 & 3: Photograph uploaded, retrieved securely, actual quality measurements returned
    orig_bytes = _img(box=False)
    ev = client.post(
        "/api/v1/evidence/upload",
        headers=insp_h,
        files={"file": ("zone_b.png", orig_bytes, "image/png")},
        data={"purpose": "inspection_original", "inspection_id": insp_id},
    )
    assert ev.status_code == 201
    ev_json = ev.json()
    assert ev_json["quality_metrics"]["width_px"] == 640
    assert ev_json["quality_metrics"]["laplacian_variance"] > 60
    dl = client.get(ev_json["file_url"], headers=insp_h)
    assert dl.status_code == 200

    # TEST 4 & 5: Submit inspection -> real ONNX PPE predictions OR honest fallback; uncertain observation not auto-confirmed
    sub = client.post(f"/api/v1/inspections/{insp_id}/submit", headers=insp_h).json()
    hz_id = sub["orchestration"]["hazards_created"][0]
    hz = client.get(f"/api/v1/hazards/{hz_id}", headers=rev_h).json()["hazard"]
    if hz["detection_model_name"] == "quality-and-human-observation-fallback":
        assert hz["model_confidence"] is None
    else:
        assert 0.0 < float(hz["model_confidence"]) <= 1.0
        assert hz["bounding_box"] is not None
    assert hz["finding_stage"] in ("potential_concern", "detected_object")
    assert hz["review_status"] == "pending_review"

    # TEST 6: Deterministic & reproducible risk
    r_a = calculate_risk(likelihood=4, consequence=4, exposure=1.5, existing_controls_factor=1.0)
    r_b = calculate_risk(likelihood=4, consequence=4, exposure=1.5, existing_controls_factor=1.0)
    assert r_a.final_score == r_b.final_score == 24.0

    # TEST 7: Confirmed hazard generates corrective action proposal
    client.post(f"/api/v1/hazards/{hz_id}/review", headers=rev_h, json={"decision": "confirmed", "review_notes": "Confirmed"})
    act = client.get(f"/api/v1/actions?site_id={site['id']}", headers=mgr_h).json()[0]
    assert act["status"] == "proposed"
    act_id = act["id"]

    # TEST 9 guard: Supervisor cannot start progress before manager assignment
    premature_prog = client.patch(
        f"/api/v1/actions/{act_id}/status",
        headers=sup_h,
        json={"status": "in_progress", "progress_note": "Trying before assignment"},
    )
    assert premature_prog.status_code == 400

    # TEST 8 & 9: Manager assigns supervisor; supervisor updates progress
    sup_id = client.get("/api/v1/users?role=Supervisor", headers=mgr_h).json()[0]["id"]
    assert client.post(f"/api/v1/actions/{act_id}/assign", headers=mgr_h, json={"assigned_to_user_id": sup_id}).status_code == 200
    assert (
        client.patch(
            f"/api/v1/actions/{act_id}/status",
            headers=sup_h,
            json={"status": "in_progress", "progress_note": "Issuing hard hat to worker"},
        ).status_code
        == 200
    )

    # TEST 10: Overdue action identification (force past due_date -> sweep)
    db = SessionLocal()
    try:
        a_row = db.query(CorrectiveAction).filter(CorrectiveAction.id == act_id).first()
        a_row.due_date = datetime.now(timezone.utc) - timedelta(hours=3)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/v1/actions/follow-up-sweep", headers=mgr_h).json()["overdue_flagged"] >= 1

    # TEST 11: Duplicate corrective evidence rejected
    dup = client.post(
        f"/api/v1/actions/{act_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("dup.png", orig_bytes, "image/png")},
        data={"supervisor_notes": "Hard hat issued."},
    ).json()
    assert dup["verification_output"]["outcome"] == "REJECTED"

    # TEST 12: Blurry / insufficient evidence returns INCONCLUSIVE
    inc = client.post(
        f"/api/v1/actions/{act_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("blur.png", _img(box=True, blur=True), "image/png")},
        data={"supervisor_notes": "Hard hat issued."},
    ).json()
    assert inc["verification_output"]["outcome"] == "INCONCLUSIVE"
    # Cannot close INCONCLUSIVE without explicit override
    assert (
        client.post(
            f"/api/v1/actions/{act_id}/close",
            headers=mgr_h,
            json={"decision": "closure_approved", "closure_notes": "Trying without override"},
        ).status_code
        == 400
    )

    # TEST 13: Hazard-specific verification (electrical_safety requires isolation/repair attestation)
    elec_hz = client.post(
        "/api/v1/hazards/manual",
        headers=insp_h,
        json={
            "inspection_id": insp_id,
            "category": "electrical_safety",
            "title": "Damaged 3-phase cable",
            "observation_description": "Exposed insulation near Zone B generator.",
        },
    ).json()
    client.post(f"/api/v1/hazards/{elec_hz['id']}/review", headers=rev_h, json={"decision": "confirmed", "review_notes": "Confirmed"})
    elec_act = [a for a in client.get(f"/api/v1/actions?site_id={site['id']}", headers=mgr_h).json() if a["hazard_id"] == elec_hz["id"]][0]
    client.post(f"/api/v1/actions/{elec_act['id']}/assign", headers=mgr_h, json={"assigned_to_user_id": sup_id})

    # Photo with generic note ("Done fixing") fails electrical hazard-specific check -> INCONCLUSIVE!
    elec_missing = client.post(
        f"/api/v1/actions/{elec_act['id']}/submit-evidence",
        headers=sup_h,
        files={"file": ("cable_1.png", _img(color=(50, 90, 120), box=True), "image/png")},
        data={"supervisor_notes": "Done fixing the area now."},
    ).json()
    assert elec_missing["verification_output"]["outcome"] == "INCONCLUSIVE"

    # Photo with qualified electrician isolation/repair record -> VERIFIED!
    elec_ok = client.post(
        f"/api/v1/actions/{elec_act['id']}/submit-evidence",
        headers=sup_h,
        files={"file": ("cable_2.png", _img(color=(60, 110, 130), box=True), "image/png")},
        data={"supervisor_notes": "Damaged cable isolated via LOTO and replaced by qualified electrician; insulation tested."},
    ).json()
    assert elec_ok["verification_output"]["outcome"] == "VERIFIED"

    # TEST 14 & 15: Agent cannot auto-close; Supervisor/Inspector role barriers enforced
    assert client.get(f"/api/v1/actions/{elec_act['id']}", headers=mgr_h).json()["action"]["status"] == "awaiting_verification"
    assert (
        client.post(
            f"/api/v1/actions/{elec_act['id']}/submit-evidence",
            headers=insp_h,
            files={"file": ("insp.png", _img(box=True), "image/png")},
            data={"supervisor_notes": "Inspector trying supervisor proof"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/actions/{elec_act['id']}/close",
            headers=sup_h,
            json={"decision": "closure_approved", "closure_notes": "Supervisor self-closing"},
        ).status_code
        == 403
    )

    # Manager closes verified actions
    valid_ppe = client.post(
        f"/api/v1/actions/{act_id}/submit-evidence",
        headers=sup_h,
        files={"file": ("ppe_fixed.png", _img(color=(45, 95, 145), box=True), "image/png")},
        data={"supervisor_notes": "Worker issued EN397 compliant hard hat and safety vest verified."},
    ).json()
    assert valid_ppe["verification_output"]["outcome"] == "VERIFIED"
    assert (
        client.post(
            f"/api/v1/actions/{act_id}/close",
            headers=mgr_h,
            json={"decision": "closure_approved", "closure_notes": "Verified PPE closure."},
        ).status_code
        == 200
    )

    # TEST 16, 17, 18, 19, 20: Audit trail, PDFs with DB data, Analytics + Societal Indicators, Agent Execution duration
    audits = client.get("/api/v1/audit-events", headers=mgr_h).json()
    assert len(audits) >= 5
    pdf = client.post("/api/v1/reports/generate", headers=mgr_h, json={"report_type": "audit"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")

    dash = client.get("/api/v1/dashboard/analytics", headers=mgr_h).json()
    assert dash["kpis"]["verified_closures"] >= 1
    assert "societal_impact_indicators" in dash
    assert dash["societal_impact_indicators"]["hazard_to_owner_assignment_rate_pct"] > 0
    assert "overdue_action_rate_pct" in dash["societal_impact_indicators"]

    execs = client.get("/api/v1/agents/executions", headers=mgr_h).json()
    assert any(e.get("duration_ms") is not None for e in execs)
    metrics = client.get("/api/v1/agents/metrics", headers=mgr_h).json()
    assert metrics["total_executions"] >= 1
    assert metrics["tool_success_rate_pct"] > 0
