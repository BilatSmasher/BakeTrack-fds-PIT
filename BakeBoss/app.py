import os
import csv
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation

import click
from flask import Flask, flash, jsonify, redirect, render_template, render_template_string, request, url_for, session, abort
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, text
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
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime)
    deleted_by = db.Column(db.Integer, db.ForeignKey("app_user.id"))


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    credit_limit = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime)
    deleted_by = db.Column(db.Integer, db.ForeignKey("app_user.id"))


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


class InventoryItem(db.Model):
    __tablename__ = "inventory_item"
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(120), nullable=False, unique=True)
    category = db.Column(db.String(60), nullable=False, default="Ingredients")
    quantity_on_hand = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    unit = db.Column(db.String(20), nullable=False, default="pcs")
    reorder_level = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def stock_status(self):
        quantity = Decimal(str(self.quantity_on_hand))
        threshold = Decimal(str(self.reorder_level))
        if quantity <= 0:
            return "Out of stock"
        if quantity <= threshold:
            return "Low stock"
        return "In stock"
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime)
    deleted_by = db.Column(db.Integer, db.ForeignKey("app_user.id"))


class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    contact_person = db.Column(db.String(120), default="")
    phone = db.Column(db.String(40), default="")
    email = db.Column(db.String(120), default="")
    supplies = db.Column(db.String(180), default="")
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime)
    deleted_by = db.Column(db.Integer, db.ForeignKey("app_user.id"))


class CalendarEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    event_date = db.Column(db.Date, nullable=False)
    event_type = db.Column(db.String(40), default="General")
    notes = db.Column(db.String(255), default="")
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)
    deleted_at = db.Column(db.DateTime)
    deleted_by = db.Column(db.Integer, db.ForeignKey("app_user.id"))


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


class LoginAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, index=True)
    ip_address = db.Column(db.String(64), nullable=False, index=True)
    attempted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    succeeded = db.Column(db.Boolean, nullable=False, default=False)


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
        Sale.customer_id == customer_id, Sale.payment_method == "Credit"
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
        rows = InventoryItem.query.filter_by(is_deleted=False).order_by(InventoryItem.item_name).all()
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
        cutoff = datetime.utcnow() - timedelta(minutes=15)
        recent_failures = LoginAttempt.query.filter_by(username=username, ip_address=ip, succeeded=False).filter(LoginAttempt.attempted_at >= cutoff).count()
        if recent_failures >= 5:
            flash("Too many failed login attempts. Try again in 15 minutes.", "error")
            return render_template("login.html"), 429
        user = User.query.filter_by(username=username).first()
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
    today_query = Sale.query.filter(Sale.created_at >= day_start, Sale.created_at < day_end)
    today_sales = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.created_at >= day_start, Sale.created_at < day_end).scalar()
    today_cash = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.created_at >= day_start, Sale.created_at < day_end, Sale.payment_method == "Cash").scalar()
    today_credit = db.session.query(func.coalesce(func.sum(Sale.total), 0)).filter(Sale.created_at >= day_start, Sale.created_at < day_end, Sale.payment_method == "Credit").scalar()
    today_count = today_query.count()
    recent_sales = Sale.query.order_by(Sale.created_at.desc()).limit(6).all()
    low_items = [x for x in InventoryItem.query.filter_by(is_deleted=False).all() if x.stock_status != "In stock"]
    return render_template("dashboard.html", today_sales=today_sales, today_cash=today_cash, today_credit=today_credit, today_count=today_count, sales_count=Sale.query.count(),
        product_count=Product.query.filter_by(is_deleted=False).count(), low_items=low_items, recent_sales=recent_sales,
        inventory_count=InventoryItem.query.filter_by(is_deleted=False).count())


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
            if product and product.is_deleted:
                raise ValueError("This product is in Deleted Records. Restore it before editing.")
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
    rows = Product.query.filter_by(is_deleted=False).order_by(Product.product_name).all()
    return render_template("products.html", products=rows)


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
            customer = Customer.query.filter_by(id=int(customer_id), is_deleted=False).first() if customer_id else Customer(name=name, phone=phone, credit_limit=limit)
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
    customers = Customer.query.filter_by(is_deleted=False).order_by(Customer.name).all()
    return render_template("customers.html", customers=customers, balances={c.id: customer_balance(c.id) for c in customers})


