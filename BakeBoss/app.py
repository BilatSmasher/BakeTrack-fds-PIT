import os
import csv
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation

import click
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for, session, abort
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, func, inspect, text
from werkzeug.security import check_password_hash, generate_password_hash
from flask_wtf.csrf import CSRFProtect, generate_csrf
from functools import wraps

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY environment variable is required. Set it before starting BakeBoss.")
csrf = CSRFProtect(app)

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
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("role IN ('Owner / Inventory Manager', 'Cashier', 'Master Baker')", name="ck_app_user_role"),
    )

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
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="ck_product_unit_price_nonnegative"),
        CheckConstraint("quantity_sold >= 0", name="ck_product_quantity_sold_nonnegative"),
        CheckConstraint("total_sales >= 0", name="ck_product_total_sales_nonnegative"),
        CheckConstraint("stock_quantity >= 0", name="ck_product_stock_quantity_nonnegative"),
    )


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    credit_limit = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("credit_limit >= 0", name="ck_customer_credit_limit_nonnegative"),
    )


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(30), unique=True, nullable=False)
    order_type = db.Column(db.String(20), nullable=False)  # Walk-in / On-call
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"))
    customer_name = db.Column(db.String(120))
    contact_number = db.Column(db.String(40))
    payment_method = db.Column(db.String(10), nullable=False)  # Cash / Credit
    total = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Completed", server_default="Completed")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    customer = db.relationship("Customer", backref="sales")
    creator = db.relationship("User")

    __table_args__ = (
        CheckConstraint("order_type IN ('Walk-in', 'On-call')", name="ck_sale_order_type"),
        CheckConstraint("payment_method IN ('Cash', 'Credit')", name="ck_sale_payment_method"),
        CheckConstraint("total >= 0", name="ck_sale_total_nonnegative"),
        CheckConstraint("status IN ('Completed', 'Voided')", name="ck_sale_status"),
    )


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

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sale_item_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_sale_item_unit_price_nonnegative"),
        CheckConstraint("line_total >= 0", name="ck_sale_item_line_total_nonnegative"),
    )


class CreditPayment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    customer = db.relationship("Customer", backref="credit_payments")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_credit_payment_amount_positive"),
    )


class InventoryItem(db.Model):
    __tablename__ = "inventory_item"
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(120), nullable=False, unique=True)
    category = db.Column(db.String(60), nullable=False, default="Ingredients")
    quantity_on_hand = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    unit = db.Column(db.String(20), nullable=False, default="pcs")
    reorder_level = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("quantity_on_hand >= 0", name="ck_inventory_quantity_nonnegative"),
        CheckConstraint("reorder_level >= 0", name="ck_inventory_reorder_level_nonnegative"),
    )

    @property
    def stock_status(self):
        quantity = Decimal(str(self.quantity_on_hand))
        threshold = Decimal(str(self.reorder_level))
        if quantity <= 0:
            return "Out of stock"
        if quantity <= threshold:
            return "Low stock"
        return "In stock"


class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    contact_person = db.Column(db.String(120), default="")
    phone = db.Column(db.String(40), default="")
    email = db.Column(db.String(120), default="")
    supplies = db.Column(db.String(180), default="")


class CalendarEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    event_date = db.Column(db.Date, nullable=False)
    event_type = db.Column(db.String(40), default="General")
    notes = db.Column(db.String(255), default="")


class InventoryMovement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inventory_item_id = db.Column(db.Integer, db.ForeignKey("inventory_item.id"), nullable=True)
    product_id = db.Column(db.String(10), db.ForeignKey("sample_product_dataset.product_id"), nullable=True)
    movement_type = db.Column(db.String(30), nullable=False)
    quantity_change = db.Column(db.Numeric(12, 3), nullable=False)
    balance_after = db.Column(db.Numeric(12, 3), nullable=False)
    reference = db.Column(db.String(100), default="")
    notes = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("app_user.id"), nullable=False)
    inventory_item = db.relationship("InventoryItem")
    product = db.relationship("Product")
    user = db.relationship("User")

    __table_args__ = (
        CheckConstraint("balance_after >= 0", name="ck_inventory_movement_balance_nonnegative"),
    )


class LoginAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, index=True)
    ip_address = db.Column(db.String(64), nullable=False, index=True)
    attempted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    succeeded = db.Column(db.Boolean, nullable=False, default=False)


def ensure_database_schema():
    """
    Create missing tables and add the small set of compatibility columns
    introduced by newer BakeBoss versions. This is additive only: it does
    not drop tables, delete rows, or rewrite existing records.
    """
    db.create_all()

    migrations = {
        "app_user": {
            "is_active": "BOOLEAN NOT NULL DEFAULT TRUE",
        },
        "sample_product_dataset": {
            "stock_quantity": "INTEGER NOT NULL DEFAULT 0",
            "is_active": "BOOLEAN NOT NULL DEFAULT TRUE",
        },
        "customer": {
            "credit_limit": "NUMERIC(10, 2) NOT NULL DEFAULT 0",
            "is_active": "BOOLEAN NOT NULL DEFAULT TRUE",
        },
        "sale": {
            "status": "VARCHAR(20) NOT NULL DEFAULT 'Completed'",
        },
    }

    inspector = inspect(db.engine)
    with db.engine.begin() as connection:
        for table_name, new_columns in migrations.items():
            if not inspector.has_table(table_name):
                continue
            existing_columns = {
                column["name"] for column in inspect(connection).get_columns(table_name)
            }
            for column_name, column_definition in new_columns.items():
                if column_name not in existing_columns:
                    connection.execute(text(
                        f"ALTER TABLE {table_name} ADD COLUMN "
                        f"{column_name} {column_definition}"
                    ))
                    existing_columns.add(column_name)


# Run additive compatibility checks before routes query models. This fixes
# older Render databases that do not yet contain columns used by this version.
with app.app_context():
    ensure_database_schema()


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and user.is_active else None


def roles_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not current_user.is_active:
                logout_user()
                return redirect(url_for("login"))
            if current_user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify(error="You do not have permission to do that."), 403
                flash("Your account does not have permission to access that page.", "error")
                return redirect(url_for(role_landing(current_user.role)))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def role_landing(role):
    return {"Owner / Inventory Manager": "dashboard", "Cashier": "dashboard", "Master Baker": "ingredients"}.get(role, "dashboard")


SALES_ROLES = ("Owner / Inventory Manager", "Cashier")
ALL_ROLES = ("Owner / Inventory Manager", "Cashier", "Master Baker")


def customer_balance(customer_id):
    credit_sales = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        Sale.customer_id == customer_id, Sale.payment_method == "Credit", Sale.status == "Completed"
    ).scalar()
    payments = db.session.query(func.coalesce(func.sum(CreditPayment.amount), 0)).filter(
        CreditPayment.customer_id == customer_id
    ).scalar()
    return Decimal(str(credit_sales)) - Decimal(str(payments))


@app.context_processor
def inject_inventory_alerts():
    if not current_user.is_authenticated:
        return {"inventory_alert_count": 0, "inventory_alert_items": [], "csrf_token": generate_csrf}
    try:
        rows = InventoryItem.query.order_by(InventoryItem.item_name).all()
        alerts = [item for item in rows if item.stock_status != "In stock"]
        return {"inventory_alert_count": len(alerts), "inventory_alert_items": alerts, "csrf_token": generate_csrf}
    except Exception:
        return {"inventory_alert_count": 0, "inventory_alert_items": [], "csrf_token": generate_csrf}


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
        return redirect(url_for(role_landing(current_user.role)))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(role_landing(current_user.role)))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        ip = request.remote_addr or "unknown"
        cutoff = datetime.utcnow() - __import__("datetime").timedelta(minutes=15)
        recent_failures = LoginAttempt.query.filter_by(username=username, ip_address=ip, succeeded=False).filter(LoginAttempt.attempted_at >= cutoff).count()
        if recent_failures >= 5:
            flash("Too many failed login attempts. Try again in 15 minutes.", "error")
            return render_template("login.html"), 429
        user = User.query.filter_by(username=username, is_active=True).first()
        success = bool(user and user.check_password(password))
        db.session.add(LoginAttempt(username=username[:80] or "unknown", ip_address=ip[:64], succeeded=success))
        db.session.commit()
        if success:
            LoginAttempt.query.filter_by(username=username, ip_address=ip, succeeded=False).delete()
            db.session.commit()
            login_user(user)
            return redirect(url_for(role_landing(user.role)))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/dashboard")
