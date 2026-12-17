"""Create two demo client companies, users and sample transactions.

    python manage.py seed_demo

Safe to run once on an empty database. Passwords are printed at the end
and are for local testing only.
"""
import datetime
from decimal import Decimal as D

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Company, FiscalYear, Membership
from core.services import create_company
from ledger.models import Account, JournalEntry
from ledger.services import Line, create_and_post
from users.models import User

DEMO_PASSWORD = "demo12345"


class Command(BaseCommand):
    help = "Create demo companies, users and transactions for local testing."

    @transaction.atomic
    def handle(self, *args, **options):
        if Company.objects.filter(code__in=["abc", "xyz"]).exists():
            self.stdout.write(self.style.WARNING("Demo data already exists. Nothing done."))
            return

        owner, created = User.objects.get_or_create(
            username="admin", defaults={"is_staff": True, "is_superuser": True, "first_name": "Practice", "last_name": "Owner"}
        )
        if created:
            owner.set_password(DEMO_PASSWORD)
            owner.save()

        abc = create_company(name="ABC Traders (Pvt) Ltd", code="abc", owner=owner)
        xyz = create_company(name="XYZ Services", code="xyz", owner=owner)

        clerk = User.objects.create_user("abc_clerk", password=DEMO_PASSWORD, first_name="ABC", last_name="Clerk")
        Membership.objects.create(user=clerk, company=abc, role=Membership.Role.ACCOUNTANT)
        viewer = User.objects.create_user("xyz_viewer", password=DEMO_PASSWORD, first_name="XYZ", last_name="Owner")
        Membership.objects.create(user=viewer, company=xyz, role=Membership.Role.VIEWER)

        self._transactions(abc, owner)
        self._transactions(xyz, owner, scale=D("0.4"))

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  admin       / {DEMO_PASSWORD}  (superuser, both companies)")
        self.stdout.write(f"  abc_clerk   / {DEMO_PASSWORD}  (accountant, ABC only)")
        self.stdout.write(f"  xyz_viewer  / {DEMO_PASSWORD}  (read-only, XYZ only)")

    def _transactions(self, company, user, scale=D("1")):
        acc = {a.code: a for a in Account.objects.filter(company=company)}
        fy_start = FiscalYear.objects.filter(company=company).first().start_date
        today = datetime.date.today()

        def d(days):
            return min(fy_start + datetime.timedelta(days=days), today)

        def amt(x):
            return (D(x) * scale).quantize(D("0.01"))

        V = JournalEntry.VoucherType
        post = lambda date, narr, lines, vt=V.JOURNAL, ref="", payee="": create_and_post(  # noqa: E731
            company=company, user=user, date=date, narration=narr, lines=lines, voucher_type=vt,
            reference=ref, payee=payee, source="seed_demo",
        )

        post(d(0), "Opening balances", [
            Line(acc["1130"], debit=amt(1500000)),
            Line(acc["1110"], debit=amt(50000)),
            Line(acc["1520"], debit=amt(350000)),
            Line(acc["3100"], credit=amt(1900000)),
        ], vt=V.OPENING)
        post(d(3), "Cash sales", [Line(acc["1110"], debit=amt(85000)), Line(acc["4100"], credit=amt(85000))], V.RECEIPT)
        post(d(5), "Office rent - month 1", [Line(acc["6200"], debit=amt(120000)), Line(acc["1130"], credit=amt(120000))],
             V.PAYMENT, ref="CHQ 100231", payee="City Properties")
        post(d(8), "Deposit cash to bank", [Line(acc["1130"], debit=amt(60000)), Line(acc["1110"], credit=amt(60000))], V.CONTRA)
        post(d(12), "Service income - invoice 001", [Line(acc["1130"], debit=amt(240000)), Line(acc["4200"], credit=amt(240000))],
             V.RECEIPT, ref="INV-001")
        post(d(15), "Electricity bill", [Line(acc["6300"], debit=amt(18500)), Line(acc["1130"], credit=amt(18500))],
             V.PAYMENT, ref="CHQ 100232", payee="Electricity Board")
        post(d(20), "Staff salaries", [Line(acc["6100"], debit=amt(310000)), Line(acc["1130"], credit=amt(310000))],
             V.PAYMENT, ref="Bank transfer")
        post(d(22), "Bank charges", [Line(acc["6800"], debit=amt(1250)), Line(acc["1130"], credit=amt(1250))], V.PAYMENT)
