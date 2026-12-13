import os
from typing import List, Optional
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.models.attachment import Attachment, AttachmentParent, FileType
from app.utils.files import ALLOWED_ATTACHMENTS, safe_resolve_upload, save_validated_upload

MIME_TO_FILE_TYPE = {
    "image/jpeg": FileType.photo,
    "image/png": FileType.photo,
    "image/webp": FileType.photo,
    "application/pdf": FileType.pdf,
}


def get_by_parent(db: Session, parent_id: UUID, parent_type: AttachmentParent) -> List[Attachment]:
    return db.query(Attachment).filter(
        Attachment.parent_id == parent_id,
        Attachment.parent_type == parent_type,
    ).order_by(Attachment.uploaded_at.desc()).all()


def get_by_id(db: Session, attachment_id: UUID) -> Optional[Attachment]:
    return db.query(Attachment).filter(Attachment.id == attachment_id).first()


async def upload(
    db: Session,
    parent_id: UUID,
    parent_type: AttachmentParent,
    file: UploadFile,
    notes: Optional[str] = None,
) -> Attachment:
    saved = await save_validated_upload(
        file=file,
        base_dir=settings.UPLOAD_DIR,
        subdir_parts=(parent_type.value, str(parent_id)),
        allowed_mimes=ALLOWED_ATTACHMENTS,
        max_mb=settings.MAX_UPLOAD_MB,
    )

    attachment = Attachment(
        parent_id=parent_id,
        parent_type=parent_type,
        file_type=MIME_TO_FILE_TYPE.get(saved["mime_type"], FileType.other),
        original_name=os.path.basename(file.filename or saved["filename"]),
        file_path=saved["rel_path"],
        mime_type=saved["mime_type"],
        file_size_kb=saved["size_kb"],
        notes=notes,
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


def delete(db: Session, attachment_id: UUID) -> bool:
    attachment = get_by_id(db, attachment_id)
    if not attachment:
        return False
    try:
        full_path = safe_resolve_upload(settings.UPLOAD_DIR, attachment.file_path)
        if os.path.exists(full_path):
            os.remove(full_path)
    except ValueError:
        pass
    db.delete(attachment)
    db.commit()
    return True
