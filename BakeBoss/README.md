# BakeBoss — Bakery Management System

BakeBoss is a Flask bakery-management application using Flask-Login, Flask-SQLAlchemy, and PostgreSQL. SQLite is supported for local development.

## Included modules

- Dashboard with Philippine-time daily sales and stock alerts
- POS for walk-in/on-call sales, cash/credit payments, and multiple products
- Sales history, item-quantity and order-detail editing, cancellation status, and audit history
- Product and customer management, including customer credit limits
- Inventory records, deliveries, adjustments, deletion, and stock movement history
- Calendar event creation, editing, and deletion
- Supplier creation, editing, and deletion
- Reports with a daily summary based on Asia/Manila time and CSV export
- Password settings and role-based access checks

## Project structure

```text
BakeBoss/
├── DataSet/
│   └── static/
│       ├── css/
│       ├── js/
│       ├── templates/
│       └── create_inventory_item.sql
├── static/
│   ├── css/
│   ├── js/
│   └── bakery-display.jpg
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── inventory.html
│   ├── login.html
│   ├── module_table.html
│   ├── reports.html
│   ├── sales.html
│   └── settings.html
├── .gitignore
├── README.md
├── app.py
├── postgresql_sales_schema.sql
├── product_seed.csv
├── requirements.txt
├── README.md
├── dataset
└── render.yaml

```

## Clone the repository

```bash
git clone https://github.com/BilatSmasher/BakeTrack-fds-PIT.git
cd BakeTrack-fds-PIT
```

## Run locally

Use Python 3.10 or newer.

```bash
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\\Scripts\\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Set a strong secret key before starting the app. Do not commit it to GitHub.

- Windows PowerShell: `$env:SECRET_KEY = "replace-with-a-long-random-secret"`
- macOS/Linux: `export SECRET_KEY="replace-with-a-long-random-secret"`

For local SQLite testing:

```bash
flask --app app init-db
flask --app app create-user owner "Owner / Inventory Manager"
flask --app app create-user cashier Cashier
flask --app app create-user baker "Master Baker"
flask --app app run
```

The CLI prompts for each account password. Open the local URL printed by Flask.

For PostgreSQL, set `DATABASE_URL` to the PostgreSQL connection string before running `init-db`. The app converts standard `postgresql://` and legacy `postgres://` URLs to the psycopg driver form.

## Security and permissions

- Every POST request requires a session CSRF token, including JSON POS requests.
- Five failed login attempts for a username/IP pair trigger a 15-minute lockout.
- `SECRET_KEY` is required; there is no hard-coded fallback.
- Calendar event writes are checked on the server and restricted to the Owner / Inventory Manager.
- After login, the Owner / Inventory Manager opens the Dashboard, the Cashier opens Sales, and the Master Baker opens Ingredients.
- Product, customer, supplier, inventory, and sale-management write routes enforce owner permissions server-side.
- Passwords are stored as secure hashes.

## Inventory and sales policy

The supplied product dataset tracks historical `quantity_sold` and `total_sales`; it is not stock-on-hand.

A sale reduces inventory only when there is an inventory record whose category is **Finished Products** and whose item name matches the sold product name. Ingredient quantities are not automatically deducted because the supplied project has no recipe-to-ingredient mapping. This avoids guessing ingredient consumption. Each stock delivery, adjustment, sale deduction, and cancellation reversal is recorded in `InventoryMovement`.

## Database note

`flask init-db` creates missing tables but does not alter existing tables or delete data. This update adds new tables for login attempts, inventory movement history, sale status, and sale audit records. Back up the database before deployment or updating an existing live database.

## Deployment

Configure `SECRET_KEY`, `DATABASE_URL`, and account credentials as environment variables in your hosting provider. Keep all secrets out of source control. Use the production WSGI server (Gunicorn), not Flask's development server.