@app.route("/ingredients")
@roles_required(*ALL_ROLES)
def ingredients():
    rows = InventoryItem.query.filter_by(is_deleted=False).filter(func.lower(InventoryItem.category).like("%ingredient%")).order_by(InventoryItem.item_name).all()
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
    return render_template("module_table.html", title="Suppliers", subtitle="Maintain bakery supplier contacts and supplied items.", rows=Supplier.query.filter_by(is_deleted=False).order_by(Supplier.name).all(), module="suppliers", can_manage=current_user.role == "Owner / Inventory Manager")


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
    events = CalendarEvent.query.filter_by(is_deleted=False).order_by(CalendarEvent.event_date).all()
    return render_template("module_table.html", title="Calendar", subtitle="Plan deliveries, inventory counts, production, and order deadlines.", rows=events, module="calendar", can_manage=current_user.role == "Owner / Inventory Manager")


@app.route("/reports")
@roles_required(*ALL_ROLES)
def reports():
    sales_rows = Sale.query.order_by(Sale.created_at.desc()).all()
    total = sum((Decimal(str(x.total)) for x in sales_rows), Decimal("0.00"))
    cash = sum((Decimal(str(x.total)) for x in sales_rows if x.payment_method == "Cash"), Decimal("0.00"))
    credit = sum((Decimal(str(x.total)) for x in sales_rows if x.payment_method == "Credit"), Decimal("0.00"))
    local_today = datetime.now(ZoneInfo("Asia/Manila")).date()
    today_rows = [x for x in sales_rows if (x.created_at + timedelta(hours=8)).date() == local_today]
    today_total = sum((Decimal(str(x.total)) for x in today_rows), Decimal("0.00"))
    today_cash = sum((Decimal(str(x.total)) for x in today_rows if x.payment_method == "Cash"), Decimal("0.00"))
    today_credit = sum((Decimal(str(x.total)) for x in today_rows if x.payment_method == "Credit"), Decimal("0.00"))
    return render_template("reports.html", sales_rows=sales_rows, total=total, cash=cash, credit=credit, today_total=today_total, today_cash=today_cash, today_credit=today_credit, today_count=len(today_rows))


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
    return render_template("settings.html")


