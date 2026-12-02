# BakeBoss — Bakery Management System

## 1. Project Overview

BakeBoss is a bakery management application developed using Python, Flask, Flask-Login, Flask-SQLAlchemy, and PostgreSQL. SQLite is also supported for local development and testing.

The system provides a centralized platform for managing bakery operations, including sales transactions, products, customers, inventory, ingredients, suppliers, calendar events, and business reports.

It is designed to help organize daily bakery activities, monitor stock levels, record transactions, and manage user access according to assigned roles.

Live Application: [Insert Render deployment link]
Documentation Link: [https://docs.google.com/document/d/1UCjUOr6Apdw6ndW9bRrYMNf0o_IApAJG1vmGAHEaxEI/edit?usp=drivesdk]

## | Username | Group Member Name | Role / Contribution |
|--|---|---|
|[BilatSmasher] | [Naldo,Ella Lois O.] | [Role / Contribution] |
|[Ash] | [Salcedo, Kelly G.] | [Role / Contribution] |
|[Full Name] | [Sastrellas, Mary Nichole] | [Role / Contribution] |
|[Full Name] | [Balabag, Ashly M.] | [Role / Contribution] |
|[Full Name] | [Casano, Kazandra Louie M.] | [Role / Contribution] |


## 2. Included Modules

- **Dashboard:** Displays today's recorded sales, transaction and product counts, and stock alerts using Philippine time.
- **POS (Point of Sale):** Handles walk-in and on-call sales, cash and credit payments, and multiple products in one transaction.
- **Sales:** Provides transaction history, customer credit balances, order-detail editing, cancellation status, and audit history.
- **Orders:** Displays recorded POS orders.
- **Products:** Provides access to the bakery product dataset and product management.
- **Customers:** Manages customer records and credit limits.
- **Inventory:** Manages stock-on-hand, reorder thresholds, deliveries, adjustments, low-stock alerts, out-of-stock alerts, and stock movement history.
- **Ingredients:** Displays inventory items categorized as Ingredients.
- **Calendar:** Supports creating, viewing, editing, and deleting delivery, production, stock-count, and order-deadline events.
- **Suppliers:** Manages supplier contact records.
- **Reports:** Provides sales totals by payment method, daily sales summaries based on Asia/Manila time, and CSV export.
- **Settings:** Allows signed-in users to change their passwords.

## 3. User Roles and Permissions

### Owner / Inventory Manager
- Access to management modules.
- Manage sales and inventory changes.
- Manage supplier and customer records.
- Manage products.
- Manage calendar events.
- Access reports and system settings.

### Cashier
- Record sales transactions.
- Access assigned sales-related modules.
- View sales history and customer credit balances according to permissions.

### Master Baker
- Access assigned operational modules.
- View sales and operational information.
- Work with ingredients and inventory according to permissions.

Restricted operations are checked on the server to prevent unauthorized actions.

## 4. Project Structure

```text
BakeBoss/
├── DataSet/
│   └── static/
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── sales.js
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
└── requirements.txt
```

## 5. Clone the Repository

To download the project from GitHub:

```bash
git clone https://github.com/BilatSmasher/BakeTrack-fds-PIT.git
cd BakeTrack-fds-PIT
```

## 6. Run Locally

Use Python 3.10 or newer.

### Step 1: Create a virtual environment

```bash
python -m venv .venv
```

### Step 2: Activate the environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**macOS/Linux:**

```bash
source .venv/bin/activate
```

### Step 3: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Configure the secret key

A strong secret key is required before starting the application. Do not upload secret keys or passwords to GitHub.

**Windows PowerShell:**

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-secret"
```

**macOS/Linux:**

```bash
export SECRET_KEY="replace-with-a-long-random-secret"
```

### Step 5: Initialize the database

For local SQLite testing:

```bash
flask --app app init-db
```

### Step 6: Create user accounts

```bash
flask --app app create-user owner "Owner / Inventory Manager"
flask --app app create-user cashier Cashier
flask --app app create-user baker "Master Baker"
```

The command prompts for each account password.

### Step 7: Run the application

```bash
flask --app app run
```

Open the local URL displayed in the terminal.

## 7. PostgreSQL Configuration

BakeBoss uses PostgreSQL as its primary database.

Before running the application, configure the `DATABASE_URL` environment variable with the PostgreSQL connection string.

If `DATABASE_URL` is not configured, SQLite is used for local development.

The application supports standard `postgresql://` and legacy `postgres://` connection strings by converting them to the psycopg driver format.

## 8. Security and Permissions

The application includes security measures such as:

- Session-based CSRF protection for POST requests, including JSON POS requests.
- Login attempt restrictions: five failed attempts for a username/IP pair trigger a 15-minute lockout.
- A required `SECRET_KEY` environment variable with no hard-coded fallback.
- Server-side permission checks for restricted operations.
- Calendar event creation and modification restricted to the Owner / Inventory Manager.
- Role-specific landing pages after login.
- Secure password hashing.

## 9. Inventory and Sales Policy

The supplied product dataset contains historical `quantity_sold` and `total_sales` values. These values do not represent current stock-on-hand.

Stock-on-hand is maintained separately through inventory records.

A sale reduces inventory only when there is a matching inventory record categorized as **Finished Products**, based on the sold product name.

Ingredient quantities are not automatically deducted because the supplied project does not include recipe-to-ingredient mappings. This prevents the system from guessing ingredient consumption.

Stock deliveries, adjustments, sale deductions, and cancellation reversals are intended to be recorded through inventory movement history.

## 10. Database Notes

The `flask init-db` command creates missing database tables using `db.create_all()`. It does not drop existing tables or delete existing records.

Additional database structures support features such as:

- Login attempt tracking
- Inventory movement history
- Sale status
- Sale audit records

Back up the database before deploying updates or modifying an existing live database.

Sample products and customers are demonstration data. Replace them only with authorized business data.

## 11. Deployment

BakeBoss can be deployed using the existing Render deployment configuration in the repository.

Configure the required environment variables in the hosting provider:

- `SECRET_KEY`
- `DATABASE_URL`
- Other required account credentials, if applicable

Keep all secrets and database credentials out of source control.

Use a production WSGI server such as Gunicorn rather than Flask's development server.


## 12. GitHub Repository

Repository: https://github.com/BilatSmasher/BakeTrack-fds-PIT

The repository contains the application's source code, templates, static assets, database schema, product dataset, and dependency configuration.
