import datetime

from django import forms
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ledger.models import Account, JournalEntry

from .decorators import company_required
from .middleware import SESSION_KEY
from .models import Company, FiscalYear, Membership
from .services import create_company


@login_required
def select_company(request):
    memberships = request.user.memberships.select_related("company").filter(company__is_active=True)
    return render(request, "core/select_company.html", {"memberships": memberships})


@require_POST
@login_required
def switch_company(request, pk):
    membership = get_object_or_404(Membership, user=request.user, company_id=pk, company__is_active=True)
    request.session[SESSION_KEY] = membership.company_id
    messages.info(request, f"Now working in {membership.company}.")
    return redirect("core:dashboard")


@company_required
def dashboard(request):
    company = request.company
    today = datetime.date.today()
    fy = FiscalYear.for_date(company, today)
    cash_accounts = [
        (a, a.balance())
        for a in Account.objects.filter(Q(is_bank=True) | Q(is_cash=True), company=company, is_group=False)
    ]
    income = expenses = 0
    if fy:
        for a in Account.objects.filter(company=company, is_group=False, account_type__in=["INCOME", "EXPENSE"]):
            bal = a.balance(date_from=fy.start_date, date_to=fy.end_date)
            if a.account_type == "INCOME":
                income += bal
            else:
                expenses += bal
    entries = JournalEntry.objects.filter(company=company)
    return render(request, "core/dashboard.html", {
        "fiscal_year": fy,
        "cash_accounts": cash_accounts,
        "cash_total": sum(b for _, b in cash_accounts),
        "income": income,
        "expenses": expenses,
        "profit": income - expenses,
        "recent": entries.exclude(status="draft")[:8],
        "draft_count": entries.filter(status="draft").count(),
    })


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ["name", "code", "legal_name", "tax_number", "address", "phone", "email",
                  "base_currency", "fiscal_year_start_month"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}


@staff_member_required
def company_new(request):
    """Practice owners (staff users) create client companies here."""
    form = CompanyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        company = create_company(owner=request.user, **data)
        request.session[SESSION_KEY] = company.pk
        messages.success(request, f"{company} created with a default chart of accounts.")
        return redirect("core:dashboard")
    return render(request, "core/company_form.html", {"form": form})


@staff_member_required
def company_list(request):
    companies = Company.objects.annotate(users=Count("memberships"))
    return render(request, "core/company_list.html", {"companies": companies})