@app.route("/sales")
@roles_required(*ALL_ROLES)
def sales():
    sales_rows = Sale.query.order_by(Sale.created_at.desc()).limit(100).all()
    products = Product.query.filter_by(is_deleted=False).order_by(Product.product_name).all()
    customers = Customer.query.filter_by(is_deleted=False).order_by(Customer.name).all()
    customer_data = [
        {"id": c.id, "name": c.name, "phone": c.phone or "",
         "credit_limit": str(c.credit_limit), "balance": str(customer_balance(c.id))}
        for c in customers
    ]
    return render_template(
        "sales.html", sales=sales_rows, products=products, customers=customer_data,
        can_record=current_user.role in SALES_ROLES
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
            item = InventoryItem.query.filter_by(is_deleted=False).filter(func.lower(InventoryItem.item_name) == name.lower()).first()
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
    items = InventoryItem.query.filter_by(is_deleted=False).order_by(InventoryItem.item_name).all()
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
            item = InventoryItem.query.filter_by(id=item_id, is_deleted=False).first()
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
    items = InventoryItem.query.filter_by(is_deleted=False).order_by(InventoryItem.item_name).all()
    movements = InventoryMovement.query.order_by(InventoryMovement.created_at.desc()).limit(200).all()
    return render_template("deliveries.html", items=items, movements=movements)


@app.route("/inventory/<int:item_id>/adjust", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def adjust_inventory(item_id):
    item = InventoryItem.query.filter_by(id=item_id, is_deleted=False).first()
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
        customer = Customer.query.filter_by(id=customer_id, is_deleted=False).first() if customer_id else None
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
            product = Product.query.filter_by(product_id=str(raw.get("product_id", "")), is_deleted=False).first()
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


@app.route("/api/customers/<int:customer_id>/payment", methods=["POST"])
@roles_required(*SALES_ROLES)
def record_credit_payment(customer_id):
    customer = Customer.query.filter_by(id=customer_id, is_deleted=False).first()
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
    rows = Customer.query.filter_by(is_deleted=False).order_by(Customer.name).all()
    return jsonify([
        {"id": c.id, "name": c.name, "credit_limit": str(c.credit_limit),
         "balance": str(customer_balance(c.id))}
        for c in rows
    ])



SOFT_DELETE_MODELS = {
    "products": (Product, "product_id", "product_name"),
    "customers": (Customer, "id", "name"),
    "inventory": (InventoryItem, "id", "item_name"),
    "suppliers": (Supplier, "id", "name"),
    "calendar": (CalendarEvent, "id", "title"),
}


def ensure_soft_delete_columns():
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    for table_name in ("sample_product_dataset", "customer", "inventory_item", "supplier", "calendar_event"):
        if table_name not in tables:
            continue
        existing = {column["name"] for column in inspector.get_columns(table_name)}
        quoted_table = db.engine.dialect.identifier_preparer.quote(table_name)
        additions = {
            "is_deleted": "BOOLEAN NOT NULL DEFAULT FALSE",
            "deleted_at": "TIMESTAMP",
            "deleted_by": "INTEGER",
        }
        for column_name, sql_type in additions.items():
            if column_name not in existing:
                quoted_column = db.engine.dialect.identifier_preparer.quote(column_name)
                db.session.execute(text(
                    f"ALTER TABLE {quoted_table} ADD COLUMN {quoted_column} {sql_type}"
                ))
    db.session.commit()


@app.route("/deleted-records")
@roles_required("Owner / Inventory Manager")
def deleted_records():
    records = []
    for kind, (model, key_name, label_name) in SOFT_DELETE_MODELS.items():
        query = model.query.filter_by(is_deleted=True)
        for item in query.all():
            records.append({
                "kind": kind,
                "id": getattr(item, key_name),
                "label": getattr(item, label_name),
                "deleted_at": item.deleted_at,
            })
    records.sort(key=lambda item: item["deleted_at"] or datetime.min, reverse=True)
    page = """
    <!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Deleted Records | BakeBoss</title>
    <style>
    body{font-family:Arial,sans-serif;background:#f5f6f8;color:#344054;margin:0;padding:24px}
    main{max-width:900px;margin:auto;background:#fff;padding:24px;border-radius:12px}
    h1{color:#344563;margin-top:0} table{width:100%;border-collapse:collapse}
    th,td{text-align:left;padding:12px;border-bottom:1px solid #e5e7eb}
    button{background:#6b4f3a;color:white;border:0;border-radius:6px;padding:9px 13px;cursor:pointer}
    a{color:#6b4f3a} .muted{color:#667085}
    </style></head><body><main>
    <p><a href="{{ url_for('dashboard') }}">← Back to Dashboard</a></p>
    <h1>Deleted Records</h1>
    <p class="muted">Records here are hidden from normal pages. Restore them when needed.
    Sales, credit payments, and inventory movement history are not deletable from this page.</p>
    {% if records %}
    <table><thead><tr><th>Type</th><th>Record</th><th>Deleted</th><th>Action</th></tr></thead><tbody>
    {% for record in records %}<tr><td>{{ record.kind|title }}</td><td>{{ record.label }}</td>
    <td>{{ record.deleted_at or 'Date not recorded' }}</td><td>
    <form method="post" action="{{ url_for('restore_record', kind=record.kind, record_id=record.id) }}">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <button type="submit">Restore</button></form></td></tr>{% endfor %}
    </tbody></table>{% else %}<p>No deleted records.</p>{% endif %}
    </main></body></html>
    """
    return render_template_string(page, records=records)


@app.route("/records/<kind>/<record_id>/delete", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def soft_delete_record(kind, record_id):
    entry = SOFT_DELETE_MODELS.get(kind)
    if not entry:
        abort(404)
    model, key_name, label_name = entry
    item = db.session.get(model, record_id if key_name == "product_id" else int(record_id))
    if not item or item.is_deleted:
        flash("Record not found or already deleted.", "error")
        return redirect(request.referrer or url_for("dashboard"))

    if isinstance(item, Product) and item.stock_quantity > 0:
        flash("This product still has stock. Adjust or sell the stock before deleting it.", "error")
        return redirect(request.referrer or url_for("dashboard"))
    if isinstance(item, Customer) and customer_balance(item.id) > 0:
        flash("This customer has an unpaid credit balance. Settle the balance before deleting the customer.", "error")
        return redirect(request.referrer or url_for("dashboard"))
    if isinstance(item, InventoryItem) and Decimal(str(item.quantity_on_hand)) > 0:
        flash("This inventory item still has stock. Use the stock first or adjust it before deleting it.", "error")
        return redirect(request.referrer or url_for("dashboard"))

    item.is_deleted = True
    item.deleted_at = datetime.utcnow()
    item.deleted_by = current_user.id
    db.session.commit()
    flash(f"{getattr(item, label_name)} was moved to Deleted Records. It was not permanently erased.", "success")
    return redirect(request.referrer or url_for("deleted_records"))


@app.route("/records/<kind>/<record_id>/restore", methods=["POST"])
@roles_required("Owner / Inventory Manager")
def restore_record(kind, record_id):
    entry = SOFT_DELETE_MODELS.get(kind)
    if not entry:
        abort(404)
    model, key_name, label_name = entry
    item = db.session.get(model, record_id if key_name == "product_id" else int(record_id))
    if not item or not item.is_deleted:
        flash("Deleted record not found.", "error")
        return redirect(url_for("deleted_records"))
    item.is_deleted = False
    item.deleted_at = None
    item.deleted_by = None
    db.session.commit()
    flash(f"{getattr(item, label_name)} was restored.", "success")
    return redirect(url_for("deleted_records"))



CHECK_CONSTRAINTS = [
    ("sample_product_dataset", "ck_product_unit_price_nonnegative", "unit_price >= 0", {"unit_price"}),
    ("sample_product_dataset", "ck_product_quantity_sold_nonnegative", "quantity_sold >= 0", {"quantity_sold"}),
    ("sample_product_dataset", "ck_product_total_sales_nonnegative", "total_sales >= 0", {"total_sales"}),
    ("sample_product_dataset", "ck_product_stock_nonnegative", "stock_quantity >= 0", {"stock_quantity"}),
    ("customer", "ck_customer_credit_limit_nonnegative", "credit_limit >= 0", {"credit_limit"}),
    ("sale", "ck_sale_total_nonnegative", "total >= 0", {"total"}),
    ("sale", "ck_sale_order_type_valid", "order_type IN ('Walk-in', 'On-call')", {"order_type"}),
    ("sale", "ck_sale_payment_method_valid", "payment_method IN ('Cash', 'Credit')", {"payment_method"}),
    ("sale_item", "ck_sale_item_quantity_positive", "quantity > 0", {"quantity"}),
    ("sale_item", "ck_sale_item_unit_price_nonnegative", "unit_price >= 0", {"unit_price"}),
    ("sale_item", "ck_sale_item_line_total_nonnegative", "line_total >= 0", {"line_total"}),
    ("credit_payment", "ck_credit_payment_amount_positive", "amount > 0", {"amount"}),
    ("inventory_item", "ck_inventory_quantity_nonnegative", "quantity_on_hand >= 0", {"quantity_on_hand"}),
    ("inventory_item", "ck_inventory_reorder_nonnegative", "reorder_level >= 0", {"reorder_level"}),
    ("inventory_movement", "ck_inventory_movement_balance_nonnegative", "balance_after >= 0", {"balance_after"}),
    ("inventory_movement", "ck_inventory_movement_type_valid", "movement_type IN ('Opening stock', 'Stock adjustment', 'Delivery', 'Sale', 'Sale void')", {"movement_type"}),
    ("app_user", "ck_app_user_role_valid", "role IN ('Owner / Inventory Manager', 'Cashier', 'Master Baker')", {"role"}),
]


@app.cli.command("apply-constraints")
def apply_constraints():
    """Add supported CHECK constraints to the PostgreSQL database."""
    if db.engine.dialect.name != "postgresql":
        raise click.ClickException("CHECK constraint deployment is intended for PostgreSQL. No changes were made.")

    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())
    preparer = db.engine.dialect.identifier_preparer
    added = 0
    skipped = 0
    problems = []

    for table_name, constraint_name, condition, required_columns in CHECK_CONSTRAINTS:
        if table_name not in existing_tables:
            click.echo(f"SKIPPED {constraint_name}: table {table_name} does not exist.")
            skipped += 1
            continue

        columns = {column["name"] for column in inspector.get_columns(table_name)}
        if not required_columns.issubset(columns):
            missing = ", ".join(sorted(required_columns - columns))
            click.echo(f"SKIPPED {constraint_name}: missing column(s): {missing}.")
            skipped += 1
            continue

        quoted_table = preparer.quote(table_name)
        quoted_constraint = preparer.quote(constraint_name)

        with db.engine.begin() as connection:
            already_exists = connection.execute(
                text("""
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = :constraint_name
                      AND conrelid = to_regclass(:table_name)
                    LIMIT 1
                """),
                {"constraint_name": constraint_name, "table_name": table_name},
            ).first()

            if already_exists:
                click.echo(f"EXISTS {table_name}.{constraint_name}")
                skipped += 1
                continue

            invalid_count = connection.execute(
                text(f"SELECT COUNT(*) FROM {quoted_table} WHERE NOT ({condition})")
            ).scalar_one()

            if invalid_count:
                message = f"{table_name}.{constraint_name}: {invalid_count} existing row(s) violate the rule."
                click.echo(f"NOT ADDED {message}")
                problems.append(message)
                continue

            connection.execute(text(
                f"ALTER TABLE {quoted_table} ADD CONSTRAINT {quoted_constraint} CHECK ({condition})"
            ))
            click.echo(f"ADDED {table_name}.{constraint_name}")
            added += 1

    click.echo(f"Finished: {added} added, {skipped} skipped, {len(problems)} constraint(s) blocked by existing data.")
    if problems:
        raise click.ClickException("Fix the listed existing records, then run 'flask --app app apply-constraints' again.")


@app.cli.command("init-db")
def init_db():
    """Create tables and add sample products/customers if the database is empty."""
    db.create_all()
    ensure_soft_delete_columns()
    inspector = inspect(db.engine)
    if "sample_product_dataset" not in inspector.get_table_names():
        raise click.ClickException("The sample_product_dataset table was not created. Check the Product model and database connection.")
    columns = {column["name"] for column in inspector.get_columns("sample_product_dataset")}
    if "stock_quantity" not in columns:
        db.session.execute(text("ALTER TABLE sample_product_dataset ADD COLUMN stock_quantity INTEGER NOT NULL DEFAULT 0"))
        db.session.commit()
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
 
