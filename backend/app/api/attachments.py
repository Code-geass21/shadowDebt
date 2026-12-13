import os
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.attachment import AttachmentParent
from app.schemas.attachment import AttachmentResponse
from app.services import attachment_service, loan_service
from app.utils.files import safe_resolve_upload

router = APIRouter()


@router.post("/loan/{loan_id}", response_model=AttachmentResponse)
async def upload_loan_attachment(
    loan_id: UUID,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    if not loan_service.get_by_id(db, loan_id):
        raise HTTPException(status_code=404, detail="Loan not found")
    try:
        return await attachment_service.upload(db, loan_id, AttachmentParent.loan, file, notes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{attachment_id}", status_code=204)
def delete_attachment(attachment_id: UUID, db: Session = Depends(get_db)):
    success = attachment_service.delete(db, attachment_id)
    if not success:
        raise HTTPException(status_code=404, detail="Attachment not found")


@router.get("/{attachment_id}/download")
def download_attachment(attachment_id: UUID, db: Session = Depends(get_db)):
    attachment = attachment_service.get_by_id(db, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")

    try:
        full_path = safe_resolve_upload(settings.UPLOAD_DIR, attachment.file_path)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid attachment path")

    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Attachment file not found")

    return FileResponse(
        path=full_path,
        media_type=attachment.mime_type,
        filename=os.path.basename(attachment.original_name),
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )
