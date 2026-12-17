import datetime

from django.db import transaction

from .coa_template import DEFAULT_CHART
from .models import Company, FiscalYear, Membership


def fiscal_year_bounds(start_month, for_date):
    """Return (start, end) of the fiscal year containing `for_date`."""
    year = for_date.year if for_date.month >= start_month else for_date.year - 1
    start = datetime.date(year, start_month, 1)
    end = datetime.date(year + 1, start_month, 1) - datetime.timedelta(days=1)
    return start, end


@transaction.atomic
def create_company(*, name, code, owner=None, **fields):
    """Create a company with its default chart of accounts and current fiscal year."""
    company = Company.objects.create(name=name, code=code, **fields)
    setup_company_defaults(company)
    if owner is not None:
        Membership.objects.create(user=owner, company=company, role=Membership.Role.ADMIN)
    return company


def setup_company_defaults(company):
    """Default chart of accounts and the current fiscal year for a new company."""
    from ledger.models import Account

    by_code = {}
    for acc_code, acc_name, acc_type, parent_code, is_group, flags in DEFAULT_CHART:
        by_code[acc_code] = Account.objects.create(
            company=company,
            code=acc_code,
            name=acc_name,
            account_type=acc_type,
            parent=by_code.get(parent_code),
            is_group=is_group,
            **flags,
        )

    start, end = fiscal_year_bounds(company.fiscal_year_start_month, datetime.date.today())
    label = f"{start.year}" if start.year == end.year else f"{start.year}/{str(end.year)[-2:]}"
    FiscalYear.objects.create(company=company, name=label, start_date=start, end_date=end)
