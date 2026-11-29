# BakeBoss — Bakery Sales Module

BakeBoss is a Flask application backed by PostgreSQL. It supports walk-in and on-call sales, cash and credit payments, customer credit limits, and role-based access.

## Run locally

Use Python 3.10 or newer.

1. Open a terminal in the `BakeBoss` folder.
2. Create and activate a virtual environment (recommended).
3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Set a PostgreSQL connection string in `DATABASE_URL` and a private random value in `SECRET_KEY`. For local testing only, the app can run with SQLite if `DATABASE_URL` is not set.
5. Initialize the database and insert the 60 dummy products plus two dummy customers:

   ```bash
   flask --app app init-db
   ```

6. Create the three user accounts. Each command securely prompts for a password:

   ```bash
   flask --app app create-user owner "Owner / Inventory Manager"
   flask --app app create-user cashier Cashier
   flask --app app create-user baker "Master Baker"
   ```

7. Start the development server:

   ```bash
   flask --app app run
   ```

Open the local address printed by Flask. Do not use Flask's development server for a public production deployment.

## Deploy on Render

The repository root contains a `render.yaml` Blueprint for a Python web service and a managed PostgreSQL database.

1. Push this repository branch to GitHub.
2. In Render, choose **New → Blueprint** and connect this repository.
3. Select the `fix/bakeboss-deployment` branch while reviewing this change, or merge the branch into `main` first and select `main`.
4. Review the web service and PostgreSQL resources, then apply the Blueprint. Render supplies `DATABASE_URL` and generates `SECRET_KEY`; no database password or secret is stored in GitHub.
5. During Blueprint setup, Render asks for the three bootstrap password values. Enter separate, strong passwords in those secure fields; they are stored as service environment variables, not in GitHub.
6. The web service runs the database initializer before Gunicorn starts. It creates the tables, seeds the 60 dummy products and two dummy customers when empty, and creates the three initial accounts if their bootstrap passwords are supplied.
7. Open the service URL and sign in with usernames `owner`, `cashier`, or `baker` and the passwords you supplied. After the first successful deploy, you can remove the three bootstrap password variables from the service settings; the created accounts remain in PostgreSQL.

The first deployment creates a new empty database. The seeded products are dummy data for demonstration, not actual bakery records. Review Render's current service and database pricing, availability, and data-retention limits before choosing a plan.

## Features and data notes

- Walk-in and on-call orders.
- Multiple products per order, quantities, unit prices, and line totals.
- Cash and credit payment methods.
- Credit sales require a registered customer and are checked against the customer's credit limit.
- Customer balances are calculated from credit sales minus recorded payments; no balance value is stored.
- Owner / Inventory Manager and Cashier can record sales. Master Baker can view sales.
- The sample product table contains `quantity_sold` and `total_sales` historical aggregates. It does not contain stock-on-hand. This version therefore does not deduct inventory stock.

## Project structure

- `app.py` — Flask app, database models, routes, and CLI commands.
- `templates/` — Jinja HTML templates.
- `static/` — CSS and JavaScript.
- `product_seed.csv` — 60 dummy product records loaded by `init-db`.
- `postgresql_sales_schema.sql` — optional SQL reference for creating the application tables manually.

## Security

- Keep `.env`, database URLs, passwords, and secret keys out of Git.
- Set a strong `SECRET_KEY` in production; the app refuses to start in production without it.
- Use HTTPS and unique account passwords.
- The product and customer examples are dummy records. Do not upload actual customer or shop data without authorization.
