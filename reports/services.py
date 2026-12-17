"""Report calculations. Reports only READ posted ledger lines."""
from django.db.models import Sum

from ledger.models import IN_BOOKS, ZERO, Account, AccountType, JournalLine


def account_totals(company, date_to=None, date_from=None):
    """{account_id: (debit_total, credit_total)} for posted lines in the range."""
    lines = JournalLine.objects.filter(entry__company=company, entry__status__in=IN_BOOKS)
    if date_from:
        lines = lines.filter(entry__date__gte=date_from)
    if date_to:
        lines = lines.filter(entry__date__lte=date_to)
    rows = lines.values("account_id").annotate(dr=Sum("debit"), cr=Sum("credit"))
    return {r["account_id"]: (r["dr"] or ZERO, r["cr"] or ZERO) for r in rows}


def trial_balance(company, date_to):
    totals = account_totals(company, date_to=date_to)
    rows, total_dr, total_cr = [], ZERO, ZERO
    for acc in Account.objects.filter(company=company, is_group=False):
        dr, cr = totals.get(acc.pk, (ZERO, ZERO))
        net = dr - cr
        if net == 0:
            continue
        row = {"account": acc, "debit": net if net > 0 else ZERO, "credit": -net if net < 0 else ZERO}
        total_dr += row["debit"]
        total_cr += row["credit"]
        rows.append(row)
    return rows, total_dr, total_cr


def _section(company, types, totals):
    """Rows of accounts with their normal-side balance, grouped under their top-level group."""
    rows, total = [], ZERO
    for acc in Account.objects.filter(company=company, is_group=False, account_type__in=types).select_related("parent"):
        dr, cr = totals.get(acc.pk, (ZERO, ZERO))
        bal = dr - cr if acc.is_debit_nature else cr - dr
        if bal == 0:
            continue
        rows.append({"account": acc, "group": acc.parent.name if acc.parent else "", "amount": bal})
        total += bal
    return rows, total


def profit_and_loss(company, date_from, date_to):
    totals = account_totals(company, date_to=date_to, date_from=date_from)
    income, total_income = _section(company, [AccountType.INCOME], totals)
    expenses, total_expenses = _section(company, [AccountType.EXPENSE], totals)
    return {
        "income": income, "total_income": total_income,
        "expenses": expenses, "total_expenses": total_expenses,
        "net_profit": total_income - total_expenses,
    }


def balance_sheet(company, date_to):
    totals = account_totals(company, date_to=date_to)
    assets, total_assets = _section(company, [AccountType.ASSET], totals)
    liabilities, total_liabilities = _section(company, [AccountType.LIABILITY], totals)
    equity, total_equity = _section(company, [AccountType.EQUITY], totals)
    # Income/expenses not yet closed to retained earnings appear as current profit.
    pl = profit_and_loss(company, None, date_to)
    return {
        "assets": assets, "total_assets": total_assets,
        "liabilities": liabilities, "total_liabilities": total_liabilities,
        "equity": equity, "total_equity": total_equity,
        "current_profit": pl["net_profit"],
        "total_equity_with_profit": total_equity + pl["net_profit"],
        "total_equity_and_liabilities": total_liabilities + total_equity + pl["net_profit"],
    }
