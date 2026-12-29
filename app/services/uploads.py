"""Secure complaint file & image attachment validation and storage."""

import mimetypes
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Complaint, ComplaintAttachment, User

# Magic-byte signatures for common binary formats to block spoofed extensions
_MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "gif": (b"GIF87a", b"GIF89a"),
    "webp": (b"RIFF",),
    "pdf": (b"%PDF-",),
}


def get_upload_dir() -> Path:
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def _extract_extension(filename: str) -> str:
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower().strip()


def _validate_magic_bytes(ext: str, header: bytes) -> bool:
    signatures = _MAGIC_SIGNATURES.get(ext)
    if not signatures:
        return True
    if ext == "webp":
        return header.startswith(b"RIFF") and b"WEBP" in header[:16]
    return any(header.startswith(sig) for sig in signatures)


def save_attachment(
    complaint: Complaint,
    uploader: User,
    file_storage: FileStorage | None,
) -> tuple[ComplaintAttachment | None, str | None]:
    """Validate and persist an uploaded complaint attachment.

    Returns `(attachment, error_message)`.
    """
    if not file_storage or not file_storage.filename:
        return None, "Please select a file to upload."

    original = secure_filename(file_storage.filename)
    if not original:
        return None, "Invalid file name."

    ext = _extract_extension(original)
    allowed = current_app.config.get("ALLOWED_UPLOAD_EXTENSIONS", set())
    if ext not in allowed:
        allowed_list = ", ".join(sorted(allowed))
        return None, f"Unsupported file type '.{ext}'. Allowed: {allowed_list}."

    # Inspect size & magic header safely
    file_storage.stream.seek(0)
    data = file_storage.stream.read()
    max_bytes = int(current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    if len(data) == 0:
        return None, "Uploaded file is empty."
    if len(data) > max_bytes:
        return None, f"File exceeds the maximum allowed size ({max_bytes // (1024 * 1024)} MB)."

    if not _validate_magic_bytes(ext, data[:16]):
        return None, "File content does not match its extension."

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    dest = get_upload_dir() / stored_name
    dest.write_bytes(data)

    guessed_mime, _ = mimetypes.guess_type(original)
    mime_type = guessed_mime or "application/octet-stream"

    attachment = ComplaintAttachment(
        complaint_id=complaint.id,
        uploaded_by_id=uploader.id,
        original_filename=original,
        stored_filename=stored_name,
        mime_type=mime_type,
        file_size=len(data),
    )
    db.session.add(attachment)
    return attachment, None
