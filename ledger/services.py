"""The ONLY way to put entries into the ledger.

Other modules call `create_and_post()` (or `post_entry()` for a draft)
instead of writing JournalEntry/JournalLine rows themselves. This keeps the
double-entry rules in one place.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.models import FiscalYear, NumberSequence

from .models import ZERO, Account, JournalEntry, JournalLine


@dataclass
class Line:
    account: Account
    debit: Decimal = ZERO
    credit: Decimal = ZERO
    description: str = ""


def validate_entry(entry):
    lines = list(entry.lines.select_related("account"))
    errors = []
    if len(lines) < 2:
        errors.append("An entry needs at least two lines.")
    total_dr = sum((l.debit for l in lines), ZERO)
    total_cr = sum((l.credit for l in lines), ZERO)
    if total_dr != total_cr:
        errors.append(f"Debits ({total_dr:,.2f}) must equal credits ({total_cr:,.2f}).")
    if total_dr == ZERO:
        errors.append("Entry total cannot be zero.")
    for l in lines:
        if l.account.company_id != entry.company_id:
            errors.append(f"Account {l.account} belongs to another company.")
        if l.account.is_group:
            errors.append(f"{l.account} is a group account and cannot be posted to.")
        if not l.account.is_active:
            errors.append(f"{l.account} is inactive.")
    fy = FiscalYear.for_date(entry.company, entry.date)
    if fy is None:
        errors.append(f"No fiscal year is set up for {entry.date:%d %b %Y}.")
    elif fy.is_closed:
        errors.append(f"Fiscal year {fy} is closed. Entries cannot be posted into it.")
    if errors:
        raise ValidationError(errors)


@transaction.atomic
def post_entry(entry, user):
    entry = JournalEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.status != JournalEntry.Status.DRAFT:
        raise ValidationError("Only draft entries can be posted.")
    validate_entry(entry)
    entry.number = NumberSequence.next(entry.company, entry.voucher_type)
    entry.status = JournalEntry.Status.POSTED
    entry.posted_by = user
    entry.posted_at = timezone.now()
    entry.save()
    return entry


@transaction.atomic
def create_and_post(*, company, user, date, narration, lines, voucher_type=JournalEntry.VoucherType.JOURNAL,
                    reference="", payee="", source=""):
    """Create an entry from a list of `Line` and post it in one step."""
    entry = JournalEntry.objects.create(
        company=company, date=date, narration=narration, voucher_type=voucher_type,
        reference=reference, payee=payee, source=source, created_by=user,
    )
    for ln in lines:
        JournalLine.objects.create(
            entry=entry, account=ln.account, debit=ln.debit or ZERO, credit=ln.credit or ZERO,
            description=ln.description,
        )
    return post_entry(entry, user)


@transaction.atomic
def reverse_entry(entry, user, date=None, narration=None):
    """Posted entries are never edited or deleted. They are cancelled by a mirror-image entry."""
    entry = JournalEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.status != JournalEntry.Status.POSTED:
        raise ValidationError("Only posted entries can be reversed.")
    reversal = create_and_post(
        company=entry.company,
        user=user,
        date=date or entry.date,
        narration=narration or f"Reversal of {entry.number}: {entry.narration}",
        voucher_type=JournalEntry.VoucherType.JOURNAL,
        reference=entry.number,
        source=f"reversal:{entry.pk}",
        lines=[Line(l.account, debit=l.credit, credit=l.debit, description=l.description) for l in entry.lines.all()],
    )
    reversal.reversal_of = entry
    reversal.save(update_fields=["reversal_of"])
    entry.status = JournalEntry.Status.REVERSED
    entry.save(update_fields=["status"])
    return reversal
