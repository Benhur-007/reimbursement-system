"""Run only generated samples through the configured adapter."""

from time import monotonic

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils.module_loading import import_string

from ledger.synthetic import receipt


class Command(BaseCommand):
    help = "Compare local OCR drafts with known synthetic values. No database writes."

    def handle(self, **options):
        if not settings.RECEIPT_PROVIDER:
            raise CommandError("Enable a local provider before evaluation.")
        provider = import_string(settings.RECEIPT_PROVIDER)
        categories = {1: "Printing", 2: "Materials"}
        cases = [
            ("North Print", "2026-11-12", "Printing", "40.00", "1.60", "41.60"),
            ("Fern Studio", "2026-01-09", "Materials", "12.00", "0.00", "12.00"),
            ("Moss Paper", "2026-09-23", "Materials", "105.50", "5.28", "110.78"),
            ("Sky Copy", "2026-05-18", "Printing", "8.00", None, "8.40"),
        ]
        for shop, day, category, subtotal, tax, total in cases:
            lines = [shop, day, category, f"Subtotal  ${subtotal}"]
            if tax:
                lines.append(f"Tax  ${tax}")
            lines.append(f"Total  ${total}")
            sample = receipt(lines).read()
            expected = dict(
                merchant=shop,
                date=day,
                category=str(1 if category == "Printing" else 2),
                subtotal=subtotal,
                tax=tax,
                total=total,
            )
            start = monotonic()
            try:
                draft = provider([sample], categories, settings.RECEIPT_MODEL)
            except (OSError, RuntimeError, ValueError) as exc:
                raise CommandError(f"{shop} failed after {monotonic() - start:.3f}s") from exc
            wrong = [key for key, value in expected.items() if draft.get(key) != value]
            self.stdout.write(
                f"{shop} {6 - len(wrong)}/6 in {monotonic() - start:.3f}s · mismatches {wrong}"
            )
