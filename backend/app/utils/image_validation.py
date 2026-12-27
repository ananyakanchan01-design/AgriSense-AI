"""Safe upload and image decoding validation for leaf disease endpoints."""

from __future__ import annotations

import io
from dataclasses import dataclass

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

ALLOWED_MIME_TYPES: frozenset[str] = frozenset({"image/jpeg", "image/jpg", "image/png"})
ALLOWED_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG"})
# Protect against decompression bomb images
Image.MAX_IMAGE_PIXELS = 25_000_000


@dataclass(frozen=True)
class ValidatedImageUpload:
    content: bytes
    filename: str
    content_type: str
    image_format: str
    width: int
    height: int
    mode: str


async def validate_image_upload(
    upload: UploadFile,
    max_size_bytes: int,
) -> ValidatedImageUpload:
    """Validate MIME type, size limit, magic bytes, and safe PIL decoding."""
    content_type = (upload.content_type or "").lower().strip()
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported image content type '{content_type}'. Allowed: JPEG, PNG.",
        )

    raw_bytes = await upload.read(max_size_bytes + 1)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(raw_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {max_mb:.1f} MB.",
        )

    # Verify container integrity and actual decoded format (not just filename/MIME header)
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            fmt = (img.format or "").upper()
            width, height = img.size
            mode = img.mode
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or corrupted image file: {type(exc).__name__}.",
        ) from exc

    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Decoded image format '{fmt}' is not allowed. Upload a valid JPEG or PNG image.",
        )
    if width <= 0 or height <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image has invalid dimensions.",
        )

    safe_name = (upload.filename or "upload.jpg").replace("/", "_").replace("\\", "_")[:120]
    return ValidatedImageUpload(
        content=raw_bytes,
        filename=safe_name,
        content_type=content_type,
        image_format=fmt,
        width=width,
        height=height,
        mode=mode,
    )
