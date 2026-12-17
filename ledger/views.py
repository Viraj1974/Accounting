from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.decorators import can_post_required, company_required

from . import services
from .forms import AccountForm, JournalEntryForm, JournalLineFormSet
from .models import Account, AccountType, JournalEntry


@company_required
def account_list(request):
    accounts = Account.objects.filter(company=request.company).select_related("parent")
    groups = []
    for value, label in AccountType.choices:
        groups.append((label, [a for a in accounts if a.account_type == value]))
    return render(request, "ledger/account_list.html", {"groups": groups})


@can_post_required
def account_edit(request, pk=None):
    account = get_object_or_404(Account, pk=pk, company=request.company) if pk else None
    form = AccountForm(request.POST or None, instance=account, company=request.company)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.company = request.company
        obj.save()
        messages.success(request, f"Account {obj} saved.")
        return redirect("ledger:account_list")
    return render(request, "ledger/account_form.html", {"form": form, "account": account})


@company_required
def entry_list(request):
    qs = JournalEntry.objects.filter(company=request.company).select_related("created_by")
    status = request.GET.get("status")
    vtype = request.GET.get("type")
    q = request.GET.get("q")
    if status:
        qs = qs.filter(status=status)
    if vtype:
        qs = qs.filter(voucher_type=vtype)
    if q:
        qs = qs.filter(narration__icontains=q) | qs.filter(number__icontains=q) | qs.filter(reference__icontains=q)
    page = Paginator(qs.prefetch_related("lines"), 25).get_page(request.GET.get("page"))
    return render(request, "ledger/entry_list.html", {
        "page": page, "statuses": JournalEntry.Status.choices, "types": JournalEntry.VoucherType.choices,
    })


@company_required
def entry_detail(request, pk):
    entry = get_object_or_404(
        JournalEntry.objects.select_related("posted_by", "created_by"), pk=pk, company=request.company
    )
    return render(request, "ledger/entry_detail.html", {"entry": entry, "lines": entry.lines.select_related("account")})


@can_post_required
def entry_edit(request, pk=None):
    entry = get_object_or_404(JournalEntry, pk=pk, company=request.company) if pk else None
    if entry and not entry.is_editable:
        messages.error(request, "Posted entries cannot be edited. Reverse it instead.")
        return redirect("ledger:entry_detail", pk=entry.pk)

    form = JournalEntryForm(request.POST or None, instance=entry)
    formset = JournalLineFormSet(request.POST or None, instance=entry, company=request.company)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        obj = form.save(commit=False)
        obj.company = request.company
        if not obj.pk:
            obj.created_by = request.user
        obj.save()
        formset.instance = obj
        formset.save()
        if "post" in request.POST:
            try:
                services.post_entry(obj, request.user)
                messages.success(request, f"Entry posted as {JournalEntry.objects.get(pk=obj.pk).number}.")
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
                return redirect("ledger:entry_edit", pk=obj.pk)
        else:
            messages.success(request, "Draft saved.")
        return redirect("ledger:entry_detail", pk=obj.pk)
    return render(request, "ledger/entry_form.html", {"form": form, "formset": formset, "entry": entry})


@require_POST
@can_post_required
def entry_post(request, pk):
    entry = get_object_or_404(JournalEntry, pk=pk, company=request.company)
    try:
        entry = services.post_entry(entry, request.user)
        messages.success(request, f"Entry posted as {entry.number}.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("ledger:entry_detail", pk=pk)


@require_POST
@can_post_required
def entry_reverse(request, pk):
    entry = get_object_or_404(JournalEntry, pk=pk, company=request.company)
    try:
        rev = services.reverse_entry(entry, request.user)
        messages.success(request, f"{entry.number} reversed by {rev.number}.")
        return redirect("ledger:entry_detail", pk=rev.pk)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return redirect("ledger:entry_detail", pk=pk)


@require_POST
@can_post_required
def entry_delete(request, pk):
    entry = get_object_or_404(JournalEntry, pk=pk, company=request.company)
    if not entry.is_editable:
        messages.error(request, "Only drafts can be deleted.")
        return redirect("ledger:entry_detail", pk=pk)
    entry.delete()
    messages.success(request, "Draft deleted.")
    return redirect("ledger:entry_list")