@roles_required(*ALL_ROLES)
def dashboard():
    local_now = datetime.now(ZoneInfo("Asia/Manila"))
    today = local_now.date()
    day_start = (local_now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=8)).replace(tzinfo=None)
    day_end = day_start + timedelta(days=1)
    today_query = Sale.query.filter(Sale.status == "Completed", Sale.created_at >= day_start, Sale.created_at < day_end)
    today_sales = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.status == "Completed", Sale.created_at >= day_start, Sale.created_at < day_end).scalar()
    today_cash = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.status == "Completed", Sale.created_at >= day_start, Sale.created_at < day_end, Sale.payment_method == "Cash").scalar()
    today_credit = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.status == "Completed", Sale.created_at >= day_start, Sale.created_at < day_end, Sale.payment_method == "Credit").scalar()
    today_count = today_query.count()
    recent_sales = Sale.query.filter_by(status="Completed").order_by(Sale.created_at.desc()).limit(6).all()
    low_items = [x for x in InventoryItem.query.all() if x.stock_status != "In stock"]
    return render_template("dashboard.html", today_sales=today_sales, today_cash=today_cash, today_credit=today_credit, today_count=today_count, sales_count=Sale.query.count(),
        product_count=Product.query.count(), low_items=low_items, recent_sales=recent_sales,
        inventory_count=InventoryItem.query.count())


@app.route("/pos")
@roles_required(*ALL_ROLES)
def pos():
    return redirect(url_for("sales"))


@app.route("/orders")
@roles_required(*ALL_ROLES)
def orders():
    rows = Sale.query.order_by(Sale.created_at.desc()).limit(100).all()
    return render_template("module_table.html", title="Orders", subtitle="Walk-in and on-call orders recorded through POS.", rows=rows, module="orders")


@app.route("/products", methods=["GET", "POST"])
@roles_required("Owner / Inventory Manager")
def products_page():
    if request.method == "POST":
        try:
            product_id = request.form.get("product_id", "").strip()
            name = request.form.get("product_name", "").strip()
            category = request.form.get("category", "").strip()
            price = money(request.form.get("unit_price", ""))
            stock = int(request.form.get("stock_quantity", "0"))
            if not product_id or not name or not category or stock < 0:
                raise ValueError("Complete all product fields with valid non-negative stock.")
            product = db.session.get(Product, product_id)
            if product:
                product.product_name, product.category, product.unit_price = name, category, price
                delta = stock - product.stock_quantity
                product.stock_quantity = stock
                if delta:
                    db.session.add(InventoryMovement(product_id=product.product_id, movement_type="Stock adjustment", quantity_change=delta, balance_after=stock, reference="Product edit", created_by=current_user.id))
            else:
                product = Product(product_id=product_id, product_name=name, category=category, unit_price=price, quantity_sold=0, total_sales=0, stock_quantity=stock)
                db.session.add(product)
                if stock:
                    db.session.flush()
                    db.session.add(InventoryMovement(product_id=product.product_id, movement_type="Opening stock", quantity_change=stock, balance_after=stock, reference="Product setup", created_by=current_user.id))
            db.session.commit()
            flash("Product saved successfully.", "success")
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "error")
        return redirect(url_for("products_page"))
    show_inactive = request.args.get("show_inactive", "0") == "1"
    product_query = Product.query
    if not show_inactive:
        product_query = product_query.filter_by(is_active=True)
    rows = product_query.order_by(Product.product_name).all()
    return render_template("products.html", products=rows, show_inactive=show_inactive)


