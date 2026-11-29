# BakeBoss Sales Module — PostgreSQL

## Connect the supplied product dataset

1. In PostgreSQL, create your database.
2. Run your provided `CREATE TABLE sample_product_dataset` statement and all 60 `INSERT` rows.
3. Run `postgresql_sales_schema.sql` in the same database. It creates the application login, customer, sale, sale-item, and credit-payment tables. It does not replace your product table.
4. Install dependencies: `pip install -r requirements.txt`.
5. Set `DATABASE_URL` to your PostgreSQL connection string. Example:

   `postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DATABASE_NAME`

6. Set `SECRET_KEY` to a long random value.
7. Initialize the app's remaining tables and sample dummy customers:

   `flask --app app init-db`

8. Create accounts (the CLI securely prompts for each password):

   `flask --app app create-user owner "Owner / Inventory Manager"`

   `flask --app app create-user cashier Cashier`

   `flask --app app create-user baker "Master Baker"`

9. Start the server: `flask --app app run`.

## Product table connection

The app reads `product_id`, `product_name`, `category`, and `unit_price` directly from your existing `sample_product_dataset` table. The product ID is a string (for example `B001` or `S001`), not an integer.

When a sale is recorded, the app adds the sold quantity and line total to the product's existing `quantity_sold` and `total_sales` aggregate values. These columns in your supplied dataset are historical starting totals, not stock-on-hand quantities.

## Sales features

- Walk-in and on-call orders.
- Multiple products per sale, quantities, unit prices and line totals.
- Cash and credit payment types.
- Credit sales require a registered customer and are checked against their credit limit.
- Customer balance is calculated as total credit sales minus recorded credit payments; it is not stored as a balance field.
- Owner / Inventory Manager and Cashier can record sales. Master Baker has view access.

## Important

The 60 sample products in your SQL are sample data. They are not stock quantities. The provided table has `quantity_sold`, not an inventory-on-hand field, so this version does not deduct stock. Use a separate stock column/table if you later need inventory tracking. Do not commit database passwords, secret keys, `.env`, or real customer data to GitHub.
