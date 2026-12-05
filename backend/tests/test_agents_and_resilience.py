from datetime import datetime, timedelta, timezone
from io import BytesIO
import docx
import pymupdf
import numpy as np
from PIL import Image, ImageDraw
import pytest
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import create_app
from app.models.governance import AgentExecution
from app.models.workflow import CorrectiveAction
from tests.helpers import reset_test_database


@pytest.fixture(scope="module")
def client():
    reset_test_database()
    app = create_app()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "SiteGuard123!"})
    assert r.status_code == 200
    return r.json()["access_token"]


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    return doc.tobytes()


def _make_docx_bytes(text: str) -> bytes:
    d = docx.Document()
    d.add_paragraph(text)
    buf = BytesIO()
    d.save(buf)
    return buf.getvalue()


def _make_noise_image_bytes(seed: int, mode: str = "scene_a") -> bytes:
    rng = np.random.default_rng(seed)
    if mode == "scene_a":
        arr = np.full((360, 480, 3), [25, 60, 120], dtype=np.uint8)
        img = Image.fromarray(arr)
        draw = ImageDraw.Draw(img)
        draw.rectangle([40, 40, 220, 300], fill=(200, 180, 140))
    else:
        # Completely unrelated high-contrast random color pattern
        arr = rng.integers(140, 255, size=(360, 480, 3), dtype=np.uint8)
        img = Image.fromarray(arr)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_document_extraction_and_idempotency(client: TestClient):
    mgr_h = {"Authorization": f"Bearer {_login(client, 'manager@siteguard.ai')}"}
    insp_h = {"Authorization": f"Bearer {_login(client, 'inspector@siteguard.ai')}"}

    site_id = client.post(
        "/api/v1/sites",
        headers=mgr_h,
        json={"name": "Resilience Site", "code": "RES-01", "location": "Dubai"},
    ).json()["id"]

    insp_id = client.post(
        "/api/v1/inspections",
        headers=insp_h,
        json={"site_id": site_id, "inspection_type": "Scaffolding", "summary_notes": "Scaffolding audit"},
    ).json()["id"]

    pdf_up = client.post(
        "/api/v1/evidence/upload",
        headers=insp_h,
        files={"file": ("scaffold_notes.pdf", _make_pdf_bytes("Guardrail missing on Level 4 scaffolding"), "application/pdf")},
        data={"purpose": "inspection_document", "inspection_id": insp_id},
    )
    assert pdf_up.status_code == 201
    assert pdf_up.json()["quality_metrics"]["document_chars_extracted"] > 10

    docx_up = client.post(
        "/api/v1/evidence/upload",
        headers=insp_h,
        files={
            "file": (
                "checklist.docx",
                _make_docx_bytes("Toe board unsecured near stairwell opening."),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"purpose": "inspection_document", "inspection_id": insp_id},
    )
    assert docx_up.status_code == 201

    # Submit twice -> idempotency returns same coordinator execution & does not duplicate hazard
    s1 = client.post(f"/api/v1/inspections/{insp_id}/submit", headers=insp_h).json()["orchestration"]
    s2 = client.post(f"/api/v1/inspections/{insp_id}/submit", headers=insp_h).json()["orchestration"]
    assert s1["coordinator_execution_id"] == s2["coordinator_execution_id"]
    assert s2.get("reused") is True


def test_repeat_hazard_and_overdue_sweep_and_agent_retry(client: TestClient):
    mgr_h = {"Authorization": f"Bearer {_login(client, 'manager@siteguard.ai')}"}
    insp_h = {"Authorization": f"Bearer {_login(client, 'inspector@siteguard.ai')}"}
    rev_h = {"Authorization": f"Bearer {_login(client, 'reviewer@siteguard.ai')}"}

    site_id = client.post(
        "/api/v1/sites",
        headers=mgr_h,
        json={"name": "Repeat Check Site", "code": "REP-02", "location": "Abu Dhabi"},
    ).json()["id"]

    insp_id = client.post(
        "/api/v1/inspections",
        headers=insp_h,
        json={"site_id": site_id, "inspection_type": "PPE Compliance", "status": "draft"},
    ).json()["id"]

    h1 = client.post(
        "/api/v1/hazards/manual",
        headers=insp_h,
        json={
            "inspection_id": insp_id,
            "category": "missing_hard_hat",
            "title": "First hard hat concern",
            "observation_description": "Worker without hard hat at Gate 1.",
        },
    ).json()
    h2 = client.post(
        "/api/v1/hazards/manual",
        headers=insp_h,
        json={
            "inspection_id": insp_id,
            "category": "missing_hard_hat",
            "title": "Second hard hat concern",
            "observation_description": "Another worker without hard hat at Gate 1.",
        },
    ).json()
    assert h1["is_repeat_hazard"] is False
    assert h2["is_repeat_hazard"] is True
    assert h2["repeat_count"] == 2

    # Confirm h1 and assign action, then force past due_date to verify overdue sweep
    client.post(f"/api/v1/hazards/{h1['id']}/review", headers=rev_h, json={"decision": "confirmed", "review_notes": "Confirmed"})
    act = client.get(f"/api/v1/actions?site_id={site_id}", headers=mgr_h).json()[0]
    sup_id = client.get("/api/v1/users?role=Supervisor", headers=mgr_h).json()[0]["id"]
    client.post(f"/api/v1/actions/{act['id']}/assign", headers=mgr_h, json={"assigned_to_user_id": sup_id})

    db = SessionLocal()
    try:
        db_act = db.query(CorrectiveAction).filter(CorrectiveAction.id == act["id"]).first()
        db_act.due_date = datetime.now(timezone.utc) - timedelta(hours=5)
        # Also test failed execution recovery
        failed_ex = AgentExecution(
            workflow_id="wf-retry-test",
            agent_name="CorrectiveActionAgent",
            trigger_type="propose_corrective_action",
            target_entity_type="hazard",
            target_entity_id=h1["id"],
            status="failed",
            error_message="Simulated outage",
        )
        db.add(failed_ex)
        db.commit()
        failed_id = failed_ex.id
    finally:
        db.close()

    sweep = client.post("/api/v1/actions/follow-up-sweep", headers=mgr_h).json()
    assert sweep["overdue_flagged"] >= 1

    retry_res = client.post(f"/api/v1/agents/executions/{failed_id}/retry", headers=mgr_h)
    assert retry_res.status_code == 200
