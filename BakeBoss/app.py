import os
import csv
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation

import click
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"]:
    if os.environ.get("APP_ENV") == "production":
        raise RuntimeError("SECRET_KEY must be configured in production.")
    app.config["SECRET_KEY"] = "local-development-only-change-this"

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///bakeboss.db"
)
if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgres://"):
    app.config["SQLALCHEMY_DATABASE_URI"] = app.config["SQLALCHEMY_DATABASE_URI"].replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql://"):
    app.config["SQLALCHEMY_DATABASE_URI"] = app.config["SQLALCHEMY_DATABASE_URI"].replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to continue."


class User(UserMixin, db.Model):
    __tablename__ = "app_user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Product(db.Model):
    __tablename__ = "sample_product_dataset"

    product_id = db.Column(db.String(10), primary_key=True)
    product_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity_sold = db.Column(db.Integer, nullable=False, default=0)
    total_sales = db.Column(db.Numeric(10, 2), nullable=False, default=0)


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    credit_limit = db.Column(db.Numeric(10, 2), nullable=False, default=0)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(30), unique=True, nullable=False)
    order_type = db.Column(db.String(20), nullable=False)  # Walk-in / On-call
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"))
    customer_name = db.Column(db.String(120))
    contact_number = db.Column(db.String(40))
    payment_method = db.Column(db.String(10), nullable=False)  # Cash / Credit
    total = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    customer = db.relationship("Customer", backref="sales")
    creator = db.relationship("User")


