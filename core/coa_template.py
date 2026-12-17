"""Default chart of accounts created for every new company.

Format: (code, name, type, parent_code, is_group, flags)
Edit this list to suit your practice; it is only used when a company is created.
"""

DEFAULT_CHART = [
    # Assets
    ("1000", "Assets", "ASSET", None, True, {}),
    ("1100", "Current Assets", "ASSET", "1000", True, {}),
    ("1110", "Cash in Hand", "ASSET", "1100", False, {"is_cash": True}),
    ("1120", "Petty Cash", "ASSET", "1100", False, {"is_cash": True}),
    ("1130", "Bank - Current Account", "ASSET", "1100", False, {"is_bank": True}),
    ("1140", "Bank - Savings Account", "ASSET", "1100", False, {"is_bank": True}),
    ("1200", "Trade Debtors", "ASSET", "1100", False, {}),
    ("1300", "Inventory", "ASSET", "1100", False, {}),
    ("1400", "Prepayments", "ASSET", "1100", False, {}),
    ("1450", "Input VAT Receivable", "ASSET", "1100", False, {}),
    ("1500", "Non-Current Assets", "ASSET", "1000", True, {}),
    ("1510", "Furniture & Fittings", "ASSET", "1500", False, {}),
    ("1520", "Office Equipment", "ASSET", "1500", False, {}),
    ("1530", "Motor Vehicles", "ASSET", "1500", False, {}),
    ("1590", "Accumulated Depreciation", "ASSET", "1500", False, {}),
    # Liabilities
    ("2000", "Liabilities", "LIABILITY", None, True, {}),
    ("2100", "Current Liabilities", "LIABILITY", "2000", True, {}),
    ("2110", "Trade Creditors", "LIABILITY", "2100", False, {}),
    ("2120", "Accrued Expenses", "LIABILITY", "2100", False, {}),
    ("2130", "Output VAT Payable", "LIABILITY", "2100", False, {}),
    ("2140", "Income Tax Payable", "LIABILITY", "2100", False, {}),
    ("2500", "Non-Current Liabilities", "LIABILITY", "2000", True, {}),
    ("2510", "Bank Loans", "LIABILITY", "2500", False, {}),
    # Equity
    ("3000", "Equity", "EQUITY", None, True, {}),
    ("3100", "Share Capital", "EQUITY", "3000", False, {}),
    ("3200", "Retained Earnings", "EQUITY", "3000", False, {}),
    ("3300", "Drawings", "EQUITY", "3000", False, {}),
    ("3900", "Opening Balance Equity", "EQUITY", "3000", False, {}),
    # Income
    ("4000", "Income", "INCOME", None, True, {}),
    ("4100", "Sales", "INCOME", "4000", False, {}),
    ("4200", "Service Income", "INCOME", "4000", False, {}),
    ("4900", "Other Income", "INCOME", "4000", False, {}),
    # Expenses
    ("5000", "Cost of Sales", "EXPENSE", None, True, {}),
    ("5100", "Purchases", "EXPENSE", "5000", False, {}),
    ("6000", "Operating Expenses", "EXPENSE", None, True, {}),
    ("6100", "Salaries & Wages", "EXPENSE", "6000", False, {}),
    ("6200", "Rent", "EXPENSE", "6000", False, {}),
    ("6300", "Electricity & Water", "EXPENSE", "6000", False, {}),
    ("6400", "Telephone & Internet", "EXPENSE", "6000", False, {}),
    ("6500", "Office Supplies", "EXPENSE", "6000", False, {}),
    ("6600", "Repairs & Maintenance", "EXPENSE", "6000", False, {}),
    ("6700", "Depreciation", "EXPENSE", "6000", False, {}),
    ("6800", "Bank Charges", "EXPENSE", "6000", False, {}),
    ("6900", "Miscellaneous Expenses", "EXPENSE", "6000", False, {}),
]
