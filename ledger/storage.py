"""Private evidence staging. No filename, path or storage key comes from a form."""

import hashlib
import logging
import os
import struct
import uuid
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction
from PIL import Image, ImageOps

from .models import ReceiptFile

FILE_LIMIT = 5_000_000
TOTAL_LIMIT = 15_000_000
FORMATS = {"JPEG": ("image/jpeg", {".jpg", ".jpeg"}), "PNG": ("image/png", {".png"})}
logger = logging.getLogger(__name__)


def sanitize(upload):
    name = upload.name
    if not name or Path(name).name != name or "\\" in name or any(ord(c) < 32 for c in name):
        raise ValidationError(
            "Rename the image using plain letters and numbers, then try again."
        )
    raw = upload.read(FILE_LIMIT + 1)
    if not raw or len(raw) != upload.size or len(raw) > FILE_LIMIT:
        raise ValidationError("Choose a complete, nonempty image up to 5 MB.")
    try:
        with Image.open(BytesIO(raw), formats=list(FORMATS)) as probe:
            kind = probe.format
            mime, suffixes = FORMATS[kind]
            if upload.content_type != mime or Path(name).suffix.lower() not in suffixes:
                raise ValidationError(
                    "Save the image as a JPEG or PNG with the matching file extension."
                )
            if (
                max(probe.size) > 8192
                or probe.width * probe.height > 16_000_000
                or getattr(probe, "is_animated", False)
            ):
                raise ValidationError(
                    "Choose a still image up to 16 megapixels and 8,192 pixels per side."
                )
            probe.verify()
        with Image.open(BytesIO(raw), formats=[kind]) as source:
            source.load()
            pixels = ImageOps.exif_transpose(source)
            # Pillow clips integer grayscale above 255 during RGB conversion.
            # PNG can store these samples directly. Do not discard a transparency key.
            if kind == "PNG" and pixels.mode == "I;16":
                if "transparency" in pixels.info:
                    raise ValidationError("Use a 16-bit grayscale PNG without transparency.")
            else:
                alpha = "A" in pixels.getbands() or "transparency" in pixels.info
                pixels = pixels.convert("RGBA" if kind == "PNG" and alpha else "RGB")
            pixels.info.clear()
            output = BytesIO()
            pixels.save(output, format=kind, quality=95)
            if output.tell() > FILE_LIMIT:
                raise ValidationError(
                    "This image exceeds 5 MB after processing. Choose a smaller image."
                )
            return kind, output.getvalue()
    except (
        Image.DecompressionBombError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
        struct.error,
        IndexError,
    ) as exc:
        raise ValidationError("Choose a readable JPEG or PNG image.") from exc


def private_path(key):
    root = settings.PRIVATE_RECEIPTS
    if root.is_symlink() or (root.exists() and root.stat().st_mode & 0o077):
        raise OSError("Unsafe receipt directory")
    return root / key.hex


def stage(user, uploads, *, delivery=None):
    with evidence_transaction(delivery) as store:
        store(user, uploads)


@contextmanager
def evidence_transaction(delivery=None):
    """Keep new paths for cleanup until the whole purchase has committed."""
    created = []

    def store(user, uploads):
        if not user.is_authenticated or not user.is_active:
            raise PermissionDenied
        if not 1 <= len(uploads) <= 5 or sum(f.size for f in uploads) > TOTAL_LIMIT:
            raise ValidationError("Choose 1–5 images, up to 15 MB combined.")
        images = [sanitize(f) for f in uploads]
        if sum(len(data) for _, data in images) > TOTAL_LIMIT:
            raise ValidationError(
                "The images exceed 15 MB after processing. Choose smaller files."
            )
        ids = []
        with connection.cursor() as cursor:
            for kind, data in images:
                key = uuid.uuid4()
                # Column grants exclude request_id, so this can never attach evidence.
                cursor.execute(
                    """
                    INSERT INTO ledger_receiptfile (storage_key, staged_by_id, digest, image_format)
                    VALUES (%s,%s,%s,%s) RETURNING id
                """,
                    (key, user.pk, hashlib.sha256(data).hexdigest(), kind),
                )
                ids.append(cursor.fetchone()[0])
                path = private_path(key)
                path.parent.mkdir(mode=0o700, exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                created.append((key, path))
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
        return ids

    try:
        with transaction.atomic(durable=True):
            yield store
            if delivery:
                delivery.check_write()
    except Exception:
        # A connection loss during COMMIT is ambiguous. Preserve anything we cannot disprove.
        for key, path in created:
            try:
                if not ReceiptFile.objects.filter(storage_key=key).exists():
                    path.unlink(missing_ok=True)
            except DatabaseError, OSError:
                logger.warning("Private storage needs an orphan check.")
        raise


def read_verified(receipt):
    if receipt.image_format not in FORMATS or not receipt.digest:
        raise OSError("Missing receipt metadata")
    fd = os.open(private_path(receipt.storage_key), os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as source:
        data = source.read(FILE_LIMIT + 1)
    if len(data) > FILE_LIMIT or hashlib.sha256(data).hexdigest() != receipt.digest:
        raise OSError("Receipt integrity check failed")
    return data
