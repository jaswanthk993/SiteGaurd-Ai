"""
SiteGuard AI — Synthetic Demonstration Environment Seed Script
Generates license-free synthetic construction safety images via Pillow and
populates the Dubai Tower Construction Project scenarios (clearly marked is_synthetic_demo=True).
"""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from app.api.v1.evidence import store_evidence_bytes  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models.auth import User  # noqa: E402
from app.models.operations import Hazard, Inspection, InspectionObservation  # noqa: E402
from app.models.sites import ConstructionSite, ConstructionZone, Contractor  # noqa: E402
from app.models.workflow import ActionAssignment, CorrectiveAction, FollowUpEvent  # noqa: E402
from app.orchestration.engine import ORCHESTRATOR  # noqa: E402
from app.services.audit_service import record_audit_event  # noqa: E402
from app.services.bootstrap_service import bootstrap_rbac_and_defaults  # noqa: E402


def make_synthetic_scene(
    *,
    label: str,
    worker_count: int = 1,
    has_hardhat: bool = False,
    has_vest: bool = True,
    occluded: bool = False,
    blurry: bool = False,
    scaffold_bar: bool = False,
    remediated: bool = False,
) -> bytes:
    w, h = (320, 220) if blurry else (800, 560)
    bg = (212, 222, 232) if not remediated else (204, 226, 214)
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    # Structural beams & floor grid for realistic edge density
    draw.rectangle([0, int(h * 0.78), w, h], fill=(120, 125, 132))
    for x in range(40, w, 90):
        draw.line([(x, 0), (x, int(h * 0.78))], fill=(170, 180, 192), width=3)
    draw.rectangle([int(w * 0.04), int(h * 0.05), int(w * 0.45), int(h * 0.14)], fill=(15, 41, 66))
    draw.text((int(w * 0.06), int(h * 0.075)), f"SYNTHETIC DEMO | {label}", fill=(255, 255, 255))

    if scaffold_bar:
        draw.rectangle([int(w * 0.1), int(h * 0.48), int(w * 0.9), int(h * 0.52)], fill=(235, 140, 20), outline=(40, 40, 40), width=2)

    spacing = w // (worker_count + 1)
    for idx in range(worker_count):
        cx = spacing * (idx + 1)
        cy = int(h * 0.56)
        # Body
        vest_color = (245, 195, 20) if (has_vest or remediated) else (75, 95, 120)
        draw.rectangle([cx - 32, cy - 45, cx + 32, cy + 75], fill=vest_color, outline=(30, 30, 30), width=3)
        # Head
        draw.ellipse([cx - 20, cy - 92, cx + 20, cy - 52], fill=(215, 170, 135), outline=(40, 40, 40), width=2)
        if has_hardhat or remediated:
            draw.chord([cx - 24, cy - 104, cx + 24, cy - 68], start=180, end=360, fill=(250, 205, 15), outline=(30, 30, 30), width=3)
            draw.rectangle([cx - 27, cy - 86, cx + 27, cy - 80], fill=(250, 205, 15), outline=(30, 30, 30), width=2)

    if occluded:
        draw.rectangle([int(w * 0.38), int(h * 0.25), int(w * 0.62), int(h * 0.78)], fill=(90, 95, 105), outline=(40, 40, 40), width=3)
        draw.text((int(w * 0.40), int(h * 0.50)), "PARTIAL OCCLUSION", fill=(255, 255, 255))

    if remediated:
        draw.rectangle([int(w * 0.58), int(h * 0.05), int(w * 0.96), int(h * 0.14)], fill=(22, 101, 52))
        draw.text((int(w * 0.60), int(h * 0.075)), "REMEDIATION VERIFIED SCENE", fill=(255, 255, 255))

    if blurry:
        img = img.filter(ImageFilter.GaussianBlur(radius=7))

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def seed_demo_data() -> None:
    init_db()
    db = SessionLocal()
    try:
        bootstrap_rbac_and_defaults(db)
        existing = db.query(ConstructionSite).filter(ConstructionSite.code == "DXB-TWR-01").first()
        if existing:
            print("Demo dataset already seeded (DXB-TWR-01 exists). Skipping.")
            return

        mgr = db.query(User).filter(User.email == "manager@siteguard.ai").first()
        insp_user = db.query(User).filter(User.email == "inspector@siteguard.ai").first()
        rev = db.query(User).filter(User.email == "reviewer@siteguard.ai").first()
        sup = db.query(User).filter(User.email == "supervisor@siteguard.ai").first()
        now = datetime.now(timezone.utc)

        # Primary Competition Site
        site1 = ConstructionSite(
            name="Dubai Tower Construction Project",
            code="DXB-TWR-01",
            location="Dubai, United Arab Emirates",
            country="United Arab Emirates",
            description="High-rise commercial core & podium build — Synthetic competition demonstration project.",
            status="active",
            is_synthetic_demo=True,
            created_by=mgr.id,
        )
        site2 = ConstructionSite(
            name="Marina Infrastructure Bridge Package",
            code="DXB-MRN-02",
            location="Dubai Marina, United Arab Emirates",
            country="United Arab Emirates",
            description="Elevated viaduct & marine piling — Synthetic secondary demonstration site.",
            status="active",
            is_synthetic_demo=True,
            created_by=mgr.id,
        )
        db.add_all([site1, site2])
        db.flush()

        z_b3 = ConstructionZone(
            site_id=site1.id,
            name="Zone B, Level 3",
            level_or_area="Level 3 — Slab & Core",
            ppe_required="Hard hat, High-vis vest, Safety boots, Eye protection",
            risk_profile="high",
            supervisor_id=sup.id,
        )
        z_a1 = ConstructionZone(
            site_id=site1.id,
            name="Zone A, Ground Perimeter",
            level_or_area="Ground Logistics Gate",
            ppe_required="Hard hat, High-vis vest, Safety boots",
            risk_profile="moderate",
            supervisor_id=sup.id,
        )
        z_m1 = ConstructionZone(
            site_id=site2.id,
            name="Pier 4 Scaffolding Deck",
            level_or_area="Elevated Span 4",
            ppe_required="Hard hat, Harness, Lanyard, High-vis vest",
            risk_profile="high",
            supervisor_id=sup.id,
        )
        db.add_all([z_b3, z_a1, z_m1])
        db.add_all(
            [
                Contractor(
                    site_id=site1.id,
                    company_name="Al Noor Structural Contracting LLC (Demo)",
                    trade_specialty="Reinforced Concrete & Formwork",
                    contact_name="Faisal Al Suwaidi",
                    contact_phone="+971-50-000-0101",
                    contact_email="faisal.demo@example.com",
                ),
                Contractor(
                    site_id=site2.id,
                    company_name="Gulf Span Access & Scaffolding (Demo)",
                    trade_specialty="Scaffolding & Edge Protection",
                    contact_name="Saeed Al Mazrouei",
                    contact_phone="+971-50-000-0202",
                    contact_email="saeed.demo@example.com",
                ),
            ]
        )
        db.flush()

        # SCENARIO 1 (Primary): Worker without hard hat in Zone B, Level 3 -> Full Closed-Verified Lifecycle!
        insp1 = Inspection(
            reference_code="INSP-DXB-001",
            site_id=site1.id,
            zone_id=z_b3.id,
            inspector_id=insp_user.id,
            inspection_type="PPE Compliance",
            status="submitted",
            inspected_at=now - timedelta(days=3),
            summary_notes="Worker observed without a hard hat near rebar staging in Zone B, Level 3 designated PPE area.",
            is_synthetic_demo=True,
        )
        db.add(insp1)
        db.flush()
        db.add(
            InspectionObservation(
                inspection_id=insp1.id,
                author_id=insp_user.id,
                category="PPE Compliance",
                observation_text="Worker without hard hat in active Zone B, Level 3 PPE zone.",
                location_detail="Grid C4-C6",
            )
        )
        ev1 = store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="ZONE B L3 - NO HARD HAT", has_hardhat=False, has_vest=True),
            original_filename="demo_zone_b_no_hardhat.png",
            uploaded_by=insp_user.id,
            purpose="inspection_original",
            inspection_id=insp1.id,
            provenance_notes="Synthetic demonstration image: worker without hard hat.",
        )
        db.commit()
        orch1 = ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp1.id, idempotency_key="demo-insp-1")
        hz1_id = orch1["hazards_created"][0]

        # Human Review confirms -> Action proposed -> Assigned -> Duplicate rejected -> Valid verified -> Closed!
        hz1 = db.query(Hazard).filter(Hazard.id == hz1_id).first()
        hz1.review_status = "confirmed"
        hz1.finding_stage = "confirmed_finding"
        hz1.human_verification_status = "approved"
        hz1.reviewed_by = rev.id
        hz1.reviewed_at = now - timedelta(days=2, hours=20)
        hz1.review_notes = "Confirmed missing hard hat in mandatory PPE zone."
        db.commit()

        act_exec = ORCHESTRATOR.run_action_proposal(db, hazard_id=hz1.id, idempotency_key="demo-act-1")
        act1_id = act_exec.output_payload_json["action_id"]
        act1 = db.query(CorrectiveAction).filter(CorrectiveAction.id == act1_id).first()
        act1.status = "assigned"
        act1.approved_by = mgr.id
        act1.approved_at = now - timedelta(days=2, hours=18)
        db.add(
            ActionAssignment(
                action_id=act1.id,
                assigned_to_user_id=sup.id,
                assigned_by_user_id=mgr.id,
                is_active=True,
                notes="Issue compliant EN397 hard hat and conduct toolbox briefing.",
            )
        )
        db.commit()

        # First attempt: duplicate/irrelevant re-upload -> REJECTED
        dup_ev = store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="ZONE B L3 - NO HARD HAT", has_hardhat=False, has_vest=True),
            original_filename="demo_duplicate_reupload.png",
            uploaded_by=sup.id,
            purpose="corrective_proof",
            hazard_id=hz1.id,
            corrective_action_id=act1.id,
        )
        db.commit()
        ORCHESTRATOR.run_verification(
            db,
            action_id=act1.id,
            corrective_evidence_id=dup_ev.id,
            supervisor_notes="Initial re-upload check.",
        )

        # Second attempt: valid remediation photo -> VERIFIED -> Safety Manager closes
        ok_ev = store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="ZONE B L3 - REMEDIATED", has_hardhat=True, has_vest=True, remediated=True),
            original_filename="demo_zone_b_remediated_hardhat.png",
            uploaded_by=sup.id,
            purpose="corrective_proof",
            hazard_id=hz1.id,
            corrective_action_id=act1.id,
        )
        db.commit()
        ver_ok = ORCHESTRATOR.run_verification(
            db,
            action_id=act1.id,
            corrective_evidence_id=ok_ev.id,
            supervisor_notes="Worker fitted with compliant yellow hard hat and Zone B PPE briefing completed.",
        )
        from app.models.workflow import VerificationRecord

        vr = db.query(VerificationRecord).filter(VerificationRecord.id == ver_ok.output_payload_json["verification_record_id"]).first()
        vr.reviewer_id = mgr.id
        vr.reviewer_decision = "closure_approved"
        vr.reviewer_comments = "Verified before/after PPE remediation; approved for closure."
        vr.decided_at = now - timedelta(days=1)
        act1.status = "closed_verified"
        act1.closed_by = mgr.id
        act1.closed_at = now - timedelta(days=1)
        act1.closure_notes = "Closed after verified remediation evidence."
        db.commit()

        # SCENARIO 2: Repeat unresolved hazard + Overdue Corrective Action
        insp2 = Inspection(
            reference_code="INSP-DXB-002",
            site_id=site1.id,
            zone_id=z_b3.id,
            inspector_id=insp_user.id,
            inspection_type="PPE Compliance",
            status="submitted",
            inspected_at=now - timedelta(days=2),
            summary_notes="Repeat observation: worker without hard hat near East hoist landing in Zone B, Level 3.",
            is_synthetic_demo=True,
        )
        db.add(insp2)
        db.flush()
        store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="REPEAT NO HARD HAT", worker_count=2, has_hardhat=False),
            original_filename="demo_repeat_no_hardhat_multi.png",
            uploaded_by=insp_user.id,
            purpose="inspection_original",
            inspection_id=insp2.id,
        )
        db.commit()
        orch2 = ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp2.id, idempotency_key="demo-insp-2")
        hz2 = db.query(Hazard).filter(Hazard.id == orch2["hazards_created"][0]).first()
        hz2.review_status = "confirmed"
        hz2.finding_stage = "confirmed_finding"
        hz2.human_verification_status = "approved"
        hz2.reviewed_by = rev.id
        hz2.reviewed_at = now - timedelta(days=1, hours=20)
        db.commit()
        act2_exec = ORCHESTRATOR.run_action_proposal(db, hazard_id=hz2.id, idempotency_key="demo-act-2")
        act2 = db.query(CorrectiveAction).filter(CorrectiveAction.id == act2_exec.output_payload_json["action_id"]).first()
        act2.status = "overdue"
        act2.due_date = now - timedelta(hours=14)
        act2.approved_by = mgr.id
        act2.approved_at = now - timedelta(days=1, hours=18)
        db.add(ActionAssignment(action_id=act2.id, assigned_to_user_id=sup.id, assigned_by_user_id=mgr.id, is_active=True, notes="Overdue repeat PPE intervention."))
        db.add(FollowUpEvent(action_id=act2.id, event_type="overdue_alert", message="Action exceeded 24h SLA; escalated to Safety Manager.", triggered_by="agent"))
        db.commit()

        # SCENARIO 3: Partially obscured PPE + Low quality blurry image awaiting Human Review!
        insp3 = Inspection(
            reference_code="INSP-DXB-003",
            site_id=site1.id,
            zone_id=z_a1.id,
            inspector_id=insp_user.id,
            inspection_type="Housekeeping",
            status="submitted",
            inspected_at=now - timedelta(hours=10),
            summary_notes="Partially obscured worker behind material pallet; low-light/blurry capture requires human clarification.",
            is_synthetic_demo=True,
        )
        db.add(insp3)
        db.flush()
        store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="BLURRY OCCLUDED", occluded=True, blurry=True),
            original_filename="demo_low_quality_occluded.png",
            uploaded_by=insp_user.id,
            purpose="inspection_original",
            inspection_id=insp3.id,
        )
        db.commit()
        ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp3.id, idempotency_key="demo-insp-3")

        # SCENARIO 4: Scaffolding & Fall Protection at Marina site (awaiting supervisor evidence / verification)
        insp4 = Inspection(
            reference_code="INSP-MRN-004",
            site_id=site2.id,
            zone_id=z_m1.id,
            inspector_id=insp_user.id,
            inspection_type="Scaffolding",
            status="submitted",
            inspected_at=now - timedelta(hours=6),
            summary_notes="Scaffolding mid-rail gap observed at Pier 4 elevated deck.",
            is_synthetic_demo=True,
        )
        db.add(insp4)
        db.flush()
        store_evidence_bytes(
            db,
            raw_bytes=make_synthetic_scene(label="PIER 4 SCAFFOLDING", worker_count=2, has_hardhat=True, scaffold_bar=True),
            original_filename="demo_marina_scaffolding_workers.png",
            uploaded_by=insp_user.id,
            purpose="inspection_original",
            inspection_id=insp4.id,
        )
        db.commit()
        orch4 = ORCHESTRATOR.run_inspection_pipeline(db, inspection_id=insp4.id, idempotency_key="demo-insp-4")
        hz4 = db.query(Hazard).filter(Hazard.id == orch4["hazards_created"][0]).first()
        hz4.review_status = "confirmed"
        hz4.finding_stage = "confirmed_finding"
        hz4.human_verification_status = "approved"
        hz4.reviewed_by = rev.id
        hz4.reviewed_at = now - timedelta(hours=4)
        db.commit()
        act4_exec = ORCHESTRATOR.run_action_proposal(db, hazard_id=hz4.id, idempotency_key="demo-act-4")
        act4 = db.query(CorrectiveAction).filter(CorrectiveAction.id == act4_exec.output_payload_json["action_id"]).first()
        act4.status = "in_progress"
        act4.approved_by = mgr.id
        act4.approved_at = now - timedelta(hours=3)
        db.add(ActionAssignment(action_id=act4.id, assigned_to_user_id=sup.id, assigned_by_user_id=mgr.id, is_active=True, notes="Install mid-rail and toe-board before deck access resumes."))
        db.commit()

        record_audit_event(
            db,
            actor_user_id=mgr.id,
            event_type="demo_seed_completed",
            entity_type="system",
            entity_id="seed-demo",
            action="seed",
            new_state={"sites": 2, "inspections": 4},
        )
        db.commit()
        print("Successfully seeded SiteGuard AI Dubai Tower synthetic demonstration dataset.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_data()
