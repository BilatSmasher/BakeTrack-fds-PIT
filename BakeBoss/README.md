# BakeTrack | BakeBoss Bakery Management System

BakeBoss is a Flask-based bakery management application for sales, products, customers, finished-product stock, ingredient inventory, supplier deliveries, and daily sales reporting. It supports SQLite for local development and PostgreSQL for deployment.

## Requirements
- Python 3.10 or newer
- Git
- SQLite (included with Python) or a PostgreSQL database

## Clone the repository
```bash
git clone https://github.com/BilatSmasher/BakeTrack-fds-PIT.git
cd BakeTrack-fds-PIT
```

## Local setup
### Windows PowerShell
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Open `.env` and replace `SECRET_KEY` and all bootstrap passwords with private values. Never commit `.env` to GitHub. Generate a secret with:
```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```
Set the environment variables from `.env` in your terminal before starting the app. PowerShell does not automatically load `.env`; for a quick local session, set them directly:
```powershell
$env:SECRET_KEY = "paste-a-generated-secret-here"
$env:DATABASE_URL = "sqlite:///bakeboss.db"
$env:BOOTSTRAP_OWNER_PASSWORD = "choose-a-strong-owner-password"
$env:BOOTSTRAP_CASHIER_PASSWORD = "choose-a-strong-cashier-password"
$env:BOOTSTRAP_BAKER_PASSWORD = "choose-a-strong-baker-password"
```

Initialize the database and sample data:
```powershell
flask --app app init-db
```
Run the development server:
```powershell
flask --app app run --debug
```
Open http://127.0.0.1:5000.

## Create accounts
`init-db` creates the `owner`, `cashier`, and `baker` accounts only when their corresponding bootstrap password environment variables are set. For additional accounts:
```bash
flask --app app create-user USERNAME "Owner / Inventory Manager"
flask --app app create-user USERNAME Cashier
flask --app app create-user USERNAME "Master Baker"
```
The command prompts for a password. Passwords are stored as secure hashes.

## Project structure
```text
BakeBoss/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── product_seed.csv
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── sales.html
│   ├── inventory.html
│   ├── products.html
│   ├── customers.html
│   ├── deliveries.html
│   ├── reports.html
│   ├── settings.html
│   └── module_table.html
└── static/
    ├── css/style.css
    └── js/sales.js
```

## Features added
- Product management with price, category, and finished-product stock.
- Customer management with editable credit limits; a limit cannot be lowered below the current balance.
- Separate finished-product stock and ingredient/supply inventory.
- Sales automatically deduct finished-product stock. A sale is rejected if the available quantity is insufficient; stock movements are recorded.
- Stock deliveries add to ingredient/supply inventory and create movement-history entries with supplier/reference information.
- Daily summary shows revenue, transaction count, cash sales, and credit sales.
- CSRF protection applies to HTML forms and JSON state-changing endpoints.
- Login attempts are limited to five failed attempts per username and IP address in a rolling 15-minute window.
- `SECRET_KEY` is mandatory and has no hardcoded fallback.
- Login redirects Owner and Cashier to Dashboard and Master Baker to Ingredients.

## Existing database upgrade
Back up your database first. Run:
```bash
flask --app app init-db
```
The command creates missing tables and adds the `stock_quantity` column to an existing product table. Existing products start with zero finished-product stock. An Owner must set the actual available quantity in Products before those products can be sold. Do not assume the CSV's historical `quantity_sold` is current stock.

## Render deployment
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variables in Render: `SECRET_KEY`, `DATABASE_URL`, and the three `BOOTSTRAP_*_PASSWORD` values (or create accounts using the CLI).
- Use a PostgreSQL database for persistent production data. Do not use a local SQLite file on an ephemeral hosting filesystem for production records.
- Run `flask --app app init-db` once against the configured production database before first use. Ensure the deployment environment has the same database URL when running the command.

## Security notes
Keep `.env` private. Use a unique long random `SECRET_KEY`, strong account passwords, HTTPS, and restricted database credentials. The login throttle is application-level and should be paired with hosting-level protections for a public production deployment.
