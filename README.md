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
python -m pip install -r requirements.txt
python database_setup.py
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use your existing account after upgrading. A fresh database creates `manager` / `manager` and `cashier` / `cashier`.

The backend runs the database migration at startup. If only the old `restaurant.db` exists, it is renamed to `mobwiz.db` and migrated. Existing restaurant recipes and ingredient tables are removed; the product catalog is initialized with mobile-shop stock. Old restaurant orders, sales, and customer/loyalty records are cleared because they do not represent mobile-shop activity. User accounts and their passwords are preserved.

## Inventory and sales

Add products with a unique SKU, brand, model, category, price, on-hand quantity, reorder level, and target quantity. Update stock from the Inventory screen after receiving a shipment. The POS checks available product stock before adding units to an order, and checkout performs an atomic stock check and deduction in SQLite to prevent overselling. Voiding a transaction restores the sold product quantities.

Prices and reports use AED. VAT is set to 5%.

## Deploy with Cloudflare Pages and Render

The frontend is static and can run on Cloudflare Pages. The FastAPI backend needs a Python host and persistent storage for SQLite; `render.yaml` configures a Render web service, a persistent disk, password environment variables, and a generated signing secret. Render's paid Starter service and persistent disk can incur charges; review the price before creating them.

1. **Create the Cloudflare Pages site.** In Cloudflare, go to **Workers & Pages → Create → Pages → Connect to Git**, select `hamdanriyaz/MobWiz`, and deploy branch `main`. Leave the root directory at `.`. Set the build command to `bash build-pages.sh` and output directory to `dist`. The first build can leave `MOBWIZ_API_URL` unset; note the Pages URL Cloudflare assigns.
2. **Create the backend from the Blueprint.** In Render, choose **New → Blueprint**, connect `hamdanriyaz/MobWiz`, and use the repository's `render.yaml`. When prompted, enter strong, unique passwords of at least 12 characters for `MOBWIZ_MANAGER_PASSWORD` and `MOBWIZ_CASHIER_PASSWORD`. For `MOBWIZ_ALLOWED_ORIGINS`, enter the Pages origin only, e.g. `https://mobwiz.pages.dev` (no trailing slash). Render generates `MOBWIZ_SECRET_KEY` and mounts persistent storage at `/var/data`.
3. **Connect the frontend to the backend.** Copy the deployed Render service URL (for example, `https://mobwiz-api.onrender.com`). In Cloudflare Pages, open **Settings → Variables and Secrets**, add the build variable `MOBWIZ_API_URL` with that URL (no trailing slash), then redeploy the latest commit.
4. **Verify and sign in.** Visit `https://<your-render-service>.onrender.com/health`; it should return `{"status":"ok"}`. Open the Pages URL and sign in using the manager password you supplied to Render. The backend creates its starter catalog on first startup and preserves inventory, uploaded images, and account data on its persistent disk.

The backend restricts API access to signed-in users, limits management/reporting routes to managers, and stores passwords as salted PBKDF2 hashes. Tokens expire after 12 hours. If you connect a custom Pages domain, add its exact origin to `MOBWIZ_ALLOWED_ORIGINS` in Render as well; separate multiple origins with commas.

For local development, `config.js` leaves the API URL blank and the frontend automatically uses its current local origin. Do not put credentials or secrets in `config.js` or Cloudflare's public frontend build variables.
