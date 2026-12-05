# BakeTrack | BakeBoss Bakery Management System

BakeBoss is a bakery management application developed using Python, Flask, Flask-Login, Flask-SQLAlchemy, and PostgreSQL. SQLite is also supported for local development.

The system provides a centralized platform for managing bakery operations, including sales, products, customers, inventory, ingredients, suppliers, calendar events, and business reports.

---

## Documentation Link

 [https://docs.google.com/document/d/1UCjUOr6Apdw6ndW9bRrYMNf0o_IApAJG1vmGAHEaxEI/edit?usp=drivesdk]
 
 ---
 
## Live Application

[https://bakeboss.onrender.com/login?next=%2Fdashboard]

---

## Interview Documentation 

[https://drive.google.com/drive/folders/1BLiWt2R2RIiXmoU4lj-urmeOXAST7KFm]

---

## Github Progress Tracker

[https://github.com/users/BilatSmasher/projects/2/settings]

---

## Group Members and Roles

| GitHub Username | Group Member Name | Role / Contribution |
|---|---|---|
| BilatSmasher | Naldo, Ella Lois O. | Backend Lead/Repo Moderator |
| CuriousCardinal | Salcedo, Kelly G. | Frontend Lead |
| choledewberry | Sastrellas, Mary Nichole J. | Database Lead |
| kilimce | Casano, Kazandra Louie M. | Design Documentor/Tester|
| ashlybalabag5-cyber | Balabag, Ashly M. | Paper Lead |


---

## Features and Included Modules

| Module | Description |
|---|---|
| **Dashboard** | Displays Philippine-time daily sales and stock alerts. |
| **POS (Point of Sale)** | Records walk-in and on-call sales, cash and credit payments, and multiple products per transaction. |
| **Sales History** | Provides transaction history, item-quantity and order-detail editing, cancellation status, and audit history. |
| **Products** | Supports bakery product management. |
| **Customers** | Manages customer records and credit limits. |
| **Inventory** | Manages inventory records, deliveries, adjustments, deletion, and stock movement history. |
| **Ingredients** | Provides access to ingredient inventory records. |
| **Calendar** | Supports calendar event creation, editing, and deletion. |
| **Suppliers** | Supports supplier creation, editing, and deletion. |
| **Reports** | Provides daily sales summaries based on Asia/Manila time and CSV export. |
| **Settings** | Provides password settings and role-based access checks. |

---

## User Roles and Permissions

BakeBoss implements role-based access control for three user roles:

- **Owner / Inventory Manager** – Access to management features and restricted administrative operations.
- **Cashier** – Access to assigned sales-related features.
- **Master Baker** – Access to assigned ingredient and inventory-related features.

The application uses server-side permission checks to restrict unauthorized operations.

Role-specific landing pages:
- Owner / Inventory Manager: Dashboard
- Cashier: Sales
- Master Baker: Ingredients

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Flask | Web application framework |
| Flask-Login | User authentication and session management |
| Flask-SQLAlchemy | Database interaction and ORM |
| PostgreSQL | Primary database |
| SQLite | Local development database |
| HTML, CSS, JavaScript | Frontend development |
| Gunicorn | Production WSGI server |
| Render | Application hosting and deployment |

---

## Project Structure

```text
BakeBoss/
├── DataSet/
│   └── static/
│       ├── css/
│       ├── js/
│       ├── templates/
│       └── create_inventory_item.sql
│
├── static/
│   ├── css/
│   ├── js/
│   └── bakery-display.jpg
│
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── inventory.html
│   ├── login.html
│   ├── module_table.html
│   ├── reports.html
│   ├── sales.html
│   └── settings.html
│
├── .gitignore
├── README.md
├── app.py
├── postgresql_sales_schema.sql
├── product_seed.csv
├── requirements.txt
├── dataset
└── render.yaml
```

---

## Setup and Run

### Requirements

- Python 3.10 or newer
- Git
- A terminal or command prompt
- PostgreSQL for the primary database, or SQLite for local testing

### 1. Clone the Repository

```bash
git clone https://github.com/BilatSmasher/BakeTrack-fds-PIT.git
cd BakeTrack-fds-PIT
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.venv\\Scripts\\Activate.ps1
```

**macOS/Linux:**

```bash
source .venv/bin/activate
```

### 4. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Configure the Secret Key

Set a strong secret key before starting the application. Never commit secret keys or passwords to GitHub.

**Windows PowerShell:**

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-secret"
```

**macOS/Linux:**

```bash
export SECRET_KEY="replace-with-a-long-random-secret"
```

### 6. Configure the Database

For local SQLite testing, the application can use its SQLite configuration.

For PostgreSQL, set the `DATABASE_URL` environment variable to your PostgreSQL connection string before initializing the database.

### 7. Initialize the Database

```bash
flask --app app init-db
```

### 8. Create Test Accounts

Create test accounts using the Flask CLI:

```bash
flask --app app create-user owner "Owner / Inventory Manager"
flask --app app create-user cashier Cashier
flask --app app create-user baker "Master Baker"
```

The CLI prompts for each account password. Use test-only passwords and do not publish real passwords, credentials, or secret keys in this README.

### 9. Run the Application

```bash
flask --app app run
```

Open the local URL printed by Flask in your browser.

---

## PostgreSQL Configuration

PostgreSQL is the primary database for BakeBoss.

Before initializing the database, configure the `DATABASE_URL` environment variable with your PostgreSQL connection string.

The application supports standard `postgresql://` and legacy `postgres://` connection strings by converting them to the psycopg driver form.

SQLite is supported for local development and testing.

---

## Security and Permissions

BakeBoss includes the following security features:

- **CSRF Protection:** Every POST request requires a session CSRF token, including JSON POS requests.
- **Login Attempt Protection:** Five failed login attempts for a username/IP pair trigger a 15-minute lockout.
- **Secret Key Protection:** `SECRET_KEY` is required, with no hard-coded fallback.
- **Role-Based Access Control:** Restricted operations are checked on the server.
- **Calendar Permissions:** Calendar event writes are restricted to the Owner / Inventory Manager.
- **Role-Specific Landing Pages:** After login, the Owner / Inventory Manager opens the Dashboard, the Cashier opens Sales, and the Master Baker opens Ingredients.
- **Protected Management Routes:** Product, customer, supplier, inventory, and sale-management write routes enforce owner permissions server-side.
- **Password Security:** Passwords are stored as secure hashes.

---

## Inventory and Sales Policy

The supplied product dataset tracks historical `quantity_sold` and `total_sales`. These values do not represent current stock-on-hand.

A sale reduces inventory only when there is an inventory record whose category is `Finished Products` and whose item name matches the sold product name.

Ingredient quantities are not automatically deducted because the supplied project does not include a recipe-to-ingredient mapping. This prevents the application from guessing ingredient consumption.

Each stock delivery, adjustment, sale deduction, and cancellation reversal is recorded in `InventoryMovement`.

---

## Database Notes

The command:

```bash
flask --app app init-db
```

creates missing database tables but does not alter existing tables or delete existing data.

Database updates include additional tables for:

- Login attempts
- Inventory movement history
- Sale status
- Sale audit records

Back up the database before applying changes to an existing deployment.

---

## Deployment

The application can be deployed using Render. Configure the required environment variables in the Render service settings, including `SECRET_KEY` and `DATABASE_URL`. Do not place real credentials in the repository or README.

**Live application:** [Insert your live Render URL here]

---

## Repository

GitHub: https://github.com/BilatSmasher/BakeTrack-fds-PIT
⋮⋮⋮⋮
