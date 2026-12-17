"""Cash book: a view over ledger lines on bank/cash accounts.

Receipts, payments and contra transfers are saved as posted journal
entries through ledger.services. The cash book keeps no balances of its own.
"""
import datetime

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from core.decorators import can_post_required, company_required
from core.models import FiscalYear
from ledger.models import IN_BOOKS, ZERO, Account, JournalEntry, JournalLine
from ledger.services import Line, create_and_post

from .forms import CashBookFilterForm, CashVoucherForm

VOUCHER_TYPE = {
    "receipt": JournalEntry.VoucherType.RECEIPT,
    "payment": JournalEntry.VoucherType.PAYMENT,
    "contra": JournalEntry.VoucherType.CONTRA,
}
TITLES = {"receipt": "New receipt", "payment": "New payment", "contra": "Bank / cash transfer"}


def _book_lines(account):
    return JournalLine.objects.filter(account=account, entry__status__in=IN_BOOKS)


def _opening(account, date_from):
    t = _book_lines(account).filter(entry__date__lt=date_from).aggregate(dr=Sum("debit"), cr=Sum("credit"))
    return (t["dr"] or ZERO) - (t["cr"] or ZERO)


@company_required
def cash_book(request):
    company = request.company
    today = datetime.date.today()
    fy = FiscalYear.for_date(company, today)
    initial = {"date_from": fy.start_date if fy else today.replace(day=1), "date_to": today}
    first = Account.objects.filter(company=company, is_group=False, is_bank=True).first()
    if first:
        initial["account"] = first
    form = CashBookFilterForm(request.GET or None, initial=initial, company=company)
    params = form.cleaned_data if form.is_valid() else initial
    account = params.get("account")
    rows, opening, closing = [], ZERO, ZERO
    if account:
        opening = _opening(account, params["date_from"])
        running = opening
        lines = (
            _book_lines(account)
            .filter(entry__date__gte=params["date_from"], entry__date__lte=params["date_to"])
            .select_related("entry")
            .order_by("entry__date", "entry__id")
        )
        for line in lines:
            running += line.debit - line.credit
            others = [l.account for l in line.entry.lines.all() if l.pk != line.pk]
            rows.append({"line": line, "entry": line.entry, "balance": running, "others": others})
        closing = running
    return render(request, "cashbook/cash_book.html", {
        "form": form, "account": account, "rows": rows, "opening": opening, "closing": closing,
        "params": params,
    })


@can_post_required
def voucher_new(request, kind):
    if kind not in VOUCHER_TYPE:
        raise Http404
    form = CashVoucherForm(request.POST or None, company=request.company, kind=kind)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        cash, other, amount = d["cash_account"], d["counter_account"], d["amount"]
        if kind == "receipt":
            lines = [Line(cash, debit=amount), Line(other, credit=amount)]
        else:  # payment from cash, or transfer out of cash into other
            lines = [Line(other, debit=amount), Line(cash, credit=amount)]
        try:
            entry = create_and_post(
                company=request.company, user=request.user, date=d["date"], narration=d["narration"],
                lines=lines, voucher_type=VOUCHER_TYPE[kind], reference=d["reference"], payee=d["payee"],
                source="cashbook",
            )
        except ValidationError as e:
            form.add_error(None, e)
        else:
            messages.success(request, f"{entry.get_voucher_type_display()} {entry.number} posted.")
            if "add_another" in request.POST:
                return redirect("cashbook:voucher_new", kind=kind)
            return redirect("ledger:entry_detail", pk=entry.pk)
    return render(request, "cashbook/voucher_form.html", {"form": form, "kind": kind, "title": TITLES[kind]})


@company_required
def reconcile(request, account_id=None):
    company = request.company
    banks = Account.objects.filter(company=company, is_group=False, is_bank=True)
    account = get_object_or_404(banks, pk=account_id) if account_id else banks.first()
    if account is None:
        messages.info(request, "Create a bank account first (tick 'Is bank' on an account).")
        return redirect("ledger:account_list")

    statement_date = request.POST.get("statement_date") or request.GET.get("statement_date") or str(datetime.date.today())
    statement_date = datetime.date.fromisoformat(statement_date)

    if request.method == "POST":
        if not request.membership.can_post:
            messages.error(request, "Your role is read-only.")
            return redirect("cashbook:reconcile_account", account_id=account.pk)
        ids = [int(i) for i in request.POST.getlist("cleared")]
        lines = _book_lines(account).filter(entry__company=company)
        lines.filter(pk__in=ids, reconciled_on__isnull=True).update(reconciled_on=statement_date)
        unclear = request.POST.getlist("unclear")
        if unclear:
            lines.filter(pk__in=[int(i) for i in unclear]).update(reconciled_on=None)
        messages.success(request, "Reconciliation saved.")
        return redirect(f"{request.path}?statement_date={statement_date}")

    all_lines = _book_lines(account).filter(entry__date__lte=statement_date)
    t = all_lines.aggregate(dr=Sum("debit"), cr=Sum("credit"))
    book_balance = (t["dr"] or ZERO) - (t["cr"] or ZERO)
    c = all_lines.filter(reconciled_on__isnull=False).aggregate(dr=Sum("debit"), cr=Sum("credit"))
    cleared_balance = (c["dr"] or ZERO) - (c["cr"] or ZERO)
    pending = all_lines.filter(reconciled_on__isnull=True).select_related("entry").order_by("entry__date")
    recent = (
        all_lines.filter(reconciled_on__isnull=False).select_related("entry").order_by("-reconciled_on", "-entry__date")[:20]
    )
    return render(request, "cashbook/reconcile.html", {
        "account": account, "banks": banks, "statement_date": statement_date, "pending": pending,
        "recent": recent, "book_balance": book_balance, "cleared_balance": cleared_balance,
    })
