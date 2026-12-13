import os
import uuid
from fastapi import UploadFile

CHUNK_SIZE = 64 * 1024  # 64 KB streaming reads

ALLOWED_IMAGES = {
    "image/jpeg": ".jpg",
    "image/png":  ".png",
    "image/webp": ".webp",
}

ALLOWED_ATTACHMENTS = {
    **ALLOWED_IMAGES,
    "application/pdf": ".pdf",
}


def detect_mime_from_magic(header: bytes) -> str | None:
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if header.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def safe_resolve_upload(base_dir: str, rel_path: str) -> str:
    real_base = os.path.realpath(base_dir)
    real_target = os.path.realpath(os.path.join(real_base, rel_path))
    if not real_target.startswith(real_base + os.sep):
        raise ValueError("Invalid file path")
    return real_target


async def save_validated_upload(
    file: UploadFile,
    base_dir: str,
    subdir_parts: tuple[str, ...],
    allowed_mimes: dict[str, str],
    max_mb: int,
) -> dict:
    max_bytes = max_mb * 1024 * 1024

    first_chunk = await file.read(CHUNK_SIZE)
    if not first_chunk:
        raise ValueError("Uploaded file is empty.")

    detected_mime = detect_mime_from_magic(first_chunk[:16])
    if detected_mime not in allowed_mimes:
        raise ValueError("Unsupported file type. Allowed: JPG, PNG, WEBP" + (", PDF" if "application/pdf" in allowed_mimes else ""))

    ext = allowed_mimes[detected_mime]
    filename = f"{uuid.uuid4()}{ext}"
    rel_dir = os.path.join(*subdir_parts)
    abs_dir = os.path.join(base_dir, rel_dir)
    os.makedirs(abs_dir, exist_ok=True)
    abs_path = os.path.join(abs_dir, filename)

    total_bytes = 0
    try:
        with open(abs_path, "wb") as out:
            chunk = first_chunk
            while chunk:
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise ValueError(f"File too large. Max {max_mb}MB allowed.")
                out.write(chunk)
                chunk = await file.read(CHUNK_SIZE)
    except Exception:
        if os.path.exists(abs_path):
            os.remove(abs_path)
        raise

    return {
        "rel_path": os.path.join(rel_dir, filename),
        "mime_type": detected_mime,
        "size_kb": max(1, (total_bytes + 1023) // 1024),
        "filename": filename,
    }
