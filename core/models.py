"""Core: companies (clients), who may access them, fiscal years and numbering.

Every business record in other apps carries a `company` foreign key
(via CompanyScopedModel), so each client's books are kept separate.
"""
from django.conf import settings
from django.db import models, transaction
from simple_history.models import HistoricalRecords


class Company(models.Model):
    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=20, unique=True, help_text="Short unique code, e.g. ABC")
    legal_name = models.CharField(max_length=200, blank=True)
    tax_number = models.CharField("Tax / VAT number", max_length=50, blank=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    base_currency = models.CharField(max_length=3, default="LKR")
    fiscal_year_start_month = models.PositiveSmallIntegerField(
        default=4, help_text="1 = January ... 4 = April"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class Membership(models.Model):
    """Links a user to a company with a role. A user may belong to several companies."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Company admin"
        ACCOUNTANT = "accountant", "Accountant"
        VIEWER = "viewer", "Viewer (read only)"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ACCOUNTANT)

    class Meta:
        unique_together = [("user", "company")]

    def __str__(self):
        return f"{self.user} @ {self.company} ({self.get_role_display()})"

    @property
    def can_post(self):
        return self.role in (self.Role.ADMIN, self.Role.ACCOUNTANT)


class CompanyScopedModel(models.Model):
    """Abstract base for every record that belongs to one company."""

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="%(class)s_set")

    class Meta:
        abstract = True


class FiscalYear(CompanyScopedModel):
    name = models.CharField(max_length=20, help_text="e.g. 2026/27")
    start_date = models.DateField()
    end_date = models.DateField()
    is_closed = models.BooleanField(
        default=False, help_text="Closed years are locked: no entries can be posted into them."
    )

    class Meta:
        ordering = ["-start_date"]
        unique_together = [("company", "name")]

    def __str__(self):
        return self.name

    @classmethod
    def for_date(cls, company, date):
        return cls.objects.filter(company=company, start_date__lte=date, end_date__gte=date).first()


class NumberSequence(CompanyScopedModel):
    """Gap-free document numbers per company and prefix (JV-000001, RV-000001, ...)."""

    prefix = models.CharField(max_length=10)
    next_number = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = [("company", "prefix")]

    @classmethod
    def next(cls, company, prefix):
        with transaction.atomic():
            seq, _ = cls.objects.select_for_update().get_or_create(company=company, prefix=prefix)
            number = seq.next_number
            seq.next_number += 1
            seq.save(update_fields=["next_number"])
        return f"{prefix}-{number:06d}"