@app.route("/customers", methods=["GET", "POST"])
@roles_required("Owner / Inventory Manager")
def customers_page():
    if request.method == "POST":
        try:
            customer_id = request.form.get("customer_id", "").strip()
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            limit = money(request.form.get("credit_limit", "0"))
            if not name:
                raise ValueError("Customer name is required.")
            customer = db.session.get(Customer, int(customer_id)) if customer_id else Customer(name=name, phone=phone, credit_limit=limit)
            if customer_id and not customer:
                raise ValueError("Customer not found.")
            if limit < customer_balance(customer.id) if customer_id else False:
                raise ValueError("Credit limit cannot be lower than the customer's current balance.")
            customer.name, customer.phone, customer.credit_limit = name, phone, limit
            db.session.add(customer)
            db.session.commit()
            flash("Customer saved successfully.", "success")
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "error")
        return redirect(url_for("customers_page"))
    show_inactive = request.args.get("show_inactive", "0") == "1"
    customer_query = Customer.query
    if not show_inactive:
        customer_query = customer_query.filter_by(is_active=True)
    customers = customer_query.order_by(Customer.name).all()
    return render_template("customers.html", customers=customers, balances={c.id: customer_balance(c.id) for c in customers}, show_inactive=show_inactive)


@app.route("/products/<string:product_id>/deactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def deactivate_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    product.is_active = False
    db.session.commit()
    flash("Product deactivated. Existing sales history was preserved.", "success")
    return redirect(url_for("products_page", show_inactive=request.args.get("show_inactive", "0")))


@app.route("/products/<string:product_id>/reactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def reactivate_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)
    product.is_active = True
    db.session.commit()
    flash("Product reactivated.", "success")
    return redirect(url_for("products_page", show_inactive="1"))


@app.route("/customers/<int:customer_id>/deactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def deactivate_customer(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        abort(404)
    customer.is_active = False
    db.session.commit()
    flash("Customer deactivated. Credit and payment history was preserved.", "success")
    return redirect(url_for("customers_page", show_inactive=request.args.get("show_inactive", "0")))


@app.route("/customers/<int:customer_id>/reactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def reactivate_customer(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        abort(404)
    customer.is_active = True
    db.session.commit()
    flash("Customer reactivated.", "success")
    return redirect(url_for("customers_page", show_inactive="1"))


@app.route("/ingredients")
@roles_required(*ALL_ROLES)
def ingredients():
    rows = InventoryItem.query.filter(func.lower(InventoryItem.category).like("%ingredient%")).order_by(InventoryItem.item_name).all()
    return render_template("module_table.html", title="Ingredients", subtitle="Track baking ingredients, quantities, units, and reorder thresholds.", rows=rows, module="ingredients", can_manage=current_user.role == "Owner / Inventory Manager")


@app.route("/suppliers", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def suppliers():
    if request.method == "POST":
        if current_user.role != "Owner / Inventory Manager":
            flash("Only the Owner / Inventory Manager can manage suppliers.", "error")
            return redirect(url_for("suppliers"))
        name = request.form.get("name", "").strip()
        if not name:
            flash("Supplier name is required.", "error")
        elif Supplier.query.filter_by(name=name).first():
            flash("That supplier already exists.", "error")
        else:
            db.session.add(Supplier(name=name, contact_person=request.form.get("contact_person", "").strip(),
                phone=request.form.get("phone", "").strip(), email=request.form.get("email", "").strip(),
                supplies=request.form.get("supplies", "").strip()))
            db.session.commit()
            flash("Supplier added.", "success")
        return redirect(url_for("suppliers"))
    return render_template("module_table.html", title="Suppliers", subtitle="Maintain bakery supplier contacts and supplied items.", rows=Supplier.query.order_by(Supplier.name).all(), module="suppliers", can_manage=current_user.role == "Owner / Inventory Manager")


@app.route("/calendar", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def calendar():
    if request.method == "POST":
        try:
            event_date = datetime.strptime(request.form.get("event_date", ""), "%Y-%m-%d").date()
            title = request.form.get("title", "").strip()
            if not title:
                raise ValueError
            db.session.add(CalendarEvent(title=title, event_date=event_date,
                event_type=request.form.get("event_type", "General"), notes=request.form.get("notes", "").strip()))
            db.session.commit()
            flash("Calendar event saved.", "success")
        except ValueError:
            db.session.rollback()
            flash("Enter a valid event title and date.", "error")
        return redirect(url_for("calendar"))
    events = CalendarEvent.query.order_by(CalendarEvent.event_date).all()
    return render_template("module_table.html", title="Calendar", subtitle="Plan deliveries, inventory counts, production, and order deadlines.", rows=events, module="calendar", can_manage=current_user.role == "Owner / Inventory Manager")


@app.route("/reports")
@roles_required(*ALL_ROLES)
def reports():
    sales_rows = Sale.query.filter_by(status="Completed").order_by(Sale.created_at.desc()).all()
    total = sum((Decimal(str(x.total)) for x in sales_rows), Decimal("0.00"))
    cash = sum((Decimal(str(x.total)) for x in sales_rows if x.payment_method == "Cash"), Decimal("0.00"))
    credit = sum((Decimal(str(x.total)) for x in sales_rows if x.payment_method == "Credit"), Decimal("0.00"))
    local_today = datetime.now(ZoneInfo("Asia/Manila")).date()
    today_rows = [x for x in sales_rows if (x.created_at + timedelta(hours=8)).date() == local_today]
    today_total = sum((Decimal(str(x.total)) for x in today_rows), Decimal("0.00"))
    today_cash = sum((Decimal(str(x.total)) for x in today_rows if x.payment_method == "Cash"), Decimal("0.00"))
    today_credit = sum((Decimal(str(x.total)) for x in today_rows if x.payment_method == "Credit"), Decimal("0.00"))
    return render_template("reports.html", sales_rows=sales_rows, total=total, cash=cash, credit=credit, today_total=today_total, today_cash=today_cash, today_credit=today_credit, today_count=len(today_rows), active_count=len(sales_rows))


@app.route("/settings", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def settings():
    if request.method == "POST":
        old = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        if not current_user.check_password(old):
            flash("Current password is incorrect.", "error")
        elif len(new) < 8:
            flash("New password must be at least 8 characters.", "error")
        else:
            current_user.set_password(new)
            db.session.commit()
            flash("Password updated.", "success")
        return redirect(url_for("settings"))
    show_inactive_accounts = request.args.get("show_inactive", "0") == "1"
    users = []
    if current_user.role == "Owner / Inventory Manager":
        user_query = User.query
        if not show_inactive_accounts:
            user_query = user_query.filter_by(is_active=True)
        users = user_query.order_by(User.username).all()
    return render_template("settings.html", users=users, show_inactive_accounts=show_inactive_accounts)


@app.route("/users/<int:user_id>/deactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def deactivate_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "error")
        return redirect(url_for("settings"))
    if user.role == "Owner / Inventory Manager" and User.query.filter_by(role="Owner / Inventory Manager", is_active=True).count() <= 1:
        flash("The last active owner account cannot be deactivated.", "error")
        return redirect(url_for("settings"))
    user.is_active = False
    db.session.commit()
    flash("User account deactivated.", "success")
    return redirect(url_for("settings", show_inactive=1))


@app.route("/users/<int:user_id>/reactivate", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def reactivate_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    user.is_active = True
    db.session.commit()
    flash("User account reactivated.", "success")
    return redirect(url_for("settings", show_inactive=1))


@app.route("/sales")
@roles_required(*ALL_ROLES)
def sales():
    sales_rows = Sale.query.order_by(Sale.created_at.desc()).limit(100).all()
    products = Product.query.filter_by(is_active=True).order_by(Product.product_name).all()
    customers = Customer.query.filter_by(is_active=True).order_by(Customer.name).all()
    customer_data = [
        {"id": c.id, "name": c.name, "phone": c.phone or "",
         "credit_limit": str(c.credit_limit), "balance": str(customer_balance(c.id))}
        for c in customers
    ]
    return render_template(
        "sales.html", sales=sales_rows, products=products, customers=customer_data,
        can_record=current_user.role in SALES_ROLES,
        can_void=current_user.role == "Owner / Inventory Manager"
    )


@app.route("/inventory", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def inventory():
    if request.method == "POST":
        if current_user.role != "Owner / Inventory Manager":
            flash("Only the Owner / Inventory Manager can change inventory records.", "error")
            return redirect(url_for("inventory"))
        try:
            name = request.form.get("item_name", "").strip()
            category = request.form.get("category", "Ingredients").strip() or "Ingredients"
            unit = request.form.get("unit", "pcs").strip() or "pcs"
            quantity = Decimal(request.form.get("quantity_on_hand", "0"))
            reorder = Decimal(request.form.get("reorder_level", "0"))
            if not name or quantity < 0 or reorder < 0:
                raise ValueError
            item = InventoryItem.query.filter(func.lower(InventoryItem.item_name) == name.lower()).first()
            if item:
                previous = Decimal(str(item.quantity_on_hand))
                item.category, item.unit = category, unit
                item.quantity_on_hand, item.reorder_level = quantity, reorder
                delta = quantity - previous
                if delta:
                    db.session.add(InventoryMovement(inventory_item=item, movement_type="Stock adjustment", quantity_change=delta, balance_after=quantity, reference="Manual inventory update", created_by=current_user.id))
                flash("Inventory item updated.", "success")
            else:
                item = InventoryItem(item_name=name, category=category,
                    unit=unit, quantity_on_hand=quantity, reorder_level=reorder)
                db.session.add(item)
                db.session.flush()
                if quantity:
                    db.session.add(InventoryMovement(inventory_item=item, movement_type="Opening stock", quantity_change=quantity, balance_after=quantity, reference="Inventory setup", created_by=current_user.id))
                flash("Inventory item added.", "success")
            db.session.commit()
        except (ValueError, InvalidOperation):
            db.session.rollback()
            flash("Enter a valid item name and non-negative stock quantities.", "error")
        return redirect(url_for("inventory"))
    items = InventoryItem.query.order_by(InventoryItem.item_name).all()
    return render_template("inventory.html", items=items,
        can_manage=current_user.role == "Owner / Inventory Manager")


@app.route("/deliveries", methods=["GET", "POST"])
@roles_required("Owner / Inventory Manager")
def deliveries():
    if request.method == "POST":
        try:
            item_id = int(request.form.get("inventory_item_id", ""))
            quantity = Decimal(request.form.get("quantity", ""))
            supplier = request.form.get("supplier", "").strip()
            notes = request.form.get("notes", "").strip()
            item = db.session.get(InventoryItem, item_id)
            if not item or quantity <= 0:
                raise ValueError("Choose an item and enter a delivery quantity greater than zero.")
            item.quantity_on_hand = Decimal(str(item.quantity_on_hand)) + quantity
            db.session.add(InventoryMovement(inventory_item_id=item.id, movement_type="Delivery", quantity_change=quantity, balance_after=item.quantity_on_hand, reference=supplier, notes=notes, created_by=current_user.id))
            db.session.commit()
            flash("Stock delivery recorded and inventory updated.", "success")
        except (ValueError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "error")
        return redirect(url_for("deliveries"))
    items = InventoryItem.query.order_by(InventoryItem.item_name).all()
    movements = InventoryMovement.query.order_by(InventoryMovement.created_at.desc()).limit(200).all()
    return render_template("deliveries.html", items=items, movements=movements)


@app.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def adjust_inventory(item_id):
    item = db.session.get(InventoryItem, item_id)
    if not item:
        flash("Inventory item not found.", "error")
        return redirect(url_for("inventory"))
    try:
        quantity = Decimal(request.form.get("quantity_on_hand", ""))
        reorder = Decimal(request.form.get("reorder_level", ""))
        if quantity < 0 or reorder < 0:
            raise ValueError
        previous = Decimal(str(item.quantity_on_hand))
        item.quantity_on_hand = quantity
        item.reorder_level = reorder
        item.updated_at = datetime.utcnow()
        delta = quantity - previous
        if delta:
            db.session.add(InventoryMovement(inventory_item=item, movement_type="Stock adjustment", quantity_change=delta, balance_after=quantity, reference="Manual stock adjustment", created_by=current_user.id))
        db.session.commit()
        flash("Stock quantity updated.", "success")
    except (ValueError, InvalidOperation):
        db.session.rollback()
        flash("Enter valid non-negative quantities.", "error")
    return redirect(url_for("inventory"))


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
        if customer_id and (not customer or not customer.is_active):
            raise ValueError("Selected customer was not found or is inactive.")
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
            if not product or not product.is_active:
                raise ValueError("A selected product is unavailable or inactive.")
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
        requested_stock = {}
        for product, quantity, unit_price, line_total in items:
            requested_stock[product.product_id] = requested_stock.get(product.product_id, 0) + quantity
        for product, requested_quantity in requested_stock.items():
            stocked_product = db.session.get(Product, product)
            if stocked_product.stock_quantity < requested_quantity:
                raise ValueError(f"Insufficient finished-product stock for {stocked_product.product_name}. Available: {stocked_product.stock_quantity}.")
        for product, quantity, unit_price, line_total in items:
            product.stock_quantity -= quantity
            db.session.add(InventoryMovement(product_id=product.product_id, movement_type="Sale", quantity_change=-quantity, balance_after=product.stock_quantity, reference=sale.order_number, notes="Automatic deduction from sale", created_by=current_user.id))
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


@app.route("/sales/<int:sale_id>/void", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def void_sale(sale_id):
    sale = Sale.query.filter_by(id=sale_id).with_for_update().first()
    if not sale:
        abort(404)
    if sale.status == "Voided":
        flash("This sale has already been voided.", "error")
        return redirect(url_for("sales"))
    if sale.status != "Completed":
        flash("Only completed sales can be voided.", "error")
        return redirect(url_for("sales"))
    try:
        if sale.payment_method == "Credit" and sale.customer_id is not None:
            remaining_credit_sales = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(
                Sale.customer_id == sale.customer_id, Sale.payment_method == "Credit",
                Sale.status == "Completed", Sale.id != sale.id
            ).scalar()
            payments = db.session.query(func.coalesce(func.sum(CreditPayment.amount), 0)).filter(
                CreditPayment.customer_id == sale.customer_id
            ).scalar()
            if Decimal(str(remaining_credit_sales)) - Decimal(str(payments)) < 0:
                flash("This credit sale cannot be voided because recorded customer payments would exceed the remaining completed credit sales. Review the payment history first.", "error")
                return redirect(url_for("sales"))
        claimed = db.session.query(Sale).filter(
            Sale.id == sale.id, Sale.status == "Completed"
        ).update({Sale.status: "Voided"}, synchronize_session=False)
        if claimed != 1:
            db.session.rollback()
            flash("This sale has already been voided.", "error")
            return redirect(url_for("sales"))
        void_quantities = {}
        void_totals = {}
        for item in sale.items:
            void_quantities[item.product_id] = void_quantities.get(item.product_id, 0) + item.quantity
            void_totals[item.product_id] = void_totals.get(item.product_id, Decimal("0.00")) + Decimal(str(item.line_total))
        for product_id, quantity in void_quantities.items():
            product = db.session.get(Product, product_id)
            if not product:
                raise ValueError(f"Product {product_id} is missing; sale was not voided.")
            existing_adjustment = InventoryMovement.query.filter_by(
                product_id=product_id, movement_type="Sale void", reference=sale.order_number
            ).first()
            if not existing_adjustment:
                product.stock_quantity += quantity
                product.quantity_sold = max(0, product.quantity_sold - quantity)
                product.total_sales = max(Decimal("0.00"), (Decimal(str(product.total_sales)) - void_totals[product_id]).quantize(Decimal("0.01")))
                db.session.add(InventoryMovement(
                    product_id=product_id, movement_type="Sale void",
                    quantity_change=quantity, balance_after=product.stock_quantity,
                    reference=sale.order_number, notes="Finished stock restored from voided sale",
                    created_by=current_user.id
                ))
        sale.status = "Voided"
        db.session.commit()
        flash("Sale voided. Its history was retained and finished-product stock restored.", "success")
    except (ValueError, InvalidOperation) as exc:
        db.session.rollback()
        flash(str(exc), "error")
    return redirect(url_for("sales"))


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
    rows = Customer.query.filter_by(is_active=True).order_by(Customer.name).all()
    return jsonify([
        {"id": c.id, "name": c.name, "credit_limit": str(c.credit_limit),
         "balance": str(customer_balance(c.id))}
        for c in rows
    ])


@app.cli.command("init-db")
def init_db():
    """Create tables and add sample products/customers if the database is empty."""
    ensure_database_schema()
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
                    total_sales=Decimal(row["total_sales"]), stock_quantity=0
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


@app.cli.command("apply-check-constraints")
def apply_check_constraints():
    """
    Add the CHECK constraints declared in the SQLAlchemy models to an
    existing PostgreSQL database. Existing rows are checked first.
    This command does not delete or rewrite records.
    """
    if db.engine.dialect.name != "postgresql":
        raise click.ClickException(
            "This command is for PostgreSQL (such as the Render database). "
            "For an existing SQLite database, use an Alembic batch migration."
        )

    inspector = inspect(db.engine)
    pending = []
    invalid_rows = []

    for table in db.metadata.sorted_tables:
        if not inspector.has_table(table.name, schema=table.schema):
            continue

        existing_names = {
            item.get("name")
            for item in inspector.get_check_constraints(
                table.name, schema=table.schema
            )
        }

        for constraint in table.constraints:
            if not isinstance(constraint, CheckConstraint):
                continue
            if not constraint.name or constraint.name in existing_names:
                continue

            condition = str(constraint.sqltext)
            preparer = db.engine.dialect.identifier_preparer
            table_name = preparer.quote(table.name)
            if table.schema:
                table_name = (
                    preparer.quote_schema(table.schema) + "." + table_name
                )

            invalid_count = db.session.execute(
                text(
                    f"SELECT COUNT(*) FROM {table_name} "
                    f"WHERE NOT ({condition})"
                )
            ).scalar()

            if invalid_count:
                invalid_rows.append(
                    f"{table.name}.{constraint.name}: "
                    f"{invalid_count} existing row(s) violate the rule"
                )
            else:
                pending.append((table_name, constraint.name, condition))

    if invalid_rows:
        raise click.ClickException(
            "No constraints were added because existing data must be "
            "corrected first:\n- " + "\n- ".join(invalid_rows)
        )

    if not pending:
        click.echo("All declared CHECK constraints are already present.")
        return

    try:
        with db.engine.begin() as connection:
            for table_name, constraint_name, condition in pending:
                quoted_constraint = (
                    db.engine.dialect.identifier_preparer.quote(
                        constraint_name
                    )
                )
                connection.execute(
                    text(
                        f"ALTER TABLE {table_name} "
                        f"ADD CONSTRAINT {quoted_constraint} "
                        f"CHECK ({condition})"
                    )
                )
    except Exception as exc:
        raise click.ClickException(
            "Could not apply the CHECK constraints. The database "
            "transaction was rolled back. Review the error and database "
            f"schema before retrying. Details: {exc}"
        )

    click.echo(f"Successfully added {len(pending)} CHECK constraint(s).")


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



@app.cli.command("demo-stock")
@click.option("--quantity", default=50, type=click.IntRange(1, 10000), show_default=True)
@click.option("--owner", default="owner", show_default=True)
def demo_stock(quantity, owner):
    """Initialize untouched sample products for local SQLite demonstrations only."""
    if db.engine.url.get_backend_name() != "sqlite":
        raise click.ClickException("Demo stock is restricted to local SQLite databases.")
    user = User.query.filter_by(username=owner, role="Owner / Inventory Manager").first()
    if user is None:
        raise click.ClickException("Create the owner account first.")
    seed_file = Path(__file__).with_name("product_seed.csv")
    with seed_file.open(newline="", encoding="utf-8") as csv_file:
        ids = {row["product_id"] for row in csv.DictReader(csv_file)}
    rows = Product.query.filter(Product.product_id.in_(ids), Product.stock_quantity == 0).all()
    rows = [p for p in rows if not InventoryMovement.query.filter_by(product_id=p.product_id).first()]
    if not rows:
        click.echo("No untouched zero-stock sample products found.")
        return
    click.confirm(f"Set {len(rows)} untouched sample products to {quantity} demo units each?", abort=True)
    for product in rows:
        product.stock_quantity = quantity
        db.session.add(InventoryMovement(product_id=product.product_id, movement_type="Opening stock", quantity_change=quantity, balance_after=quantity, reference="Local demo setup", created_by=user.id))
    db.session.commit()
    click.echo(f"Initialized demo stock for {len(rows)} products.")


if __name__ == "__main__":
    app.run(debug=True)
    
