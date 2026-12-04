CREATE TABLE IF NOT EXISTS app_user (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(40) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_app_user_role
        CHECK (role IN ('Owner / Inventory Manager',
                        'Cashier', 'Master Baker'))
);

CREATE TABLE IF NOT EXISTS sample_product_dataset (
    product_id VARCHAR(10) PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL,
    quantity_sold INTEGER NOT NULL,
    total_sales NUMERIC(10,2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_product_unit_price_nonnegative
        CHECK (unit_price >= 0),
    CONSTRAINT ck_product_quantity_sold_nonnegative
        CHECK (quantity_sold >= 0),
    CONSTRAINT ck_product_total_sales_nonnegative
        CHECK (total_sales >= 0),
    CONSTRAINT ck_product_stock_quantity_nonnegative
        CHECK (stock_quantity >= 0)
);

CREATE TABLE IF NOT EXISTS customer (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    phone VARCHAR(40),
    credit_limit NUMERIC(10,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_customer_credit_limit_nonnegative
        CHECK (credit_limit >= 0)
);

CREATE TABLE IF NOT EXISTS sale (
    id SERIAL PRIMARY KEY,
    order_number VARCHAR(30) UNIQUE NOT NULL,
    order_type VARCHAR(20) NOT NULL,
    customer_id INTEGER REFERENCES customer(id),
    customer_name VARCHAR(120),
    contact_number VARCHAR(40),
    payment_method VARCHAR(10) NOT NULL,
    total NUMERIC(10,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Completed',
    created_at TIMESTAMP NOT NULL,
    created_by INTEGER NOT NULL REFERENCES app_user(id),
    CONSTRAINT ck_sale_order_type
        CHECK (order_type IN ('Walk-in', 'On-call')),
    CONSTRAINT ck_sale_payment_method
        CHECK (payment_method IN ('Cash', 'Credit')),
    CONSTRAINT ck_sale_total_nonnegative
        CHECK (total >= 0),
    CONSTRAINT ck_sale_status
        CHECK (status IN ('Completed', 'Voided'))
);

CREATE TABLE IF NOT EXISTS sale_item (
    id SERIAL PRIMARY KEY,
    sale_id INTEGER NOT NULL REFERENCES sale(id),
    product_id VARCHAR(10) NOT NULL
        REFERENCES sample_product_dataset(product_id),
    product_name VARCHAR(120) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL,
    line_total NUMERIC(10,2) NOT NULL,
    CONSTRAINT ck_sale_item_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_sale_item_unit_price_nonnegative
        CHECK (unit_price >= 0),
    CONSTRAINT ck_sale_item_line_total_nonnegative
        CHECK (line_total >= 0)
);

CREATE TABLE IF NOT EXISTS credit_payment (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    amount NUMERIC(10,2) NOT NULL,
    note VARCHAR(255),
    created_at TIMESTAMP NOT NULL,
    created_by INTEGER NOT NULL REFERENCES app_user(id),
    CONSTRAINT ck_credit_payment_amount_positive
        CHECK (amount > 0)
);

CREATE TABLE IF NOT EXISTS inventory_item (
    id SERIAL PRIMARY KEY,
    item_name VARCHAR(120) UNIQUE NOT NULL,
    category VARCHAR(60) NOT NULL,
    quantity_on_hand NUMERIC(12,3) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    reorder_level NUMERIC(12,3) NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT ck_inventory_quantity_nonnegative
        CHECK (quantity_on_hand >= 0),
    CONSTRAINT ck_inventory_reorder_level_nonnegative
        CHECK (reorder_level >= 0)
);

CREATE TABLE IF NOT EXISTS supplier (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    contact_person VARCHAR(120),
    phone VARCHAR(40),
    email VARCHAR(120),
    supplies VARCHAR(180)
);

CREATE TABLE IF NOT EXISTS calendar_event (
    id SERIAL PRIMARY KEY,
    title VARCHAR(140) NOT NULL,
    event_date DATE NOT NULL,
    event_type VARCHAR(40),
    notes VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS inventory_movement (
    id SERIAL PRIMARY KEY,
    inventory_item_id INTEGER
        REFERENCES inventory_item(id),
    product_id VARCHAR(10)
        REFERENCES sample_product_dataset(product_id),
    movement_type VARCHAR(30) NOT NULL,
    quantity_change NUMERIC(12,3) NOT NULL,
    balance_after NUMERIC(12,3) NOT NULL,
    reference VARCHAR(100),
    notes VARCHAR(255),
    created_at TIMESTAMP NOT NULL,
    created_by INTEGER NOT NULL REFERENCES app_user(id),
    CONSTRAINT ck_inventory_movement_balance_nonnegative
        CHECK (balance_after >= 0)
);

CREATE TABLE IF NOT EXISTS login_attempt (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) NOT NULL,
    ip_address VARCHAR(64) NOT NULL,
    attempted_at TIMESTAMP NOT NULL,
    succeeded BOOLEAN NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_login_attempt_username
    ON login_attempt(username);

CREATE INDEX IF NOT EXISTS ix_login_attempt_ip_address
    ON login_attempt(ip_address);

CREATE INDEX IF NOT EXISTS ix_login_attempt_attempted_at
    ON login_attempt(attempted_at);
