# BakeTrack – BakeBoss Bakeshop Management System

## 1. Project Overview

BakeTrack is a web-based Sales, Inventory, and Credit Management System developed for BakeBoss Bakeshop.

The system aims to simplify and organize daily bakeshop operations by providing a centralized platform for managing sales transactions, products, inventory records, customer information, and credit accounts.

The project focuses on database architecture, entity relationships, and business logic based on the bakeshop's operational workflow.

## 2. Project Documentation

- Documentation: [https://docs.google.com/document/d/1UCjUOr6Apdw6ndW9bRrYMNf0o_IApAJG1vmGAHEaxEI/edit?usp=drivesdk]
- GitHub Repository Tracker: [https://github.com/users/BilatSmasher/projects/2]
- Live Website: [https://bakeboss.onrender.com/]

## 3. Features

- Dashboard – Displays an overview of recorded business information.
- Point of Sale (POS) – Records walk-in and on-call transactions.
- Sales Management – Records and displays sales transactions.
- Orders – Displays recorded customer orders and sales.
- Inventory Management – Manages inventory records.
- Product Management – Organizes product information.
- Ingredient Management – Manages ingredient records.
- Customer Management – Stores customer information.
- Credit Management – Records customer credit sales and payments.
- Supplier Management – Organizes supplier information.
- Reports – Displays sales summaries and exports reports as CSV files.
- Account Settings – Displays account information and allows password updates.

## 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| HTML | Page structure |
| CSS | Website styling |
| JavaScript | Interactive functionality |
| Jinja2 | Dynamic page rendering |
| SQLAlchemy | Database management |
| PostgreSQL | Database system |
| SQLite | Optional local database |
| GitHub | Version control |
| Render | Deployment |

## 5. User Roles

| Role | Responsibilities |
|---|---|
| Owner / Inventory Manager | Manages sales, products, inventory, and business records |
| Cashier | Records customer transactions and sales |
| Master Baker | Views sales information and monitors relevant inventory records |

## 6. How to Run Locally

### Prerequisites

Make sure you have installed:

- Python 3.10 or later
- Git
- Visual Studio Code or another code editor

### Step 1: Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### Step 2: Navigate to the Project Folder

```bash
cd YOUR_PROJECT_FOLDER
```

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate the Virtual Environment

**Windows:**

```bash
venv\Scripts\activate
```

**Mac / Linux:**

```bash
source venv/bin/activate
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Configure the Database

Configure the database connection using the environment variables expected by the application.

For PostgreSQL, make sure your database exists and the connection settings are correct.

For SQLite, make sure the application is configured to use the local SQLite database.

### Step 7: Initialize the Database

```bash
flask --app app init-db
```

This initializes the database tables and inserts the sample products and customers configured by the application.

### Step 8: Run the Application

```bash
flask --app app run
```

### Step 9: Open the Website

Open your browser and visit:

```text
http://127.0.0.1:5000
```

BakeTrack should now be running locally.

## 7. Project Structure

```text
BakeTrack/
│
├── app.py
├── requirements.txt
├── README.md
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── sales.html
│   ├── inventory.html
│   └── other_pages.html
│
├── static/
│   ├── css/
│   │   └── style.css
│   │
│   └── js/
│       └── sales.js
│
└── create_table.sql
```

## 8. Important Notes and Limitations

- The system is designed based on BakeBoss Bakeshop's operational workflow.
- Actual historical financial logbooks and sales records were not collected to protect business confidentiality and customer privacy.
- Synthetic test data is used for functionality testing.
- Credit transactions require a registered customer and are subject to the configured credit limit.
- Customer balances are calculated using recorded credit sales and payments.
- The current product records store quantity sold and total sales. Automatic inventory deduction based on ingredient recipes is not yet implemented.

## 9. Deployment

BakeTrack can be deployed using [Render](https://render.com/).

1. Push the project to GitHub.
2. Connect the GitHub repository to Render.
3. Configure the required environment variables.
4. Configure the production database.
5. Set the appropriate build and start commands.
6. Deploy the application.

Never upload database passwords, secret keys, or other sensitive credentials to GitHub.

## 10. Contributors

| Member | Contribution |
|---|---|
| Naldo, Ella (BilatSmasher)| Project Leader / Backend Development Lead |
| Sastrellas, Nichole (choledewberry) | Database Design/ Testing and Evaluation |
| Salcedo, Kelly (CuriousCardinal) | Frontend Development Lead|
| Balabag, Ashley (ashlybalabag5-cyber) | Documentation/Paper Lead|
| Casano, Kazandra (kilimce) | Design Documentor |

Replace the sample names and contributions with your actual group members.

## 11. Project Information

Project Title: BakeTrack: A Sales, Inventory, and Credit Management System for BakeBoss Bakeshop

Institution: University of Science and Technology of Southern Philippines (USTP)

Course: Fundamentals of Database

Section: CS2B

---

Developed as an academic project for BakeBoss Bakeshop.
