"""Validation and provenance capture for uploaded vehicle images."""

from __future__ import annotations

import hashlib
import warnings
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

try:
    from .damage_exceptions import ImageValidationError
    from .damage_schemas import UploadedImage, VehicleView
except ImportError:
    from damage_exceptions import ImageValidationError
    from damage_schemas import UploadedImage, VehicleView


MAX_IMAGE_BYTES = 15 * 1024 * 1024

_FORMAT_METADATA: dict[str, tuple[str, set[str]]] = {
    "JPEG": ("image/jpeg", {".jpg", ".jpeg"}),
    "PNG": ("image/png", {".png"}),
    "WEBP": ("image/webp", {".webp"}),
}


def validate_uploaded_image(
    image_bytes: bytes,
    file_name: str,
    vehicle_view: VehicleView | str = VehicleView.UNSPECIFIED,
    mime_type: str | None = None,
    original_reference: str | None = None,
    max_bytes: int = MAX_IMAGE_BYTES,
) -> UploadedImage:
    """Validate an uploaded image and retain its original bytes and reference."""
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ImageValidationError("Image upload must contain non-empty bytes.")
    if not isinstance(file_name, str) or not file_name.strip():
        raise ImageValidationError("Image file name must be a non-empty string.")
    if len(image_bytes) > max_bytes:
        raise ImageValidationError(
            f"Image is {len(image_bytes)} bytes; maximum allowed is {max_bytes} bytes."
        )

    suffix = Path(file_name).suffix.lower()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                detected_format = image.format
                image.verify()
            with Image.open(BytesIO(image_bytes)) as image:
                oriented_image = ImageOps.exif_transpose(image)
                oriented_image.load()
                width, height = oriented_image.size
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise ImageValidationError(f"Uploaded file is not a readable image: {exc}") from exc

    format_metadata = _FORMAT_METADATA.get(detected_format or "")
    if format_metadata is None:
        raise ImageValidationError(
            f"Unsupported image format: {detected_format or 'unknown'}."
        )

    detected_mime, accepted_suffixes = format_metadata
    if suffix not in accepted_suffixes:
        raise ImageValidationError(
            f"File extension '{suffix or '(missing)'}' does not match "
            f"the detected {detected_format} image."
        )
    if mime_type is not None and mime_type.lower() != detected_mime:
        raise ImageValidationError(
            f"Declared MIME type '{mime_type}' does not match detected '{detected_mime}'."
        )

    try:
        view = VehicleView(vehicle_view)
    except ValueError as exc:
        raise ImageValidationError(f"Unsupported vehicle view: {vehicle_view!r}.") from exc

    return UploadedImage(
        file_name=file_name,
        original_reference=original_reference or file_name,
        mime_type=detected_mime,
        width=width,
        height=height,
        vehicle_view=view,
        sha256_hash=hashlib.sha256(image_bytes).hexdigest(),
        image_bytes=image_bytes,
    )
