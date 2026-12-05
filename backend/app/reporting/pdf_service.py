from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List
import uuid
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.models.governance import AgentExecution, AuditEvent
from app.models.operations import EvidenceFile, Hazard, Inspection, RiskAssessment
from app.models.sites import ConstructionSite, ConstructionZone
from app.models.workflow import ActionAssignment, CorrectiveAction, FollowUpEvent, VerificationRecord


NAVY = colors.HexColor("#0F2942")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle("SGTitle", parent=base["Heading1"], textColor=NAVY, fontSize=18, spaceAfter=6)
    h2 = ParagraphStyle("SGH2", parent=base["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("SGBody", parent=base["BodyText"], fontSize=9.5, leading=13)
    muted = ParagraphStyle("SGMuted", parent=base["BodyText"], fontSize=8.5, textColor=SLATE, leading=11)
    return {"title": title, "h2": h2, "body": body, "muted": muted}


def _styled_table(rows: List[List[Any]], col_widths=None) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def _build_pdf_bytes(title: str, subtitle: str, elements_fn) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm
    )
    st = _styles()
    story: List[Any] = [
        Paragraph(f"SiteGuard AI — {title}", st["title"]),
        Paragraph(subtitle, st["muted"]),
        Paragraph(
            "Decision-Support Notice: Reports reflect recorded database evidence and human approvals. "
            "AI outputs are decision-support only and do not independently certify site safety.",
            st["muted"],
        ),
        Spacer(1, 8),
    ]
    elements_fn(story, st)
    doc.build(story)
    return buf.getvalue()


class ReportingService:
    REPORT_TYPES = ["inspection", "corrective_action", "verification", "site_summary", "audit"]

    def generate_pdf(self, db: Session, *, report_type: str, target_id: str | None = None) -> tuple[str, bytes]:
        if report_type not in self.REPORT_TYPES:
            raise ValueError(f"Unsupported report type: {report_type}")

        if report_type == "inspection":
            pdf_bytes = self._inspection_report(db, target_id)
        elif report_type == "corrective_action":
            pdf_bytes = self._corrective_action_report(db, target_id)
        elif report_type == "verification":
            pdf_bytes = self._verification_report(db, target_id)
        elif report_type == "site_summary":
            pdf_bytes = self._site_summary_report(db, target_id)
        else:
            pdf_bytes = self._audit_report(db, target_id)

        filename = f"siteguard_{report_type}_{uuid.uuid4().hex[:8]}.pdf"
        out_path: Path = get_settings().reports_dir / filename
        out_path.write_bytes(pdf_bytes)
        return filename, pdf_bytes

    def _inspection_report(self, db: Session, inspection_id: str | None) -> bytes:
        insp = (
            db.query(Inspection).filter(Inspection.id == inspection_id).first()
            if inspection_id
            else db.query(Inspection).order_by(Inspection.created_at.desc()).first()
        )
        if not insp:
            raise ValueError("Inspection record not found")
        site = db.query(ConstructionSite).filter(ConstructionSite.id == insp.site_id).first()
        zone = db.query(ConstructionZone).filter(ConstructionZone.id == insp.zone_id).first() if insp.zone_id else None
        inspector = db.query(User).filter(User.id == insp.inspector_id).first()
        hazards = db.query(Hazard).filter(Hazard.inspection_id == insp.id).all()
        evidences = db.query(EvidenceFile).filter(EvidenceFile.inspection_id == insp.id).all()

        def build(story, st):
            meta_rows = [
                ["Field", "Value"],
                ["Reference Code", insp.reference_code],
                ["Site / Zone", f"{site.name if site else 'N/A'} / {zone.name if zone else 'General'}"],
                ["Inspection Type", insp.inspection_type],
                ["Inspector", inspector.full_name if inspector else insp.inspector_id],
                ["Status", insp.status.upper()],
                ["Inspected At (UTC)", insp.inspected_at.isoformat()],
                ["Synthetic Demo Record", "Yes (Demonstration Data)" if insp.is_synthetic_demo else "No"],
            ]
            story.append(_styled_table(meta_rows, [45 * mm, 130 * mm]))
            story.append(Spacer(1, 8))
            story.append(Paragraph("Inspector Summary Notes", st["h2"]))
            story.append(Paragraph(insp.summary_notes or "No summary notes recorded.", st["body"]))

            story.append(Paragraph(f"Evidence References ({len(evidences)})", st["h2"]))
            if evidences:
                ev_rows = [["Code", "Filename", "MIME", "SHA-256 (prefix)", "Quality"]] + [
                    [
                        e.evidence_code,
                        e.original_filename,
                        e.mime_type,
                        e.sha256_hash[:16],
                        str(e.quality_metrics_json.get("quality_grade", "n/a")),
                    ]
                    for e in evidences
                ]
                story.append(_styled_table(ev_rows, [28 * mm, 55 * mm, 32 * mm, 35 * mm, 25 * mm]))
            else:
                story.append(Paragraph("No evidence files attached.", st["body"]))

            story.append(Paragraph(f"Findings & Risk Assessments ({len(hazards)})", st["h2"]))
            if hazards:
                hz_rows = [["Code", "Category", "Stage / Review", "Risk Score", "Model"]]
                for h in hazards:
                    ra: RiskAssessment | None = h.risk_assessment
                    score_txt = f"{ra.final_score} ({ra.severity_level.upper()})" if ra else "Pending"
                    hz_rows.append(
                        [h.hazard_code, h.category, f"{h.finding_stage} / {h.review_status}", score_txt, h.detection_model_name]
                    )
                story.append(_styled_table(hz_rows, [28 * mm, 35 * mm, 45 * mm, 32 * mm, 35 * mm]))
            else:
                story.append(Paragraph("No hazards recorded for this inspection.", st["body"]))

        return _build_pdf_bytes("Inspection Report", f"Inspection {insp.reference_code}", build)

    def _corrective_action_report(self, db: Session, action_id: str | None) -> bytes:
        action = (
            db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
            if action_id
            else db.query(CorrectiveAction).order_by(CorrectiveAction.created_at.desc()).first()
        )
        if not action:
            raise ValueError("Corrective action record not found")
        hazard = db.query(Hazard).filter(Hazard.id == action.hazard_id).first()
        assignment = (
            db.query(ActionAssignment)
            .filter(ActionAssignment.action_id == action.id, ActionAssignment.is_active.is_(True))
            .first()
        )
        assignee = db.query(User).filter(User.id == assignment.assigned_to_user_id).first() if assignment else None
        followups = db.query(FollowUpEvent).filter(FollowUpEvent.action_id == action.id).order_by(FollowUpEvent.created_at).all()

        def build(story, st):
            rows = [
                ["Attribute", "Detail"],
                ["Action Code", action.action_code],
                ["Linked Hazard", f"{hazard.hazard_code}: {hazard.title}" if hazard else action.hazard_id],
                ["Title", action.title],
                ["Priority / Status", f"{action.priority.upper()} / {action.status.upper()}"],
                ["Assigned Supervisor", assignee.full_name if assignee else f"Unassigned ({action.responsible_role})"],
                ["Due Date (UTC)", action.due_date.isoformat()],
                ["Required Evidence", action.required_evidence_description],
                ["Escalation Policy", action.escalation_conditions],
            ]
            story.append(_styled_table(rows, [45 * mm, 130 * mm]))
            story.append(Paragraph("Action Plan Description", st["h2"]))
            story.append(Paragraph(action.description, st["body"]))
            story.append(Paragraph(f"Follow-Up & Escalation History ({len(followups)})", st["h2"]))
            if followups:
                f_rows = [["Timestamp (UTC)", "Type", "Triggered By", "Message"]] + [
                    [f.created_at.strftime("%Y-%m-%d %H:%M"), f.event_type, f.triggered_by, f.message]
                    for f in followups
                ]
                story.append(_styled_table(f_rows, [32 * mm, 28 * mm, 25 * mm, 90 * mm]))
            else:
                story.append(Paragraph("No follow-up events recorded.", st["body"]))

        return _build_pdf_bytes("Corrective Action Report", f"Action {action.action_code}", build)

    def _verification_report(self, db: Session, action_id: str | None) -> bytes:
        vr = (
            db.query(VerificationRecord).filter(VerificationRecord.action_id == action_id).order_by(VerificationRecord.created_at.desc()).first()
            if action_id
            else db.query(VerificationRecord).order_by(VerificationRecord.created_at.desc()).first()
        )
        if not vr:
            raise ValueError("Verification record not found")
        action = db.query(CorrectiveAction).filter(CorrectiveAction.id == vr.action_id).first()
        orig = db.query(EvidenceFile).filter(EvidenceFile.id == vr.original_evidence_id).first() if vr.original_evidence_id else None
        corr = db.query(EvidenceFile).filter(EvidenceFile.id == vr.corrective_evidence_id).first()
        reviewer = db.query(User).filter(User.id == vr.reviewer_id).first() if vr.reviewer_id else None

        def build(story, st):
            rows = [
                ["Field", "Value"],
                ["Corrective Action", f"{action.action_code} — {action.title}" if action else vr.action_id],
                ["Verification Outcome", vr.outcome],
                ["Original Evidence", f"{orig.evidence_code} ({orig.original_filename})" if orig else "None"],
                ["Corrective Evidence", f"{corr.evidence_code} ({corr.original_filename})" if corr else vr.corrective_evidence_id],
                ["Human Closure Decision", vr.reviewer_decision.upper()],
                ["Authorizing Officer", reviewer.full_name if reviewer else "Pending Human Decision"],
                ["Decision Timestamp", vr.decided_at.isoformat() if vr.decided_at else "Pending"],
            ]
            story.append(_styled_table(rows, [48 * mm, 127 * mm]))
            story.append(Paragraph("Verification Explanation", st["h2"]))
            story.append(Paragraph(vr.explanation, st["body"]))
            story.append(Paragraph("Reviewer Comments", st["h2"]))
            story.append(Paragraph(vr.reviewer_comments or "No human closure comments recorded yet.", st["body"]))
            story.append(Paragraph("Comparison Telemetry", st["h2"]))
            m_rows = [["Metric", "Measured Value"]] + [
                [str(k), str(v)] for k, v in vr.comparison_metrics_json.items() if k != "corrective_quality"
            ]
            if len(m_rows) > 1:
                story.append(_styled_table(m_rows, [60 * mm, 115 * mm]))

        return _build_pdf_bytes("Verification Report", f"Verification ID {vr.id[:8]}", build)

    def _site_summary_report(self, db: Session, site_id: str | None) -> bytes:
        site = (
            db.query(ConstructionSite).filter(ConstructionSite.id == site_id).first()
            if site_id
            else db.query(ConstructionSite).order_by(ConstructionSite.created_at.desc()).first()
        )
        if not site:
            raise ValueError("Construction site not found")
        inspections = db.query(Inspection).filter(Inspection.site_id == site.id).all()
        hazards = db.query(Hazard).filter(Hazard.site_id == site.id).all()
        actions = db.query(CorrectiveAction).filter(CorrectiveAction.site_id == site.id).all()

        overdue = sum(1 for a in actions if a.status == "overdue")
        closed = sum(1 for a in actions if a.status == "closed_verified")
        repeats = sum(1 for h in hazards if h.is_repeat_hazard)

        def build(story, st):
            summary_rows = [
                ["Site Metric", "Count"],
                ["Site Name & Code", f"{site.name} ({site.code})"],
                ["Location", f"{site.location}, {site.country}"],
                ["Total Inspections", str(len(inspections))],
                ["Total Potential/Confirmed Hazards", str(len(hazards))],
                ["Repeat Hazards Flagged", str(repeats)],
                ["Total Corrective Actions", str(len(actions))],
                ["Overdue Actions", str(overdue)],
                ["Verified Closures", str(closed)],
            ]
            story.append(_styled_table(summary_rows, [70 * mm, 105 * mm]))
            story.append(Paragraph("Site Hazards Overview", st["h2"]))
            if hazards:
                h_rows = [["Code", "Category", "Review Status", "Repeat"]] + [
                    [h.hazard_code, h.category, h.review_status, "Yes" if h.is_repeat_hazard else "No"]
                    for h in hazards[:25]
                ]
                story.append(_styled_table(h_rows, [32 * mm, 55 * mm, 55 * mm, 33 * mm]))

        return _build_pdf_bytes("Site Safety Summary", f"{site.name} ({site.code})", build)

    def _audit_report(self, db: Session, entity_id: str | None) -> bytes:
        events_q = db.query(AuditEvent)
        if entity_id:
            events_q = events_q.filter(AuditEvent.entity_id == entity_id)
        events = events_q.order_by(AuditEvent.created_at.desc()).limit(60).all()
        execs = db.query(AgentExecution).order_by(AgentExecution.created_at.desc()).limit(30).all()

        def build(story, st):
            story.append(Paragraph(f"Audit Trail Events (Latest {len(events)})", st["h2"]))
            if events:
                rows = [["Timestamp", "Actor", "Entity", "Action", "Event Type"]] + [
                    [
                        e.created_at.strftime("%Y-%m-%d %H:%M"),
                        e.actor_agent_name or (e.actor_user_id[:8] if e.actor_user_id else "system"),
                        f"{e.entity_type}:{e.entity_id[:8]}",
                        e.action,
                        e.event_type,
                    ]
                    for e in events
                ]
                story.append(_styled_table(rows, [32 * mm, 34 * mm, 38 * mm, 33 * mm, 38 * mm]))

            story.append(Paragraph(f"Agent Execution Log (Latest {len(execs)})", st["h2"]))
            if execs:
                a_rows = [["Timestamp", "Agent", "Trigger", "Status", "Retries"]] + [
                    [
                        x.created_at.strftime("%Y-%m-%d %H:%M"),
                        x.agent_name,
                        x.trigger_type,
                        x.status,
                        str(x.retry_count),
                    ]
                    for x in execs
                ]
                story.append(_styled_table(a_rows, [32 * mm, 42 * mm, 42 * mm, 38 * mm, 21 * mm]))

        return _build_pdf_bytes("Complete Audit Report", "Traceable Safety Governance Log", build)