class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id"), nullable=False)
    product_id = db.Column(db.String(10), db.ForeignKey("sample_product_dataset.product_id"), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    line_total = db.Column(db.Numeric(10, 2), nullable=False)
    sale = db.relationship("Sale", backref=db.backref("items", cascade="all, delete-orphan"))
    product = db.relationship("Product")


class CreditPayment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    customer = db.relationship("Customer", backref="credit_payments")


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def roles_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify(error="You do not have permission to do that."), 403
                flash("Your account does not have permission to access that page.", "error")
                return redirect(url_for("sales"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


SALES_ROLES = ("Owner / Inventory Manager", "Cashier")
ALL_ROLES = ("Owner / Inventory Manager", "Cashier", "Master Baker")


def customer_balance(customer_id):
    credit_sales = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        Sale.customer_id == customer_id, Sale.payment_method == "Credit"
    ).scalar()
    payments = db.session.query(func.coalesce(func.sum(CreditPayment.amount), 0)).filter(
        CreditPayment.customer_id == customer_id
    ).scalar()
    return Decimal(str(credit_sales)) - Decimal(str(payments))


def money(value):
    try:
        amount = Decimal(str(value))
        if amount < 0:
            raise ValueError
        return amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid non-negative amount.")


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("sales"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("sales"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("sales"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/sales")
@roles_required(*ALL_ROLES)
def sales():
    sales_rows = Sale.query.order_by(Sale.created_at.desc()).limit(100).all()
    products = Product.query.order_by(Product.product_name).all()
    customers = Customer.query.order_by(Customer.name).all()
    customer_data = [
        {"id": c.id, "name": c.name, "phone": c.phone or "",
         "credit_limit": str(c.credit_limit), "balance": str(customer_balance(c.id))}
        for c in customers
    ]
    return render_template(
        "sales.html", sales=sales_rows, products=products, customers=customer_data,
        can_record=current_user.role in SALES_ROLES
    )


@app.route("/api/sales", methods=["POST"])
@roles_required(*SALES_ROLES)
def create_sale():
    data = request.get_json(silent=True) or {}
    try:
        order_type = data.get("order_type")
        payment_method = data.get("payment_method")
        if order_type not in ("Walk-in", "On-call"):
            raise ValueError("Choose Walk-in or On-call.")
        if payment_method not in ("Cash", "Credit"):
            raise ValueError("Choose Cash or Credit.")
        customer_id = int(data["customer_id"]) if data.get("customer_id") else None
        customer = db.session.get(Customer, customer_id) if customer_id else None
        if customer_id and not customer:
            raise ValueError("Selected customer was not found.")
        customer_name = (data.get("customer_name") or (customer.name if customer else "")).strip()
        contact = (data.get("contact_number") or (customer.phone if customer else "")).strip()
        if payment_method == "Credit" and not customer:
            raise ValueError("Credit sales must be assigned to a registered customer.")
        raw_items = data.get("items") or []
        if not raw_items:
            raise ValueError("Add at least one product.")
        items = []
        total = Decimal("0.00")
        for raw in raw_items:
            product = db.session.get(Product, str(raw.get("product_id", "")))
            quantity = int(raw.get("quantity", 0))
            if not product:
                raise ValueError("A selected product is unavailable.")
            if quantity < 1 or quantity > 10000:
                raise ValueError("Quantity must be at least 1.")
            unit_price = Decimal(str(product.unit_price))
            line_total = (unit_price * quantity).quantize(Decimal("0.01"))
            items.append((product, quantity, unit_price, line_total))
            total += line_total
        total = total.quantize(Decimal("0.01"))
        if payment_method == "Credit":
            new_balance = customer_balance(customer.id) + total
            if new_balance > Decimal(str(customer.credit_limit)):
                raise ValueError(
                    f"Credit limit exceeded. Current balance: ₱{customer_balance(customer.id):,.2f}; "
                    f"limit: ₱{Decimal(str(customer.credit_limit)):,.2f}."
                )
        sale = Sale(
            order_number=f"BB-{datetime.utcnow():%y%m%d%H%M%S%f}",
            order_type=order_type, customer_id=customer.id if customer else None,
            customer_name=customer_name or ("Walk-in customer" if order_type == "Walk-in" else "On-call customer"),
            contact_number=contact, payment_method=payment_method, total=total,
            created_by=current_user.id
        )
        for product, quantity, unit_price, line_total in items:
            sale.items.append(SaleItem(
                product_id=product.product_id, product_name=product.product_name,
                quantity=quantity, unit_price=unit_price, line_total=line_total
            ))
            product.quantity_sold += quantity
            product.total_sales = (
                Decimal(str(product.total_sales)) + line_total
            ).quantize(Decimal("0.01"))
        db.session.add(sale)
        db.session.commit()
        return jsonify(message="Sale recorded.", sale_id=sale.id, order_number=sale.order_number), 201
    except (ValueError, KeyError, TypeError, InvalidOperation) as exc:
        db.session.rollback()
        return jsonify(error=str(exc)), 400


@app.route("/api/customers/<int:customer_id>/payment", methods=["POST"])
@roles_required(*SALES_ROLES)
def record_credit_payment(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        return jsonify(error="Customer not found."), 404
    data = request.get_json(silent=True) or {}
    try:
        amount = money(data.get("amount", ""))
        balance = customer_balance(customer.id)
        if amount <= 0:
            raise ValueError("Payment must be greater than zero.")
        if amount > balance:
            raise ValueError("Payment cannot be greater than the current balance.")
        payment = CreditPayment(
            customer_id=customer.id, amount=amount,
            note=(data.get("note") or "").strip(), created_by=current_user.id
        )
        db.session.add(payment)
        db.session.commit()
        return jsonify(message="Credit payment recorded.", balance=str(customer_balance(customer.id)))
    except ValueError as exc:
        db.session.rollback()
        return jsonify(error=str(exc)), 400


@app.route("/api/customers")
@roles_required(*ALL_ROLES)
def customer_balances():
    rows = Customer.query.order_by(Customer.name).all()
    return jsonify([
        {"id": c.id, "name": c.name, "credit_limit": str(c.credit_limit),
         "balance": str(customer_balance(c.id))}
        for c in rows
    ])


@app.cli.command("init-db")
def init_db():
    """Create tables and add sample products/customers if the database is empty."""
    db.create_all()
    seed_file = Path(__file__).with_name("product_seed.csv")
    if seed_file.exists() and Product.query.count() == 0:
        with seed_file.open(newline="", encoding="utf-8") as csv_file:
            for row in csv.DictReader(csv_file):
                db.session.add(Product(
                    product_id=row["product_id"],
                    product_name=row["product_name"],
                    category=row["category"],
                    unit_price=Decimal(row["unit_price"]),
                    quantity_sold=int(row["quantity_sold"]),
                    total_sales=Decimal(row["total_sales"])
                ))
    if Customer.query.count() == 0:
        db.session.add_all([
            Customer(name="Sample Customer One", phone="09XXXXXXXXX", credit_limit=Decimal("3000.00")),
            Customer(name="Sample Customer Two", phone="09XXXXXXXXX", credit_limit=Decimal("1500.00")),
        ])
    bootstrap_accounts = [
        ("owner", "Owner / Inventory Manager", os.environ.get("BOOTSTRAP_OWNER_PASSWORD")),
        ("cashier", "Cashier", os.environ.get("BOOTSTRAP_CASHIER_PASSWORD")),
        ("baker", "Master Baker", os.environ.get("BOOTSTRAP_BAKER_PASSWORD")),
    ]
    for username, role, password in bootstrap_accounts:
        if password and not User.query.filter_by(username=username).first():
            user = User(username=username, role=role)
            user.set_password(password)
            db.session.add(user)
    db.session.commit()
    click.echo("Database initialized. Sample records use dummy data.")


@app.cli.command("create-user")
@click.argument("username")
@click.argument("role", type=click.Choice(ALL_ROLES))
@click.password_option()
def create_user(username, role, password):
    """Create a login account; passwords are stored as secure hashes."""
    if User.query.filter_by(username=username).first():
        raise click.ClickException("That username already exists.")
    user = User(username=username, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    click.echo(f"Created {role} account: {username}")


@app.cli.command("add-product")
@click.argument("product_id")
@click.argument("name")
@click.argument("category")
@click.argument("price")
def add_product(product_id, name, category, price):
    """Add or update a product in sample_product_dataset."""
    try:
        amount = money(price)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    product = db.session.get(Product, product_id)
    if product is None:
        product = Product(
            product_id=product_id, product_name=name, category=category,
            unit_price=amount, quantity_sold=0, total_sales=Decimal("0.00")
        )
        db.session.add(product)
    else:
        product.product_name = name
        product.category = category
        product.unit_price = amount
    db.session.commit()
    click.echo(f"Saved product {product_id}: {name} at ₱{amount}.")


@app.cli.command("add-customer")
@click.argument("name")
@click.argument("credit_limit")
@click.option("--phone", default="")
def add_customer(name, credit_limit, phone):
    """Add a customer with a credit limit."""
    try:
        limit = money(credit_limit)
    except ValueError as exc:
        raise click.ClickException(str(exc))
    customer = Customer(name=name, phone=phone, credit_limit=limit)
    db.session.add(customer)
    db.session.commit()
    click.echo(f"Added customer {name}.")

if __name__ == "__main__":
    app.run(debug=True)
