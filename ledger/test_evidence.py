import uuid
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import psycopg
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection
from django.test import Client
from PIL import Image, PngImagePlugin

from accounts.models import User

from .models import AccessLog, ReceiptFile, Role, RoleGrant
from .scenarios import PurchaseCase
from .storage import private_path, sanitize, stage
from .test_permissions import connect_as


def picture(kind="PNG", size=(24, 12)):
    data = BytesIO()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Location", "fictional-private-location")
    Image.new("RGB", size, "white").save(data, kind, pnginfo=meta)
    return SimpleUploadedFile(
        "example." + kind.lower(), data.getvalue(), content_type="image/" + kind.lower()
    )


class EvidenceTests(PurchaseCase):
    def setUp(self):
        super().setUp()
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name) / "private"
        self.enterContext(self.settings(PRIVATE_RECEIPTS=self.root))
        self.client.force_login(self.owner)

    def upload(self, *images):
        return self.client.post("/receipts/", {"images": list(images)})

    def test_private_round_trip_and_no_exposure(self):
        self.assertEqual(self.upload(picture(), picture("JPEG")).status_code, 302)
        self.assertEqual(ReceiptFile.objects.count(), 2)
        for receipt in ReceiptFile.objects.all():
            path = private_path(receipt.storage_key)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("example", path.name)
            url = f"/receipts/{receipt.pk}/"
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertIn("attachment", response["Content-Disposition"])
            self.assertEqual(response["X-Content-Type-Options"], "nosniff")
            self.assertEqual(response.content, path.read_bytes())
            self.assertNotIn(b"fictional-private-location", response.content)
            self.assertEqual(Client().get(url).status_code, 302)
            for prefix in ("/media/", "/.local/receipts/", "/static/"):
                self.assertEqual(self.client.get(prefix + path.name).status_code, 404)
        self.assertEqual(AccessLog.objects.filter(allowed=True).count(), 2)

    def test_scope_staged_and_linked_across_revisions(self):
        self.upload(picture())
        staged = ReceiptFile.objects.get()
        url = f"/receipts/{staged.pk}/"
        reviewer = User.objects.create_user("rowan")
        admin = User.objects.create_user("alder")
        RoleGrant.objects.create(account=admin, role=Role.ADMIN, granted_by=self.other)
        grant = RoleGrant.objects.create(account=reviewer, role=Role.FINANCE, granted_by=admin)
        for account in (reviewer, admin, self.other):
            self.client.force_login(account)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertNotContains(self.client.get("/receipts/"), url)
        self.assertFalse(
            AccessLog.objects.filter(allowed=False, receipt__isnull=False).exists()
        )
        # Only the test database owner links evidence. No submission service in 2B.
        first = self.purchase()
        original = first.images.get().file
        ReceiptFile.objects.filter(pk=original.pk).update(
            digest=staged.digest, image_format=staged.image_format
        )
        private_path(original.storage_key).write_bytes(
            private_path(staged.storage_key).read_bytes()
        )
        self.purchase(request=first.request)
        linked = f"/receipts/{original.pk}/"
        for account, expected in (
            (self.owner, 200),
            (self.other, 404),
            (admin, 404),
            (reviewer, 200),
        ):
            self.client.force_login(account)
            self.assertEqual(self.client.get(linked).status_code, expected)
        from accounts.access import change_role

        change_role(admin, revoke_id=grant.pk, reason="End of term")
        self.assertEqual(self.client.get(linked).status_code, 404)
        change_role(admin, account=reviewer, role=Role.VP, reason="New term")
        self.assertEqual(self.client.get(linked).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertTrue(
            AccessLog.objects.filter(
                allowed=True, actor=reviewer, request=first.request, receipt=original
            ).exists()
        )

    def test_corrupt_or_missing_files_fail_closed(self):
        self.upload(picture())
        file = ReceiptFile.objects.get()
        url = f"/receipts/{file.pk}/"
        path = private_path(file.storage_key)
        path.write_bytes(b"unexpected")
        self.assertEqual(self.client.get(url).status_code, 404)
        path.unlink()
        self.assertEqual(self.client.get(url).status_code, 404)
        path.symlink_to(Path(self.folder.name) / "other")
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(AccessLog.objects.filter(allowed=False).count(), 3)

    def test_validation_before_writing(self):
        valid = picture().read()
        for invalid in (
            SimpleUploadedFile("photo.png", b"fake", "image/png"),
            SimpleUploadedFile("photo.png", valid[:-20], "image/png"),
            SimpleUploadedFile("photo.png", valid, "image/jpeg"),
            SimpleUploadedFile("photo.exe", valid, "image/png"),
            SimpleUploadedFile("photo.png", b"", "image/png"),
            picture(size=(8200, 2)),
        ):
            with self.subTest(name=invalid.name):
                self.assertEqual(self.upload(picture(), invalid).status_code, 400)
        unsafe = picture()
        unsafe.name = "..\\unsafe.png"
        with self.assertRaises(ValidationError):
            sanitize(unsafe)
        self.assertFalse(self.root.exists())
        self.assertFalse(ReceiptFile.objects.exists())

    def test_batch_limits_and_csrf(self):
        for sizes in ([1] * 6, [5_000_001], [4_000_000] * 4):
            images = [picture() for _ in sizes]
            for f, size in zip(images, sizes, strict=True):
                f.size = size
            with self.assertRaises(ValidationError):
                stage(self.owner, images)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post("/receipts/", {"images": picture()}).status_code, 403)
        self.assertEqual(client.post("/roles/", {}).status_code, 403)
        self.assertEqual(client.post("/logout/").status_code, 403)

    def test_failed_second_write_cleans_new_files_only(self):
        self.upload(picture())
        existing = private_path(ReceiptFile.objects.get().storage_key)
        before = existing.read_bytes()
        with patch("ledger.storage.os.fsync", side_effect=[None, OSError("disk full")]):
            self.assertEqual(self.upload(picture(), picture()).status_code, 503)
        self.assertEqual(list(self.root.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), before)
        self.assertEqual(ReceiptFile.objects.count(), 1)

    def test_database_commit_failure_rolls_back_private_files(self):
        with patch.object(connection, "commit", side_effect=DatabaseError("failed")):
            self.assertEqual(self.upload(picture()).status_code, 503)
        self.assertFalse(ReceiptFile.objects.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_existing_path_never_overwritten(self):
        self.root.mkdir(mode=0o700)
        key = uuid.uuid4()
        private_path(key).write_bytes(b"previous")
        with patch("ledger.storage.uuid.uuid4", return_value=key):
            self.assertEqual(self.upload(picture()).status_code, 503)
        self.assertEqual(private_path(key).read_bytes(), b"previous")
        self.assertFalse(ReceiptFile.objects.exists())

    def test_app_can_only_insert_staged_rows(self):
        with connect_as("app") as db:
            db.execute(
                """INSERT INTO ledger_receiptfile (storage_key,staged_by_id,digest,image_format)
                VALUES (%s,%s,%s,'JPEG')""",
                (uuid.uuid4(), self.owner.pk, "a" * 64),
            )
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute("INSERT INTO ledger_receiptfile(request_id) VALUES (NULL)")
        with (
            connect_as("reader") as db,
            self.assertRaises(psycopg.errors.InsufficientPrivilege),
        ):
            db.execute("SELECT digest FROM ledger_receiptfile")

    def test_download_denied_if_logging_fails(self):
        self.upload(picture())
        receipt = ReceiptFile.objects.get()
        with patch(
            "ledger.views.AccessLog.objects.create", side_effect=DatabaseError("offline")
        ):
            response = self.client.get(f"/receipts/{receipt.pk}/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("Content-Disposition", response)
        self.assertNotIn(b"offline", response.content)

    def test_animated_or_excessive_pixels_fail_validation(self):
        data = BytesIO()
        Image.new("RGB", (2, 2), "blue").save(
            data, "PNG", save_all=True, append_images=[Image.new("RGB", (2, 2), "red")]
        )
        with self.assertRaises(ValidationError):
            sanitize(
                SimpleUploadedFile("frames.png", data.getvalue(), content_type="image/png")
            )
        with self.assertRaises(ValidationError):
            sanitize(picture(size=(4001, 4000)))

    def test_high_depth_grayscale_round_trip_keeps_contrast(self):
        scan = Image.new("I;16", (4, 1))
        shades = [512, 4096, 32000, 65000]
        for x, shade in enumerate(shades):
            scan.putpixel((x, 0), shade)
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "private test annotation")
        data = BytesIO()
        scan.save(data, "PNG", pnginfo=metadata)
        upload = SimpleUploadedFile("scan.png", data.getvalue(), content_type="image/png")
        self.assertEqual(self.upload(upload).status_code, 302)
        receipt = ReceiptFile.objects.get()
        response = self.client.get(f"/receipts/{receipt.pk}/")
        self.assertEqual(response.status_code, 200)
        with Image.open(BytesIO(response.content)) as stored:
            self.assertEqual([stored.getpixel((x, 0)) for x in range(4)], shades)
            self.assertNotIn("Comment", stored.info)
        self.assertNotIn(b"private test annotation", response.content)
