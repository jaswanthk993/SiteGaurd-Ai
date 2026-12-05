import hashlib
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import AuthenticatedUser, require_permission
from app.core.security import safe_resolve_storage_file
from app.database.session import get_db
from app.models.operations import EvidenceFile, Inspection, InspectionObservation
from app.services.audit_service import record_audit_event
from app.vision.pipeline import analyze_image_quality, extract_document_text

router = APIRouter(tags=["Evidence Center"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
ALLOWED_DOC_EXTENSIONS = ALLOWED_EXTENSIONS | {".docx"}


def _validate_magic_bytes(ext: str, content: bytes) -> str:
    if ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            raise HTTPException(status_code=400, detail="File header does not match JPEG format")
        return "image/jpeg"
    if ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(status_code=400, detail="File header does not match PNG format")
        return "image/png"
    if ext == ".webp":
        if not (content[:4] == b"RIFF" and content[8:12] == b"WEBP"):
            raise HTTPException(status_code=400, detail="File header does not match WEBP format")
        return "image/webp"
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=400, detail="File header does not match PDF format")
        return "application/pdf"
    if ext == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise HTTPException(status_code=400, detail="File header does not match DOCX archive format")
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    raise HTTPException(status_code=400, detail="Unsupported file format")


def store_evidence_bytes(
    db: Session,
    *,
    raw_bytes: bytes,
    original_filename: str,
    uploaded_by: str,
    purpose: str = "inspection_original",
    inspection_id: str | None = None,
    hazard_id: str | None = None,
    corrective_action_id: str | None = None,
    provenance_notes: str = "",
) -> EvidenceFile:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    clean_name = Path(original_filename or "evidence.bin").name
    ext = Path(clean_name).suffix.lower()
    allowed = ALLOWED_DOC_EXTENSIONS if purpose == "inspection_document" else ALLOWED_EXTENSIONS
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(allowed)}")

    mime_type = _validate_magic_bytes(ext, raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    target_path = safe_resolve_storage_file(settings.evidence_dir, stored_filename)
    target_path.write_bytes(raw_bytes)

    width_px = None
    height_px = None
    quality_dict = {}
    if mime_type.startswith("image/"):
        q = analyze_image_quality(target_path)
        width_px = q.width_px
        height_px = q.height_px
        quality_dict = q.to_dict()
    else:
        extracted = extract_document_text(target_path, mime_type)
        quality_dict = {"document_chars_extracted": len(extracted), "quality_grade": "document"}
        if inspection_id and extracted:
            db.add(
                InspectionObservation(
                    inspection_id=inspection_id,
                    author_id=uploaded_by,
                    category="document_extract",
                    observation_text=extracted[:2000],
                    extracted_from_document=True,
                )
            )

    ev = EvidenceFile(
        evidence_code=f"EV-{uuid.uuid4().hex[:6].upper()}",
        inspection_id=inspection_id,
        hazard_id=hazard_id,
        corrective_action_id=corrective_action_id,
        uploaded_by=uploaded_by,
        purpose=purpose,
        original_filename=clean_name,
        stored_filename=stored_filename,
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256,
        width_px=width_px,
        height_px=height_px,
        quality_metrics_json=quality_dict,
        provenance_notes=provenance_notes or f"Uploaded securely via API ({purpose}). Original preserved immutably.",
        is_immutable=True,
    )
    db.add(ev)
    db.flush()
    return ev


def _serialize_evidence(ev: EvidenceFile) -> dict:
    annotated_path = safe_resolve_storage_file(get_settings().previews_dir, f"{ev.id}_annotated.png")
    return {
        "id": ev.id,
        "evidence_code": ev.evidence_code,
        "inspection_id": ev.inspection_id,
        "hazard_id": ev.hazard_id,
        "corrective_action_id": ev.corrective_action_id,
        "uploaded_by": ev.uploaded_by,
        "purpose": ev.purpose,
        "original_filename": ev.original_filename,
        "mime_type": ev.mime_type,
        "file_size_bytes": ev.file_size_bytes,
        "sha256_hash": ev.sha256_hash,
        "width_px": ev.width_px,
        "height_px": ev.height_px,
        "quality_metrics": ev.quality_metrics_json,
        "provenance_notes": ev.provenance_notes,
        "is_immutable": ev.is_immutable,
        "created_at": ev.created_at,
        "file_url": f"/api/v1/evidence/{ev.id}/file",
        "annotated_preview_url": f"/api/v1/evidence/{ev.id}/annotated" if annotated_path.exists() else None,
    }


@router.get("/evidence")
def list_evidence(
    inspection_id: str | None = None,
    hazard_id: str | None = None,
    purpose: str | None = None,
    _current: AuthenticatedUser = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    q = db.query(EvidenceFile)
    if inspection_id:
        q = q.filter(EvidenceFile.inspection_id == inspection_id)
    if hazard_id:
        q = q.filter(EvidenceFile.hazard_id == hazard_id)
    if purpose:
        q = q.filter(EvidenceFile.purpose == purpose)
    return [_serialize_evidence(e) for e in q.order_by(EvidenceFile.created_at.desc()).limit(100).all()]


@router.post("/evidence/upload", status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    file: UploadFile = File(...),
    purpose: str = Form("inspection_original"),
    inspection_id: str | None = Form(None),
    hazard_id: str | None = Form(None),
    provenance_notes: str = Form(""),
    current: AuthenticatedUser = Depends(require_permission("evidence:write")),
    db: Session = Depends(get_db),
):
    if inspection_id and not db.query(Inspection).filter(Inspection.id == inspection_id).first():
        raise HTTPException(status_code=404, detail="Inspection not found")
    raw = await file.read()
    ev = store_evidence_bytes(
        db,
        raw_bytes=raw,
        original_filename=file.filename or "upload.jpg",
        uploaded_by=current.user.id,
        purpose=purpose,
        inspection_id=inspection_id,
        hazard_id=hazard_id,
        provenance_notes=provenance_notes,
    )
    record_audit_event(
        db,
        actor_user_id=current.user.id,
        event_type="evidence_uploaded",
        entity_type="evidence_file",
        entity_id=ev.id,
        action="upload",
        new_state={"evidence_code": ev.evidence_code, "sha256": ev.sha256_hash, "purpose": purpose},
    )
    db.commit()
    return _serialize_evidence(ev)


@router.get("/evidence/{evidence_id}")
def get_evidence_meta(
    evidence_id: str,
    _current: AuthenticatedUser = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return _serialize_evidence(ev)


@router.get("/evidence/{evidence_id}/file")
def download_evidence_file(
    evidence_id: str,
    _current: AuthenticatedUser = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found")
    try:
        file_path = safe_resolve_storage_file(get_settings().evidence_dir, ev.stored_filename)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid evidence reference")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored evidence file missing from disk")
    return FileResponse(path=str(file_path), media_type=ev.mime_type, filename=ev.original_filename)


@router.get("/evidence/{evidence_id}/annotated")
def download_annotated_preview(
    evidence_id: str,
    _current: AuthenticatedUser = Depends(require_permission("evidence:read")),
    db: Session = Depends(get_db),
):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found")
    try:
        preview_path = safe_resolve_storage_file(get_settings().previews_dir, f"{ev.id}_annotated.png")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid preview reference")
    if not preview_path.exists():
        raise HTTPException(status_code=404, detail="No annotated preview exists for this evidence")
    return FileResponse(path=str(preview_path), media_type="image/png", filename=f"{ev.evidence_code}_annotated.png")
