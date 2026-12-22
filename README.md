# MobWiz — Mobile Shop POS & Inventory

MobWiz manages a phone and electronics shop: point-of-sale checkout, unit-based stock, product catalog and images, customers and loyalty, transaction history, and sales reports. Checkout, stock deductions, customer totals, and transaction records are committed atomically in Supabase. Sales predictions and the Python/Render backend have been removed.

## Architecture

- Cloudflare Pages hosts the static Vue app in `index.html`.
- Supabase Auth handles email/password sign-in.
- Supabase Postgres stores products, customers, sales, orders, and account roles.
- Row-level security restricts data access by the manager/cashier role.
- A Postgres RPC validates prices and stock and completes each sale atomically.
- Supabase Storage stores product images.

The browser uses only the Supabase project URL and public anon/publishable key. Never put a database password or service-role key in the Pages settings, JavaScript, or repository.

## Supabase setup

1. In Supabase, open **Authentication → Users** and create a manager and cashier account with email and password. Disable public sign-ups in **Authentication → Settings** if staff accounts should only be created by an administrator.
2. Open **SQL Editor**, paste and run [`supabase/schema.sql`](./supabase/schema.sql). It creates the tables and access policies, seeds the mobile-shop catalog, creates the product image bucket, and migrates role links from the previous `app_users` table when present.
3. If this is a new project with no existing MobWiz profiles, copy the user UUIDs from **Authentication → Users** and run a statement like this in SQL Editor, replacing the example UUIDs and emails:

   ```sql
   insert into public.profiles (id, email, role) values
     ('<manager-auth-user-uuid>', 'manager@example.com', 'manager'),
     ('<cashier-auth-user-uuid>', 'cashier@example.com', 'cashier');
   ```

   Existing accounts linked in `app_users` are migrated by the schema script. Do not assign a role to an account unless it should have access to the shop.

4. To populate a presentation environment with fictional activity for the past 30 days, run [`supabase/demo_seed.sql`](./supabase/demo_seed.sql) in SQL Editor after the latest schema. It creates randomized demo orders and customers, marks sample bills as **DEMO**, and does not change stock. Re-running it replaces the previous demo orders. Do not run it in a live shop database.

On an existing project, rerun the latest [`supabase/schema.sql`](./supabase/schema.sql) before seeding. It adds the service, procurement-cost, gross-sales, and profit fields and updates the checkout and void RPCs; running only the demo seed does not update checkout behavior.

## Cloudflare Pages deployment

1. Connect the `mobwiz07-creator/MobWiz` repository and deploy the `main` branch as a Pages site.
2. Set the build command to `bash build-pages.sh` and the output directory to `dist`.
3. Add these build environment variables under Pages **Settings → Variables and Secrets**:
   - `MOBWIZ_SUPABASE_URL`: the project URL, for example `https://oilsrlgpkjcgrdqrmnmn.supabase.co`
   - `MOBWIZ_SUPABASE_ANON_KEY`: the project's public anon/publishable key
4. Deploy or retry the build. Sign in using the email and password for either configured Supabase Auth account.

No Render service, server-side API URL, database URI, or service-role key is required. `config.js` is only a blank local-development template; the Pages build writes its configured Supabase values to `dist/config.js`.

## Local preview

Set the same two public configuration values before running the build:

```powershell
$env:MOBWIZ_SUPABASE_URL = "https://<project-ref>.supabase.co"
$env:MOBWIZ_SUPABASE_ANON_KEY = "<public-anon-or-publishable-key>"
bash build-pages.sh
```

Serve the `dist` folder with any static file server. Do not open `index.html` directly as a `file://` URL because Supabase Auth requires a web origin.

## Data and account notes

- Running the schema preserves existing Supabase products and sales; it adds missing sample mobile-shop items without duplicating matching SKUs. Review and remove any obsolete restaurant products in the product catalog after confirming they have no transaction history.
- Historical data from a local SQLite file or an external Render disk is not automatically imported. Product images need to be uploaded again if they existed only on a previous server disk.
- Managers can create and edit products, manage stock, view transactions and analytics, and view account roles. Password creation and resets are performed in Supabase Authentication; the browser is intentionally not given permission to administer other users' credentials.
- Managers enter procurement costs and sale prices in Inventory or the Product Catalog; costs are not displayed in the POS checkout except as the encoded cost code. Each completed order snapshots item costs so later catalog changes do not rewrite historical profit. Gross sales are after discounts and before VAT; gross profit subtracts the captured procurement costs.
- POS product cards display the encoded procurement-cost code (K=1, o=2, d=3, a=4, r=5, s=6, e=7, n=8, t=9, y=0). Each order line has a sale-price slider constrained between procurement cost and catalog sale price. VAT is opt-in with an illuminated 5% button.
- The POS Services tab creates a repair/service intake with customer contact, device/service item, damage, optional password, and additional notes. The Services nav item now shows service orders instead of a catalog. Staff can start, view, and complete orders; completion requires actual cost and sale price and provides the same opt-in VAT control.
- Existing orders without cost records are backfilled using the known sample-product costs where available; other legacy items use zero cost, so their historical profit may be overstated until the appropriate costs are known. Check and update those historical figures before using them for accounting.
- Product deletion is blocked when transaction history references it. Set its stock to zero instead.
- Prices and receipts use AED; checkout applies 5% VAT. Customers earn 1 point per AED 50 spent, and staff can choose to apply a 5% reward discount after a customer reaches 500 points.
