# MobWiz — Mobile Shop POS & Inventory

MobWiz is a point-of-sale and stock management app for a mobile phone and electronics shop. Its catalog covers smartphones, tablets, wearables, audio, and accessories. Every sellable product has its own SKU and on-hand quantity: selling one phone removes exactly one unit from stock.

## Architecture

- `index.html` — POS, product inventory, catalog management, transactions, and analytics.
- `api.py` — FastAPI backend for checkout, product stock, customers, and reports.
- `database_setup.py` — Creates the PostgreSQL schema in Supabase and seeds the starter catalog.
- `inventory_manager.py` — PostgreSQL query helper.
- `supabase_auth.py` — Supabase Auth login, token verification, refresh, and account provisioning.
- `render.yaml` — Render backend Blueprint; product images are stored on its persistent disk.
- `build-pages.sh` — Cloudflare Pages static frontend build.

The backend uses Supabase PostgreSQL for application data and Supabase Auth for accounts and bearer-token authorization. API roles are resolved server-side from the linked manager/cashier records. Row-level security is enabled on application tables without public policies, and the frontend does not receive the Supabase service-role key or database password.

## Deploy with Cloudflare Pages, Render, and Supabase

### 1. Configure Supabase

Use the Supabase project with reference `oilsrlgpkjcgrdqrmnmn`. In **Authentication → Providers**, keep Email/password sign-in enabled. The backend creates confirmed manager and cashier Auth users on first startup and creates its application tables and starter inventory in PostgreSQL.

In the Supabase dashboard, copy:

- The project **anon/public key**.
- The legacy **service_role JWT key** (not the publishable/anon key).
- The **transaction-mode pooler** URI (`:6543`, `pgbouncer=true`) for normal application queries.
- The **session-mode pooler** URI (`:5432`) for startup schema setup. Replace each password placeholder with your Supabase database password.

Treat the database URI and service-role key as secrets. Never put them in Git, `config.js`, or Cloudflare's public build variables.

### 2. Create the Cloudflare Pages site

In Cloudflare, choose **Workers & Pages → Create → Pages → Connect to Git** (not Worker). Select `mobwiz07-creator/MobWiz` and branch `main`. Set the root directory to `.`, build command to `bash build-pages.sh`, and output directory to `dist`. Note the Pages origin Cloudflare assigns.

### 3. Deploy the backend on Render

In Render, choose **New → Blueprint**, connect `mobwiz07-creator/MobWiz`, and use `render.yaml`. Set these prompted environment variables:

- `DATABASE_URL` — the transaction-mode pooler URI from Supabase (`:6543`, `pgbouncer=true`).
- `DIRECT_URL` — the session-mode pooler URI (`:5432`), used for schema setup at startup.
- `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY` — the two Supabase keys.
- `MOBWIZ_MANAGER_EMAIL` and `MOBWIZ_CASHIER_EMAIL` — valid, separate email addresses for the two Supabase Auth accounts.
- `MOBWIZ_MANAGER_PASSWORD` and `MOBWIZ_CASHIER_PASSWORD` — strong, unique passwords of at least 12 characters.
- `MOBWIZ_ALLOWED_ORIGINS` — the exact Cloudflare Pages origin, without a trailing slash.

The existing login screen uses the usernames `manager` and `cashier`; each is linked to its configured email in Supabase Auth. The password environment variables are used only when creating the Auth users for the first time. Changing them later does not reset an existing Supabase password; use the app's manager password screen instead.

The backend forces SSL and disables prepared statements for compatibility with the transaction-mode pooler. The Blueprint includes a persistent disk for uploaded product images. Render's Starter service and disk can incur charges; review pricing before deploying.

### 4. Connect and verify

After Render deploys, add `MOBWIZ_API_URL` to Cloudflare Pages **Settings → Variables and Secrets** using the Render service URL (no trailing slash), then redeploy Pages. Check `https://<your-render-service>.onrender.com/health` returns `{"status":"ok"}`. Sign in on the Pages site with username `manager` and the manager password configured in Render.

## Local development

Install dependencies and set the same Supabase environment variables used by the backend before starting it:

```powershell
python -m pip install -r requirements.txt
$env:SUPABASE_URL = "https://oilsrlgpkjcgrdqrmnmn.supabase.co"
$env:DATABASE_URL = "postgresql://postgres.oilsrlgpkjcgrdqrmnmn:<database-password>@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?pgbouncer=true"
$env:DIRECT_URL = "postgresql://postgres.oilsrlgpkjcgrdqrmnmn:<database-password>@aws-0-eu-west-1.pooler.supabase.com:5432/postgres"
$env:SUPABASE_ANON_KEY = "<supabase-anon-key>"
$env:SUPABASE_SERVICE_ROLE_KEY = "<supabase-service-role-key>"
$env:MOBWIZ_MANAGER_EMAIL = "<manager-email>"
$env:MOBWIZ_MANAGER_PASSWORD = "<manager-password-at-least-12-characters>"
$env:MOBWIZ_CASHIER_EMAIL = "<cashier-email>"
$env:MOBWIZ_CASHIER_PASSWORD = "<cashier-password-at-least-12-characters>"
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Do not commit real values from the commands above. The app creates its PostgreSQL tables and starter catalog automatically; it does not automatically import transaction or account data from a local SQLite database.

Prices and reports use AED. VAT is set to 5%.
