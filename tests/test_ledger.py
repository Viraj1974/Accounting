"""Tests for the double-entry rules. Run with:  pytest"""
import datetime
from decimal import Decimal as D

import pytest
from django.core.exceptions import ValidationError

from core.models import FiscalYear, Membership
from core.services import create_company
from ledger.models import Account, JournalEntry, JournalLine
from ledger.services import Line, create_and_post, post_entry, reverse_entry
from reports import services as reports
from users.models import User

TODAY = datetime.date.today()


@pytest.fixture
def user(db):
    return User.objects.create_user("tester", password="x")


@pytest.fixture
def company(user):
    return create_company(name="Test Co", code="test", owner=user)


def acc(company, code):
    return Account.objects.get(company=company, code=code)


def post(company, user, lines, date=TODAY):
    return create_and_post(company=company, user=user, date=date, narration="test", lines=lines)


def test_new_company_gets_chart_and_fiscal_year(company):
    assert Account.objects.filter(company=company).count() > 30
    assert FiscalYear.for_date(company, TODAY) is not None


def test_balanced_entry_posts_with_number(company, user):
    e = post(company, user, [Line(acc(company, "1130"), debit=D("100")), Line(acc(company, "4100"), credit=D("100"))])
    assert e.status == JournalEntry.Status.POSTED
    assert e.number == "JV-000001"
    assert acc(company, "1130").balance() == D("100")
    assert acc(company, "4100").balance() == D("100")


def test_unbalanced_entry_rejected(company, user):
    with pytest.raises(ValidationError, match="must equal"):
        post(company, user, [Line(acc(company, "1130"), debit=D("100")), Line(acc(company, "4100"), credit=D("90"))])
    assert not JournalEntry.objects.filter(status="posted").exists()


def test_group_account_rejected(company, user):
    with pytest.raises(ValidationError, match="group account"):
        post(company, user, [Line(acc(company, "1100"), debit=D("5")), Line(acc(company, "4100"), credit=D("5"))])


def test_closed_year_rejected(company, user):
    FiscalYear.objects.filter(company=company).update(is_closed=True)
    with pytest.raises(ValidationError, match="closed"):
        post(company, user, [Line(acc(company, "1130"), debit=D("5")), Line(acc(company, "4100"), credit=D("5"))])


def test_cannot_use_other_companys_account(company, user):
    other = create_company(name="Other", code="other", owner=user)
    with pytest.raises(ValidationError, match="another company"):
        post(company, user, [Line(acc(company, "1130"), debit=D("5")), Line(acc(other, "4100"), credit=D("5"))])


def test_reversal_cancels_entry(company, user):
    e = post(company, user, [Line(acc(company, "6200"), debit=D("250")), Line(acc(company, "1130"), credit=D("250"))])
    rev = reverse_entry(e, user)
    e.refresh_from_db()
    assert e.status == JournalEntry.Status.REVERSED
    assert rev.reversal_of == e
    assert acc(company, "6200").balance() == 0
    assert acc(company, "1130").balance() == 0


def test_draft_not_in_balances_until_posted(company, user):
    e = JournalEntry.objects.create(company=company, date=TODAY, narration="draft", created_by=user)
    JournalLine.objects.create(entry=e, account=acc(company, "1110"), debit=D("10"))
    JournalLine.objects.create(entry=e, account=acc(company, "4100"), credit=D("10"))
    assert acc(company, "1110").balance() == 0
    post_entry(e, user)
    assert acc(company, "1110").balance() == D("10")


def test_reports_balance(company, user):
    post(company, user, [Line(acc(company, "1130"), debit=D("1000")), Line(acc(company, "3100"), credit=D("1000"))])
    post(company, user, [Line(acc(company, "1130"), debit=D("300")), Line(acc(company, "4100"), credit=D("300"))])
    post(company, user, [Line(acc(company, "6200"), debit=D("120.50")), Line(acc(company, "1130"), credit=D("120.50"))])
    rows, dr, cr = reports.trial_balance(company, TODAY)
    assert dr == cr == D("1300")
    pl = reports.profit_and_loss(company, None, TODAY)
    assert pl["net_profit"] == D("179.50")
    bs = reports.balance_sheet(company, TODAY)
    assert bs["total_assets"] == bs["total_equity_and_liabilities"] == D("1179.50")


def test_companies_are_isolated_in_views(client, company, user):
    other_user = User.objects.create_user("other", password="x")
    other = create_company(name="Other", code="other", owner=other_user)
    e = post(other, other_user, [Line(acc(other, "1130"), debit=D("5")), Line(acc(other, "4100"), credit=D("5"))])
    client.force_login(user)
    assert client.get("/").status_code == 200
    # user cannot open another company's entry, nor switch into it
    assert client.get(f"/ledger/entries/{e.pk}/").status_code == 404
    assert client.post(f"/companies/{other.pk}/switch/").status_code == 404


def test_viewer_cannot_post(client, company):
    viewer = User.objects.create_user("viewer", password="x")
    Membership.objects.create(user=viewer, company=company, role=Membership.Role.VIEWER)
    client.force_login(viewer)
    assert client.get("/cashbook/new/payment/").status_code == 403
    assert client.get("/cashbook/").status_code == 200


def test_cash_receipt_via_view(client, company, user):
    client.force_login(user)
    resp = client.post("/cashbook/new/receipt/", {
        "date": TODAY.isoformat(), "cash_account": acc(company, "1110").pk,
        "counter_account": acc(company, "4100").pk, "amount": "1500.00", "narration": "Cash sale",
    })
    assert resp.status_code == 302
    e = JournalEntry.objects.get(company=company)
    assert e.number == "RV-000001"
    assert acc(company, "1110").balance() == D("1500")


def test_admin_creates_company_with_chart(client, db):
    admin = User.objects.create_superuser("boss", password="x")
    client.force_login(admin)
    data = {
        "name": "New Client", "code": "newc", "base_currency": "LKR", "fiscal_year_start_month": "4", "is_active": "on",
        "memberships-TOTAL_FORMS": "1", "memberships-INITIAL_FORMS": "0",
        "memberships-0-user": admin.pk, "memberships-0-role": "admin",
        "fiscalyear_set-TOTAL_FORMS": "0", "fiscalyear_set-INITIAL_FORMS": "0",  # noqa: E501
    }
    resp = client.post("/admin/core/company/add/", data)
    assert resp.status_code == 302, resp.content[:3000]
    from core.models import Company
    c = Company.objects.get(code="newc")
    assert Account.objects.filter(company=c).count() > 30
    assert c.memberships.count() == 1


def test_journal_form_via_view(client, company, user):
    client.force_login(user)
    data = {
        "date": TODAY.isoformat(), "voucher_type": "JV", "narration": "Accrual", "reference": "", "post": "1",
        "lines-TOTAL_FORMS": "3", "lines-INITIAL_FORMS": "0", "lines-MIN_NUM_FORMS": "0", "lines-MAX_NUM_FORMS": "1000",
        "lines-0-account": acc(company, "6300").pk, "lines-0-debit": "75", "lines-0-credit": "",
        "lines-1-account": acc(company, "2120").pk, "lines-1-debit": "", "lines-1-credit": "75",
        "lines-2-account": "", "lines-2-debit": "", "lines-2-credit": "",
    }
    resp = client.post("/ledger/entries/new/", data)
    assert resp.status_code == 302, resp.content
    assert JournalEntry.objects.get(company=company).status == "posted"
