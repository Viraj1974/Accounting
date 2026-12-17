"""General ledger: the single source of truth.

Every module (cash book, fixed assets, stock, tax...) records its effect
by creating a JournalEntry and posting it through `ledger.services`.
Reports read only from posted JournalLines.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q, Sum
from simple_history.models import HistoricalRecords

from core.models import CompanyScopedModel

ZERO = Decimal("0.00")
# Statuses whose lines count in balances. A reversed entry stays in the books;
# its reversing entry cancels it out, leaving a clear audit trail.
IN_BOOKS = ("posted", "reversed")


class AccountType(models.TextChoices):
    ASSET = "ASSET", "Asset"
    LIABILITY = "LIABILITY", "Liability"
    EQUITY = "EQUITY", "Equity"
    INCOME = "INCOME", "Income"
    EXPENSE = "EXPENSE", "Expense"


DEBIT_NATURE = {AccountType.ASSET, AccountType.EXPENSE}


class Account(CompanyScopedModel):
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    account_type = models.CharField(max_length=10, choices=AccountType.choices)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children",
        limit_choices_to={"is_group": True},
    )
    is_group = models.BooleanField(default=False, help_text="Group accounts hold sub-accounts and cannot be posted to.")
    is_bank = models.BooleanField(default=False)
    is_cash = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    description = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["code"]
        unique_together = [("company", "code")]

    def __str__(self):
        return f"{self.code} - {self.name}"

    @property
    def is_debit_nature(self):
        return self.account_type in DEBIT_NATURE

    @property
    def is_cashbook(self):
        return self.is_bank or self.is_cash

    @property
    def depth(self):
        d, p = 0, self.parent
        while p is not None:
            d, p = d + 1, p.parent
        return d

    def balance(self, date_to=None, date_from=None):
        """Signed balance of posted lines: positive = normal side (Dr for assets/expenses)."""
        lines = JournalLine.objects.filter(account=self, entry__status__in=IN_BOOKS)
        if date_to:
            lines = lines.filter(entry__date__lte=date_to)
        if date_from:
            lines = lines.filter(entry__date__gte=date_from)
        totals = lines.aggregate(dr=Sum("debit"), cr=Sum("credit"))
        dr, cr = totals["dr"] or ZERO, totals["cr"] or ZERO
        return dr - cr if self.is_debit_nature else cr - dr


class JournalEntry(CompanyScopedModel):
    class VoucherType(models.TextChoices):
        JOURNAL = "JV", "Journal voucher"
        RECEIPT = "RV", "Receipt voucher"
        PAYMENT = "PV", "Payment voucher"
        CONTRA = "CV", "Contra (bank/cash transfer)"
        OPENING = "OB", "Opening balance"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"
        REVERSED = "reversed", "Reversed"

    number = models.CharField(max_length=20, blank=True, help_text="Assigned when posted")
    date = models.DateField()
    voucher_type = models.CharField(max_length=2, choices=VoucherType.choices, default=VoucherType.JOURNAL)
    narration = models.CharField(max_length=255)
    reference = models.CharField(max_length=100, blank=True, help_text="Cheque no., invoice no., etc.")
    payee = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # Where the entry came from, e.g. "cashbook", "fixed_assets:12". Lets modules trace their postings.
    source = models.CharField(max_length=100, blank=True)
    reversal_of = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversed_by"
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    posted_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name_plural = "journal entries"
        constraints = [
            models.UniqueConstraint(
                fields=["company", "number"], condition=~Q(number=""), name="unique_entry_number_per_company"
            )
        ]
        indexes = [models.Index(fields=["company", "date"])]

    def __str__(self):
        return self.number or f"Draft #{self.pk}"

    @property
    def total_debit(self):
        return sum((l.debit for l in self.lines.all()), ZERO)

    @property
    def total_credit(self):
        return sum((l.credit for l in self.lines.all()), ZERO)

    @property
    def is_balanced(self):
        return self.total_debit == self.total_credit

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="lines")
    description = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=ZERO)
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=ZERO)
    # Bank reconciliation: date the line appeared on the bank statement.
    reconciled_on = models.DateField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(debit__gte=0) & Q(credit__gte=0), name="line_amounts_not_negative"
            ),
            models.CheckConstraint(
                condition=(Q(debit=0) & Q(credit__gt=0)) | (Q(debit__gt=0) & Q(credit=0)),
                name="line_is_debit_xor_credit",
            ),
        ]

    def __str__(self):
        return f"{self.account.code} Dr {self.debit} Cr {self.credit}"
