# Accounting (Django)

Multi-company double-entry accounting. The **general ledger is the hub**:
the cash book, reports and every future module (fixed assets, stock, tax...)
post journal entries through one service and read from the same ledger.

## Run it (Windows, VS Code)

Open this folder in VS Code (**File → Open Folder**), then open a terminal
(**Terminal → New Terminal**) and run:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in.

If PowerShell refuses to run `Activate.ps1`, run this once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

You can also press **F5** and choose **Django: runserver** (debugger attached),
or use the Testing panel to run the tests.

### Demo logins (created by `python manage.py seed_demo`)

| Username     | Password    | Access                          |
|--------------|-------------|---------------------------------|
| `admin`      | `demo12345` | Superuser, both demo companies  |
| `abc_clerk`  | `demo12345` | Accountant, ABC Traders only    |
| `xyz_viewer` | `demo12345` | Read-only, XYZ Services only    |

These are for local testing. Change or delete them before real use.

## First-time setup on a new machine

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # then edit SECRET_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Moving to PostgreSQL

PostgreSQL is **free and open source**. There is nothing to buy.

1. Download the Windows installer from https://www.postgresql.org/download/windows/
   (EDB installer, latest version). Keep port 5432 and set a password for `postgres`.
2. Open **SQL Shell (psql)** or pgAdmin and run:
   ```sql
   CREATE USER accounting_user WITH PASSWORD 'choose-a-password';
   CREATE DATABASE accounting_db OWNER accounting_user;
   ```
3. In `.env`, uncomment and edit:
   ```
   DATABASE_URL=postgres://accounting_user:choose-a-password@localhost:5432/accounting_db
   ```
4. `python manage.py migrate`, then `python manage.py createsuperuser`
   (or `python manage.py seed_demo` for demo data).

No code changes are needed. The driver (`psycopg`) is already installed.

## How it is organised

```
config/      settings, URLs (reads secrets from .env)
users/       custom User model
core/        Company, Membership (user ↔ company + role), FiscalYear,
             document numbering, company-switching middleware, dashboard
ledger/      Chart of accounts, JournalEntry/JournalLine,
             services.py = the ONLY way to post to the ledger
cashbook/    Receipts, payments, transfers, cash/bank book, bank reconciliation
             (no tables of its own: it posts to and reads from the ledger)
reports/     Trial balance, account ledger, P&L, balance sheet (read-only)
templates/   HTML pages      static/css/app.css   all styling
tests/       pytest tests for the accounting rules
```

### Multiple companies (clients)

- Each company's records carry a `company` link. Every page filters by the
  company the user is working in (`request.company`).
- Users get access through **Membership** with a role:
  **Company admin**, **Accountant** (can post) or **Viewer** (read-only).
- A user with several companies switches with the drop-down at the top.
- Staff users create companies at **Companies → New company**. Each new
  company gets a default chart of accounts (`core/coa_template.py`) and its
  current fiscal year.
- Add users and give them access in the **Admin site → Users** (Memberships
  section at the bottom of a user).

### Accounting rules enforced

- Money is `Decimal`, never `float`.
- Debits must equal credits; at least two lines; no posting to group accounts,
  inactive accounts or another company's accounts.
- No posting into a closed fiscal year (tick *is closed* in the admin site).
- Posted entries can't be edited or deleted; use **Reverse**.
- Gap-free numbering per company and voucher type (JV-000001, RV-000001...).
- Full change history on companies, accounts and entries (django-simple-history),
  visible via **History** in the admin site.

## Adding a new module (e.g. fixed assets)

```powershell
python manage.py startapp fixed_assets
```

1. Add `"fixed_assets"` to `INSTALLED_APPS` in `config/settings.py`.
2. Models inherit `core.models.CompanyScopedModel` (adds the `company` link).
3. Views use `@company_required` / `@can_post_required` and always filter by
   `request.company`.
4. To affect the books, call `ledger.services.create_and_post(...)` with
   `source="fixed_assets:<id>"`. Never write JournalLine rows directly.
5. Add URLs in `config/urls.py` and a link in `templates/base.html`.

## Useful commands

| Command | What it does |
|---|---|
| `python manage.py runserver` | Start the site at http://127.0.0.1:8000 |
| `python manage.py makemigrations` / `migrate` | Apply model changes to the database |
| `python manage.py createsuperuser` | Create an admin login |
| `python manage.py seed_demo` | Load demo companies and transactions |
| `pytest` | Run the tests |

## Suggested next steps

1. Customers & suppliers (debtors/creditors sub-ledgers, invoices, ageing)
2. Tax module (VAT codes on lines, VAT return report)
3. Fixed assets (register, depreciation run posting to the ledger)
4. Stock (items, movements, FIFO/weighted average, COGS posting)
5. PDF/Excel export for reports; year-end closing entry
6. Git: `git init` and commit regularly
