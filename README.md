# MobWiz — Mobile Shop POS & Inventory

MobWiz is a lightweight point-of-sale and stock management app for a mobile phone and electronics shop. Its catalog covers smartphones, tablets, wearables, audio, and accessories. Every sellable product has its own SKU and on-hand quantity: selling one phone removes exactly one unit from that product's stock.

## Project files

- `index.html` — POS, product inventory, catalog management, transactions, and analytics.
- `api.py` — FastAPI backend for checkout, product stock, customers, and reports.
- `database_setup.py` — Creates or migrates the SQLite database and loads the starter product catalog.
- `seed_database.py` — Restores or refreshes the starter product catalog.
- `inventory_manager.py` — Shared SQLite query helper and product listing.
- `mobwiz.db` — SQLite database file. Existing restaurant tables and restaurant sales are cleared during the one-time migration; user accounts are retained.
- `launch_app.bat` / `launch_app.ps1` — Windows launch scripts.

## Run

Install the project's Python dependencies in your environment, then initialize the database and start the API:

```powershell
python database_setup.py
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use your existing account after upgrading. A fresh database creates `manager` / `manager` and `cashier` / `cashier`.

The backend runs the database migration at startup. If only the old `restaurant.db` exists, it is renamed to `mobwiz.db` and migrated. Existing restaurant recipes and ingredient tables are removed; the product catalog is initialized with mobile-shop stock. Old restaurant orders, sales, and customer/loyalty records are cleared because they do not represent mobile-shop activity. User accounts and their passwords are preserved.

## Inventory and sales

Add products with a unique SKU, brand, model, category, price, on-hand quantity, reorder level, and target quantity. Update stock from the Inventory screen after receiving a shipment. The POS checks available product stock before adding units to an order, and checkout performs an atomic stock check and deduction in SQLite to prevent overselling. Voiding a transaction restores the sold product quantities.

Prices and reports use AED. VAT is set to 5%.
