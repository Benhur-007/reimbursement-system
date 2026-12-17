"""Run only from scripts/demo in its isolated copy."""

import csv
import hashlib
import sys
from getpass import getpass
from io import StringIO
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import setup_test_environment


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def fingerprint():
    from ledger.finance import balances
    from ledger.models import ReceiptFile
    from ledger.storage import read_verified

    with connection.cursor() as cursor:
        for table in sorted(connection.introspection.table_names()):
            cursor.execute(
                f"SELECT to_jsonb(t)::text FROM {connection.ops.quote_name(table)} t ORDER BY 1"
            )
            print(table, hashlib.sha256(repr(cursor.fetchall()).encode()).hexdigest())
    print(sorted(balances().items()))
    files = set()
    for file in ReceiptFile.objects.order_by("pk"):
        files.add(file.storage_key.hex)
        print(file.pk, hashlib.sha256(read_verified(file)).hexdigest())
    require(
        files and files == {p.name for p in settings.PRIVATE_RECEIPTS.iterdir()},
        "Evidence mismatch",
    )


def verify_restored_access():
    from accounts.models import User
    from ledger.models import ReceiptImage
    from ledger.storage import read_verified

    client = Client(HTTP_HOST="127.0.0.1")
    first = ReceiptImage.objects.earliest("pk")
    path = f"/receipts/images/{first.pk}/"
    client.force_login(User.objects.get(username="alder"))
    require(client.get(path).status_code == 404, "Restored evidence is exposed")
    client.force_login(User.objects.get(username="fern"))
    require(client.get(path).content == read_verified(first.file), "Restored download differs")
    client.force_login(User.objects.get(username="rowan"))
    require(client.get("/finance/reports/").status_code == 200, "Restored reports unavailable")


