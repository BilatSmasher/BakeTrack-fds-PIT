# BakeBoss — Bakery Management System

Flask application using Flask-Login, Flask-SQLAlchemy, and PostgreSQL (SQLite is available for local testing).

## Modules included
- Dashboard: today's recorded sales, transaction/product counts, and stock alerts.
- POS: opens the existing sales-entry workflow (walk-in/on-call, cash/credit, multiple products).
- Sales: transaction history and customer credit balances.
- Orders: list of recorded POS orders.
- Calendar: create and view delivery, production, stock-count, and order-deadline events.
- Inventory: stock-on-hand, reorder thresholds, low-stock and out-of-stock alerts.
- Ingredients: filtered view of inventory items categorized as Ingredients.
- Products: view the existing seeded product dataset.
- Suppliers: add and view supplier contacts.
- Reports: sales totals by payment method and CSV export.
- Settings: change the signed-in user's password.

## Run locally
Use Python 3.10 or newer.

```bash
python -m venv .venv
# Activate the virtual environment, then:
python -m pip install -r requirements.txt
flask --app app init-db
flask --app app create-user owner "Owner / Inventory Manager"
flask --app app create-user cashier Cashier
flask --app app create-user baker "Master Baker"
flask --app app run
```

For PostgreSQL, set `DATABASE_URL` and a strong `SECRET_KEY` before running. If `DATABASE_URL` is not set, local SQLite is used. `init-db` uses `db.create_all()` and does not drop existing tables or records.

## Roles
- Owner / Inventory Manager: sales, inventory changes, supplier management, calendar event management.
- Cashier: record sales and view operational modules.
- Master Baker: view sales and operational modules.

## Important data notes
- The product dataset stores historical `quantity_sold` and `total_sales`; it is not stock-on-hand. Stock-on-hand is kept separately in `inventory_item`.
- Ingredient inventory is represented by `InventoryItem` rows with category `Ingredients`.
- Sales do not automatically deduct finished product or ingredient stock. Recipe-to-ingredient mappings and finished-product stock tracking are not part of the supplied schema.
- Orders currently display saved POS transactions; a separate order lifecycle/status workflow has not been added.
- Calendar, supplier, and inventory records are persisted in the configured database.
- Seeded products/customers are sample data. Replace them only with authorized business data.

## Deployment
Use the existing Render Blueprint / deployment configuration in your repository. Keep `SECRET_KEY`, `DATABASE_URL`, and account passwords out of source control. Do not use Flask's development server for production.
