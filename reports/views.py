import csv
import datetime

from django import forms
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render

from core.decorators import company_required
from core.models import FiscalYear
from ledger.models import IN_BOOKS, ZERO, Account, JournalLine

from . import services


class RangeForm(forms.Form):
    date_from = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))


class AsAtForm(forms.Form):
    date_to = forms.DateField(label="As at", widget=forms.DateInput(attrs={"type": "date"}))


def _default_range(company):
    today = datetime.date.today()
    fy = FiscalYear.for_date(company, today)
    return {"date_from": fy.start_date if fy else today.replace(month=1, day=1), "date_to": today}


def _csv(filename, header, rows):
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    w = csv.writer(resp)
    w.writerow(header)
    w.writerows(rows)
    return resp


@company_required
def index(request):
    return render(request, "reports/index.html")


@company_required
def trial_balance(request):
    initial = _default_range(request.company)
    form = AsAtForm(request.GET or None, initial=initial)
    date_to = form.cleaned_data["date_to"] if form.is_valid() else initial["date_to"]
    rows, total_dr, total_cr = services.trial_balance(request.company, date_to)
    if request.GET.get("export") == "csv":
        return _csv(f"trial_balance_{date_to}.csv", ["Code", "Account", "Debit", "Credit"],
                    [[r["account"].code, r["account"].name, r["debit"], r["credit"]] for r in rows]
                    + [["", "TOTAL", total_dr, total_cr]])
    return render(request, "reports/trial_balance.html", {
        "form": form, "date_to": date_to, "rows": rows, "total_dr": total_dr, "total_cr": total_cr,
    })


@company_required
def account_ledger(request):
    company = request.company
    initial = _default_range(company)
    accounts = Account.objects.filter(company=company, is_group=False)
    form = RangeForm(request.GET or None, initial=initial)
    rng = form.cleaned_data if form.is_valid() else initial
    account = accounts.filter(pk=request.GET.get("account")).first() if request.GET.get("account") else None
    rows, opening, closing = [], ZERO, ZERO
    if account:
        sign = 1 if account.is_debit_nature else -1
        base = JournalLine.objects.filter(account=account, entry__status__in=IN_BOOKS)
        t = base.filter(entry__date__lt=rng["date_from"]).aggregate(dr=Sum("debit"), cr=Sum("credit"))
        opening = sign * ((t["dr"] or ZERO) - (t["cr"] or ZERO))
        running = opening
        for line in base.filter(entry__date__gte=rng["date_from"], entry__date__lte=rng["date_to"]).select_related(
            "entry"
        ).order_by("entry__date", "entry__id"):
            running += sign * (line.debit - line.credit)
            rows.append({"line": line, "entry": line.entry, "balance": running})
        closing = running
    return render(request, "reports/account_ledger.html", {
        "form": form, "accounts": accounts, "account": account, "rows": rows,
        "opening": opening, "closing": closing, "rng": rng,
    })


@company_required
def profit_and_loss(request):
    initial = _default_range(request.company)
    form = RangeForm(request.GET or None, initial=initial)
    rng = form.cleaned_data if form.is_valid() else initial
    data = services.profit_and_loss(request.company, rng["date_from"], rng["date_to"])
    return render(request, "reports/profit_and_loss.html", {"form": form, "rng": rng, **data})


@company_required
def balance_sheet(request):
    initial = _default_range(request.company)
    form = AsAtForm(request.GET or None, initial=initial)
    date_to = form.cleaned_data["date_to"] if form.is_valid() else initial["date_to"]
    data = services.balance_sheet(request.company, date_to)
    return render(request, "reports/balance_sheet.html", {"form": form, "date_to": date_to, **data})