def seed(password):
    from accounts.access import change_role
    from accounts.models import User
    from ledger.finance import balances
    from ledger.models import ApprovedExpense, AuditEvent, EventBudget, GroupItem, Revision
    from ledger.synthetic import receipt

    require(not User.objects.exists(), "Expected an empty disposable database")
    # Reuse the offline bootstrap, then run the whole workflow as the web login.

    with patch("accounts.management.commands.provision.getpass", return_value=password):
        for name in ("alder", "fern", "rowan", "sage"):
            call_command(
                "provision",
                name,
                name.title(),
                "Sample",
                name + "@example.test",
                first_admin=name == "alder",
            )
    connection.close()
    connection.settings_dict.update(
        USER="foundation_app", PASSWORD=(settings.LOCAL / "keys/app").read_text().strip()
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        require(cursor.fetchone()[0] == "foundation_app", "Unexpected identity")
    setup_test_environment()
    admin, member, reviewer, vp = User.objects.order_by("pk").filter(is_active=True)
    for account, role in [(reviewer, "finance"), (vp, "vp")]:
        change_role(admin, account=account, role=role, reason="Fictional fall term")

    def login(user):
        client = Client(HTTP_HOST="127.0.0.1")
        require(client.login(username=user.username, password=password), "Login failed")
        return client

    fern, rowan, sage = map(login, (member, reviewer, vp))

    def save(client, path, expected=302, **fields):
        page = client.get(path)
        require(page.status_code == 200, path)
        response = client.post(path, dict(ticket=page.context["ticket"], **fields))
        require(
            response.status_code == expected,
            f"{path} expected {expected}, got {response.status_code}",
        )
        return response

    for kind, fields in [
        ("fund", dict(name="Club activities", term="Fall 2026", amount="1000")),
        ("event", dict(name="Lantern workshop", term="Fall 2026", amount="500", fund=1)),
        ("category", dict(name="Materials")),
        ("category", dict(name="Printing")),
    ]:
        save(sage, f"/finance/budgets/{kind}/", reason="Fall programme", active=True, **fields)
    event = EventBudget.objects.get()

    vendors = {
        "Paper lantern kits": "Cedar Supplies",
        "Workshop posters": "North Print",
        "Personal sketchbook": "Art Corner",
        "Name labels": "Birch Labels",
        "Origami paper": "Maple Paper",
        "Bamboo frames": "Willow Crafts",
    }

    def buy(purpose, amount, *, correct=None):
        path = f"/purchases/{correct}/correct/" if correct else "/purchases/new/"
        image = receipt(
            [
                vendors[purpose],
                "2026-11-12",
                "Printing" if purpose == "Workshop posters" else "Materials",
                f"Subtotal  ${amount}.00",
                "Tax  $0.00",
                f"Total  ${amount}.00",
            ]
        )
        result = save(
            fern,
            path,
            amount=str(amount),
            event=event.pk,
            contact=member.email,
            purpose=purpose,
            images=image,
        )
        return int(result.url.split("/")[-2])

    def decide(pk, amount, approved):
        url = f"/finance/requests/{pk}/"
        purpose = Revision.objects.filter(request_id=pk).latest("pk").purpose
        save(
            rowan,
            url,
            op="forward",
            checked=True,
            merchant=vendors[purpose],
            date="2026-11-12",
            subtotal=amount,
            tax=0,
            total=amount,
            category=2 if purpose == "Workshop posters" else 1,
            note="Internal check complete",
        )
        if not approved:
            save(
                sage,
                url,
                op="reject",
                **{"message-reason": "Personal supplies are outside the event budget."},
            )
            return
        save(
            sage,
            url,
            op="approve",
            checked=True,
            fund=1,
            amount=approved,
            reason="Personal items excluded." if amount != approved else "",
        )
        return ApprovedExpense.objects.get(request_id=pk).pk

    def draft(*expenses):
        path = "/finance/payments/"
        batch = rowan.get(path).context["batches"][0]
        response = rowan.post(
            path,
            {
                "ticket": batch["ticket"],
                "expense": list(expenses),
                f"{member.pk}-method": "e_transfer",
            },
        )
        require(response.status_code == 302, "Draft failed")
        return response.url

    def step(path, op, expected=302, **fields):
        save(rowan, path, expected, op=op, **{op + "-" + k: v for k, v in fields.items()})

    def hold(path, reference, total):
        step(path, "submit", reference=reference, evidence="Submission " + reference)
        step(path, "hold", reason="Awaiting issuer breakdown", reported=total)

    def check_money(reserved, spent):
        current = balances()
        for kind, limit in (("event", 50000), ("fund", 100000)):
            require(
                current[kind, 1] == [limit, reserved, spent, limit - reserved - spent], kind
            )

    pk = buy("Paper lantern kits", 110)
    original = Revision.objects.get().images.get()
    save(
        rowan,
        f"/finance/requests/{pk}/",
        op="return",
        **{"message-reason": "Replace image 1 with the corrected invoice."},
    )
    require(buy("Paper lantern kits", 100, correct=pk) == pk, "Reference changed")
    require(fern.get(f"/receipts/images/{original.pk}/").status_code == 200, "Missing original")
    require(
        login(admin).get(f"/receipts/images/{original.pk}/").status_code == 404,
        "Private receipt exposed",
    )
    a = decide(pk, 100, 90)
    b = decide(buy("Workshop posters", 40), 40, 40)
    check_money(13000, 0)
    step(draft(a, b), "cancel", reason="Confirm payee before filing")
    group = draft(a, b)
    hold(group, "ET-101", 125)
    check_money(13000, 0)
    step(group, "resume", evidence="Issuer breakdown 101")
    split = {
        f"paid{a}": 85,
        f"why{a}": "Delivery excluded by issuer.",
        f"paid{b}": 40,
        "confirmed": True,
        "evidence": "Confirmation 101",
    }
    step(group, "close", 400, total=124, **split)
    require(not GroupItem.objects.exclude(actual_cents=None).exists(), "Partial save")
    check_money(13000, 0)
    step(group, "close", total=125, **split)
    check_money(0, 12500)
    detail = fern.get(f"/purchases/{pk}/").content
    require(
        b"Personal items" in detail
        and b"Delivery excluded" in detail
        and b"Internal check" not in detail,
        "Member history",
    )
    decide(buy("Personal sketchbook", 18), 18, 0)
    unpaid = decide(buy("Name labels", 12), 12, 12)
    refused = draft(unpaid)
    hold(refused, "ET-102", 0)
    step(
        refused,
        "close",
        total=0,
        confirmed=True,
        evidence="Refusal 102",
        reason="Final refusal",
        **{f"paid{unpaid}": 0, f"why{unpaid}": "Issuer declined labels."},
    )
    delayed = decide(buy("Origami paper", 25), 25, 25)
    hold(draft(delayed), "ET-103", 25)
    buy("Bamboo frames", 32)
    require(fern.post("/receipts/", {"images": receipt()}).status_code == 302, "Staging failed")
    check_money(2500, 12500)
    rows = list(
        csv.DictReader(StringIO(rowan.get("/finance/reports.csv").content.decode("utf-8-sig")))
    )
    require(
        len(rows) == 6
        and {r["Request"]: r["Reimbursed CAD"] for r in rows}
        == {"R-1": "85.00", "R-2": "40.00", "R-3": "", "R-4": "0.00", "R-5": "", "R-6": ""},
        "CSV mismatch",
    )
    require(AuditEvent.objects.filter(target_type="decision").count() == 5, "Decision history")
    print("Six purchases verified. CAD 167 approved, 125 paid, 25 reserved, 17 released.")


if __name__ == "__main__":
    root = Path.cwd()
    require(
        root.parent.parent == Path("/private/tmp")
        and root.parent.name.startswith("reimburse-demo.")
        and root == settings.BASE_DIR,
        "Use scripts/demo",
    )
    mode = sys.argv[1]
    if mode == "fingerprint":
        django.setup()
        fingerprint()
    elif mode == "verify" and root.name == "restore":
        django.setup()
        verify_restored_access()
    else:
        require(root.name == "live" and mode in {"check", "serve"}, "Invalid demo mode")
        password = (
            getpass("Choose a throwaway password for this run only (12+ characters): ")
            if mode == "serve"
            else token_urlsafe(24)
        )
        require(len(password) >= 12, "Choose a longer throwaway password")
        settings.DATABASES["default"].update(
            USER="foundation_owner",
            PASSWORD=(settings.LOCAL / "keys/owner").read_text().strip(),
        )
        django.setup()
        seed(password)
