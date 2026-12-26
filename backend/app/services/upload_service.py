"""Shared streaming file upload validation, magic-byte checking, and safe path resolution."""

import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_DOC_MIME_TYPES: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_DOC_SIZE_BYTES = 5 * 1024 * 1024
CHUNK_SIZE_BYTES = 64 * 1024


@dataclass(frozen=True)
class SavedUpload:
    stored_rel: str
    target_path: Path
    original_filename: str
    content_type: str
    size_bytes: int


def _matches_doc_signature(mime_type: str, header: bytes) -> bool:
    if mime_type == "application/pdf":
        return header.startswith(b"%PDF-")
    if mime_type == "image/jpeg":
        return header.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    return False


async def save_validated_document(
    file: UploadFile,
    *,
    subdir: str,
    max_bytes: int = MAX_DOC_SIZE_BYTES,
) -> SavedUpload:
    """Stream upload to disk incrementally, enforcing MIME, magic-byte signature, and max size."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed: PDF, JPEG, PNG, WEBP.",
        )

    upload_root = Path(get_settings().UPLOAD_DIR).resolve()
    target_dir = (upload_root / subdir).resolve()
    if not target_dir.is_relative_to(upload_root):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload directory.")
    target_dir.mkdir(parents=True, exist_ok=True)

    ext = ALLOWED_DOC_MIME_TYPES[content_type]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    tmp_path = (target_dir / f".{stored_name}.tmp").resolve()
    target_path = (target_dir / stored_name).resolve()
    if not target_path.is_relative_to(upload_root):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")

    total_bytes = 0
    header_buf = bytearray()
    signature_checked = False

    try:
        with tmp_path.open("wb") as out:
            while True:
                chunk = await file.read(CHUNK_SIZE_BYTES)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                    )
                if not signature_checked:
                    header_buf.extend(chunk[: 16 - len(header_buf)])
                    if len(header_buf) >= 12:
                        if not _matches_doc_signature(content_type, bytes(header_buf)):
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="File content signature does not match declared file type.",
                            )
                        signature_checked = True
                out.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

        if not signature_checked and not _matches_doc_signature(content_type, bytes(header_buf)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content signature does not match declared file type.",
            )

        tmp_path.replace(target_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        target_path.unlink(missing_ok=True)
        raise

    return SavedUpload(
        stored_rel=f"{subdir}/{stored_name}",
        target_path=target_path,
        original_filename=Path(file.filename or f"document{ext}").name[:255],
        content_type=content_type,
        size_bytes=total_bytes,
    )


def resolve_safe_upload_path(stored_rel: str) -> Path:
    """Resolve an uploaded file path and verify containment with Path.is_relative_to."""
    upload_root = Path(get_settings().UPLOAD_DIR).resolve()
    file_path = (upload_root / stored_rel).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on disk.")
    return file_path


def cleanup_upload_file(path: Path | None) -> None:
    """Remove an uploaded file if a subsequent DB transaction fails."""
    if path is not None:
        path.unlink(missing_ok=True)
