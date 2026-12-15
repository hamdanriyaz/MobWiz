from fastapi import FastAPI, Body, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import database_setup
import inventory_manager as manager
import pandas as pd
from fastapi.responses import StreamingResponse, FileResponse
import io
import os
import zipfile
from pathlib import Path
from starlette.concurrency import run_in_threadpool
from supabase_auth import (
    SupabaseAuthError,
    authenticate,
    change_password as change_supabase_password,
    login as supabase_login,
    provision_users,
    refresh_session,
)

app = FastAPI()

# Persistent files can live on a mounted volume in production.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = Path(os.environ.get("MOBWIZ_DATA_DIR", BASE_DIR)).resolve()
IMAGES_DIR = DATA_DIR / "images"
IMAGES_DIR.mkdir(exist_ok=True)

# Static file serving for uploaded images
app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")


@app.on_event("startup")
def provision_supabase_auth_users():
    database_setup.setup_database()
    provision_users()

# Serve the frontend from the backend so image routes and API calls use the same origin
@app.get("/")
def serve_frontend():
    return FileResponse(os.path.join(BASE_DIR, "index.html"))

@app.get("/config.js")
def serve_frontend_config():
    return FileResponse(
        os.path.join(BASE_DIR, "config.js"),
        media_type="application/javascript",
    )

# 1. SECURITY: Allows Vue.js to talk to Python
allowed_origins = [
    origin.strip()
    for origin in os.environ.get(
        "MOBWIZ_ALLOWED_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def authenticate_api_request(request, call_next):
    path = request.url.path
    public_paths = {
        "/", "/config.js", "/health", "/login", "/auth/refresh",
        "/docs", "/openapi.json", "/redoc",
    }
    if request.method == "OPTIONS" or path in public_paths or path.startswith("/images/"):
        return await call_next(request)

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    try:
        claims = (
            await run_in_threadpool(authenticate, token)
            if scheme.lower() == "bearer" and token
            else None
        )
    except SupabaseAuthError:
        return JSONResponse(
            {"detail": "Authentication service is unavailable"},
            status_code=503,
        )
    if claims is None:
        return JSONResponse({"detail": "Authentication required"}, status_code=401)

    cashier_paths = {
        "/get-inventory",
        "/get-customers",
        "/add-customer",
        "/update-customer-sale",
        "/complete-sale",
    }
    if claims["role"] != "manager" and path not in cashier_paths:
        return JSONResponse({"detail": "Manager access required"}, status_code=403)

    request.state.user = claims
    return await call_next(request)

@app.get("/health")
def health_check():
    return {"status": "ok"}

# 1.5 ROUTE: Login
@app.post("/login")
async def login(credentials: dict = Body(...)):
    username = credentials.get("username")
    password = credentials.get("password")
    try:
        session = supabase_login(username, password)
    except SupabaseAuthError:
        return JSONResponse(
            {"detail": "Authentication service is unavailable"},
            status_code=503,
        )
    if session:
        return session
    return {"status": "error", "message": "Invalid username or password"}


@app.post("/auth/refresh")
async def refresh_auth_session(data: dict = Body(...)):
    try:
        session = refresh_session(data.get("refresh_token"))
    except SupabaseAuthError:
        return JSONResponse(
            {"detail": "Authentication service is unavailable"},
            status_code=503,
        )
    if not session:
        return JSONResponse({"detail": "Session expired"}, status_code=401)
    return session

# 1.6 ROUTE: Change Password (Manager only)
@app.post("/change-password")
async def change_password(data: dict = Body(...)):
    manager_password = data.get("manager_password")
    target_user = data.get("target_user")  # "manager" or "cashier"
    new_password = data.get("new_password")

    try:
        if target_user not in {"manager", "cashier"}:
            return {"status": "error", "message": "Select a valid user"}
        if not isinstance(new_password, str) or len(new_password) < 12:
            return {"status": "error", "message": "New passwords must be at least 12 characters"}

        if not supabase_login("manager", manager_password):
            return {"status": "error", "message": "Invalid manager password"}

        change_supabase_password(target_user, new_password)
        manager.run_query(
            "UPDATE app_users SET updated_at = CURRENT_TIMESTAMP WHERE username = ?",
            (target_user,),
        )
        return {"status": "success", "message": f"Password updated for {target_user}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 1.7 ROUTE: Get all users (Manager only)
@app.get("/get-users")
def get_users():
    try:
        users = manager.run_query(
            "SELECT username, role, updated_at FROM app_users ORDER BY username"
        )
        return {
            "status": "success",
            "users": [
                {"id": u[0], "username": u[0], "role": u[1], "updated_at": u[2]}
                for u in users
            ],
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 2. ROUTE: Get the product catalog and current stock
@app.get("/get-inventory")
def get_inventory():
    items = manager.run_query("""
        SELECT id, sku, brand, model, name, category, price, stock, min_stock, max_stock,
               unit, color, storage, COALESCE(image_url, image_path, '')
        FROM menu_items
        ORDER BY category, brand, model
    """)
    return [
        {
            "id": i[0], "sku": i[1], "brand": i[2], "model": i[3], "name": i[4],
            "category": i[5], "price": i[6], "stock": i[7], "min_stock": i[8],
            "max_stock": i[9], "unit": i[10], "color": i[11], "storage": i[12],
            "image_url": i[13],
        }
        for i in items
    ]

# 2.1 ROUTE: Add a product to the catalog
@app.post("/add-product")
async def add_product(
    sku: str = Form(...),
    brand: str = Form(...),
    model: str = Form(...),
    category: str = Form(...),
    price: float = Form(...),
    stock: int = Form(...),
    min_stock: int = Form(...),
    max_stock: int = Form(...),
    color: str = Form(""),
    storage: str = Form(""),
    image: UploadFile = File(None),
):
    try:
        if not sku.strip() or not brand.strip() or not model.strip() or not category.strip():
            return {"status": "error", "message": "SKU, brand, model, and category are required"}
        if price <= 0 or stock < 0 or min_stock < 0 or max_stock < 1:
            return {"status": "error", "message": "Price and stock levels must be positive valid values"}
        if min_stock > max_stock:
            return {"status": "error", "message": "Reorder level cannot exceed target stock"}

        image_url = ""
        if image and image.filename:
            file_ext = Path(image.filename).suffix
            new_filename = "product_{}{}".format(__import__("uuid").uuid4().hex, file_ext)
            image_path = IMAGES_DIR / new_filename
            with open(image_path, "wb") as file:
                file.write(await image.read())
            image_url = "/images/{}".format(new_filename)

        manager.run_query(
            """
            INSERT INTO menu_items
                (sku, brand, model, name, category, price, stock, min_stock, max_stock, color, storage, unit, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unit', ?)
            """,
            (
                sku.strip(), brand.strip(), model.strip(), model.strip(), category.strip(),
                price, stock, min_stock, max_stock, color.strip(), storage.strip(), image_url,
            ),
        )
        return {"status": "success", "message": "Product added successfully"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 2.8 ROUTE: Get customers
@app.get("/get-customers")
def get_customers():
    items = manager.run_query("SELECT id, name, email, points, total_spent, visits FROM customers")
    return [
        {"id": i[0], "name": i[1], "email": i[2], "points": i[3], "totalSpent": i[4], "visits": i[5]}
        for i in items
    ]

# 2.9 ROUTE: Add new customer
@app.post("/add-customer")
async def add_customer(customer_data: dict):
    try:
        inserted = manager.run_query(
            """
            INSERT INTO customers (name, email, points, total_spent, visits)
            VALUES (?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                customer_data["name"],
                customer_data["email"],
                customer_data.get("points", 0),
                customer_data.get("total_spent", 0.0),
                customer_data.get("visits", 0),
            ),
        )
        customer_id = inserted[0][0]

        return {"status": "success", "message": "Customer added successfully", "id": customer_id}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 2.10 ROUTE: Update customer after sale
@app.post("/update-customer-sale")
async def update_customer_sale(sale_data: dict):
    try:
        customer_id = sale_data['customer_id']
        total_spent = sale_data['total_spent']

        # Update customer's total spent and visits
        manager.run_query(
            "UPDATE customers SET total_spent = total_spent + ?, visits = visits + 1 WHERE id = ?",
            (total_spent, customer_id)
        )

        # Add one loyalty point for each AED 10 spent.
        points_earned = int(total_spent // 10)
        if points_earned > 0:
            manager.run_query(
                "UPDATE customers SET points = points + ? WHERE id = ?",
                (points_earned, customer_id)
            )

        return {"status": "success", "points_earned": points_earned}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 3. ROUTE: The Billing Logic (Deducting stock)
@app.post("/complete-sale")
async def complete_sale(payload: dict = Body(...)):
    try:
        order_data = payload.get('items', [])
        total_sale_amount = payload.get('total', 0.0)
        tax = payload.get('tax', 0.0)
        discount = payload.get('discount', 0.0)
        customer_id = payload.get('customer_id')
        payment_method = payload.get('payment_method', 'Cash')

        from datetime import datetime
        with manager.connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO orders
                        (total_amount, tax, discount, customer_id, payment_method, status)
                    VALUES (%s, %s, %s, %s, %s, 'completed')
                    RETURNING id
                    """,
                    (
                        total_sale_amount, tax, discount, customer_id, payment_method
                    ),
                )
                order_id = cursor.fetchone()[0]

                for row in order_data:
                    menu_item_id = int(row["item_id"])
                    order_qty = float(row["qty"])
                    if order_qty < 1 or not order_qty.is_integer():
                        raise ValueError(
                            "Product quantities must be whole numbers greater than zero"
                        )

                    cursor.execute(
                        """
                        UPDATE menu_items
                        SET stock = stock - %s
                        WHERE id = %s AND stock >= %s
                        """,
                        (int(order_qty), menu_item_id, int(order_qty)),
                    )
                    if cursor.rowcount == 0:
                        cursor.execute(
                            "SELECT name, stock FROM menu_items WHERE id = %s",
                            (menu_item_id,),
                        )
                        product = cursor.fetchone()
                        if product is None:
                            raise ValueError("Product {} not found".format(menu_item_id))
                        raise ValueError(
                            "Not enough stock for {} ({} available)".format(
                                product[0], product[1]
                            )
                        )

                    cursor.execute(
                        "SELECT price FROM menu_items WHERE id = %s",
                        (menu_item_id,),
                    )
                    item_price = cursor.fetchone()[0]
                    cursor.execute(
                        """
                        INSERT INTO order_items (order_id, menu_item_id, quantity, price)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (order_id, menu_item_id, int(order_qty), item_price),
                    )

                today = datetime.now().date()
                cursor.execute(
                    """
                    INSERT INTO sales (date, daily_sales, transactions)
                    VALUES (%s, %s, 1)
                    ON CONFLICT (date) DO UPDATE
                    SET daily_sales = sales.daily_sales + EXCLUDED.daily_sales,
                        transactions = sales.transactions + 1
                    """,
                    (today, total_sale_amount),
                )
        return {"status": "success", "message": "Product stock and sales updated!", "order_id": order_id}
    except Exception as e:
        print(f"Error during sale: {e}")
        return {"status": "error", "message": str(e)}

# 4. ROUTE: Delete produc
@app.delete("/delete-product/{product_id}")
async def delete_product(product_id: int):
    try:
        result = manager.run_query("SELECT image_url FROM menu_items WHERE id = ?", (product_id,))
        if not result:
            return {"status": "error", "message": "Product not found"}

        sale_history = manager.run_query(
            "SELECT COUNT(*) FROM order_items WHERE menu_item_id = ?",
            (product_id,),
        )
        if sale_history[0][0]:
            return {
                "status": "error",
                "message": "This product has transaction history. Set its stock to zero instead of removing it.",
            }

        if result:
            image_url = result[0][0]
            if image_url and image_url.startswith('/images/'):
                image_filename = image_url.replace('/images/', '')
                image_path = IMAGES_DIR / image_filename
                if image_path.exists():
                    image_path.unlink()

        manager.run_query("DELETE FROM menu_items WHERE id = ?", (product_id,))
        return {"status": "success", "message": "Product deleted successfully"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 5. ROUTE: Update product stock and reorder threshold
@app.post("/edit-product/{product_id}")
async def edit_product(product_id: int, product_data: dict):
    try:
        stock = product_data.get("stock")
        min_stock = product_data.get("min_stock")
        max_stock = product_data.get("max_stock")
        if type(stock) is not int or stock < 0:
            return {"status": "error", "message": "Stock must be a whole number of zero or more"}
        if type(min_stock) is not int or min_stock < 0:
            return {"status": "error", "message": "Reorder level must be a whole number of zero or more"}
        if type(max_stock) is not int or max_stock < 1:
            return {"status": "error", "message": "Target stock must be a whole number greater than zero"}
        if min_stock > max_stock:
            return {"status": "error", "message": "Reorder level cannot exceed target stock"}

        manager.run_query(
            "UPDATE menu_items SET stock = ?, min_stock = ?, max_stock = ? WHERE id = ?",
            (stock, min_stock, max_stock, product_id)
        )
        return {"status": "success", "message": "Product stock updated"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 6. ROUTE: Get sales data (Analytics)
@app.get("/sales/daily")
def get_daily_sales():
    """Get daily sales for the past 90 days"""
    try:
        sales_data = manager.run_query("""
            SELECT TO_CHAR(date, 'YYYY-MM-DD'), daily_sales, transactions FROM
            (SELECT * FROM sales ORDER BY date DESC LIMIT 90)
            ORDER BY date ASC
        """)
        return [
            {"date": s[0], "sales": s[1], "transactions": s[2]}
            for s in sales_data
        ]
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/sales/monthly")
def get_monthly_sales():
    """Get monthly aggregates"""
    try:
        from datetime import datetime, timedelta

        sales_data = manager.run_query("""
            SELECT
                TO_CHAR(date, 'YYYY-MM') as month,
                SUM(daily_sales) as total_sales,
                AVG(daily_sales) as avg_daily,
                COUNT(*) as days_count,
                SUM(transactions) as total_transactions
            FROM sales
            GROUP BY TO_CHAR(date, 'YYYY-MM')
            ORDER BY month DESC
            LIMIT 6
        """)

        return [
            {
                "month": s[0],
                "total_sales": round(s[1], 2) if s[1] else 0,
                "avg_daily": round(s[2], 2) if s[2] else 0,
                "days": s[3],
                "transactions": s[4]
            }
            for s in sales_data
        ]
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/sales/predict")
def predict_sales():
    """Predict next 30 days of sales using random forest with improved accuracy"""
    try:
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.model_selection import cross_val_score
        import numpy as np
        from datetime import datetime, timedelta

        # Get historical data (increased to 120 days for better training)
        sales_data = manager.run_query("""
            SELECT TO_CHAR(date, 'YYYY-MM-DD'), daily_sales FROM
            (SELECT * FROM sales ORDER BY date DESC LIMIT 120)
            ORDER BY date ASC
        """)

        if not sales_data or len(sales_data) < 30:
            return {"status": "error", "message": "Insufficient data for prediction"}

        # Prepare data
        dates = [datetime.strptime(s[0], "%Y-%m-%d") for s in sales_data]
        sales = np.array([s[1] for s in sales_data])

        # Enhanced features: weekday, day, month, quarter, is_weekend, time_index, rolling_avg_7
        X = []
        for i, d in enumerate(dates):
            rolling_avg = np.mean(sales[max(0, i-6):i+1]) if i > 0 else sales[0]
            X.append([
                d.weekday(),           # 0-6 (Monday-Sunday)
                d.day,                 # 1-31
                d.month,               # 1-12
                (d.month-1)//3 + 1,    # Quarter 1-4
                1 if d.weekday() >= 5 else 0,  # Is weekend
                i,                     # Time index
                rolling_avg            # 7-day rolling average
            ])
        X = np.array(X)

        # Improved model with more estimators and better parameters
        model = RandomForestRegressor(
            n_estimators=500,        # Increased from 100
            max_depth=10,            # Limit depth to prevent overfitting
            min_samples_split=5,     # Minimum samples to spli
            min_samples_leaf=2,      # Minimum samples per leaf
            random_state=42,
            n_jobs=-1                # Use all CPU cores
        )

        # Train model
        model.fit(X, sales)

        # Calculate cross-validation accuracy
        cv_scores = cross_val_score(model, X, sales, cv=5, scoring='r2')
        accuracy = np.mean(cv_scores) * 100  # Convert to percentage

        # Predict next 30 days
        last_date = dates[-1]
        future_X = []
        for i in range(1, 31):
            pred_date = last_date + timedelta(days=i)
            # Use last 7 days rolling average for future predictions
            recent_avg = np.mean(sales[-7:]) if len(sales) >= 7 else np.mean(sales)
            future_X.append([
                pred_date.weekday(),
                pred_date.day,
                pred_date.month,
                (pred_date.month-1)//3 + 1,
                1 if pred_date.weekday() >= 5 else 0,
                len(dates) + i - 1,
                recent_avg
            ])

        predictions = model.predict(future_X)

        # Create prediction dates with improved confidence
        pred_data = []
        for i, pred in enumerate(predictions):
            pred_date = (last_date + timedelta(days=i+1)).strftime("%Y-%m-%d")
            # Calculate confidence based on prediction variance
            pred_std = np.std([tree.predict([future_X[i]])[0] for tree in model.estimators_])
            confidence = max(0.85, min(0.98, 1 - (pred_std / pred)))  # 85-98% range

            pred_data.append({
                "date": pred_date,
                "predicted_sales": round(float(pred), 2),
                "confidence": round(confidence, 2)
            })

        # Calculate insights
        historical_avg = np.mean(sales)
        predicted_avg = np.mean(predictions)
        growth_rate = ((predicted_avg - historical_avg) / historical_avg * 100) if historical_avg > 0 else 0

        return {
            "status": "success",
            "predictions": pred_data,
            "insights": {
                "model_accuracy": round(accuracy, 1),
                "historical_avg_daily": round(float(historical_avg), 2),
                "predicted_avg_daily": round(float(predicted_avg), 2),
                "growth_rate_percent": round(growth_rate, 1),
                "predicted_monthly_sales": round(float(predicted_avg) * 30, 2),
                "training_data_points": len(sales_data),
                "features_used": 7
            }
        }
    except Exception as e:
        print(f"Error in prediction: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

# 6.5 ROUTE: Generate Report Insights
@app.get("/report/insights/{report_type}")
def get_report_insights(report_type: str):
    try:
        insights = []
        payment_breakdown = {"Cash": 0.0, "Card": 0.0}

        # 1. Check stock health
        low_stock = manager.run_query("SELECT name FROM menu_items WHERE stock <= min_stock")
        if low_stock:
            names = [row[0] for row in low_stock]
            if len(names) > 3:
                insights.append(f"Action Required: Critical restock needed for {', '.join(names[:3])} and {len(names)-3} others.")
            else:
                insights.append(f"Action Required: Restock needed for {', '.join(names)}.")
        else:
            insights.append("Inventory check passed: Stock levels are healthy across all tracked items.")

        # 2. Check sales performance
        if report_type == 'daily':
            sales = manager.run_query("SELECT daily_sales, transactions FROM sales ORDER BY date DESC LIMIT 2")
            if len(sales) >= 2:
                today, yesterday = sales[0][0], sales[1][0]
                diff = today - yesterday
                pct = (diff / yesterday * 100) if yesterday > 0 else 0
                if diff > 0:
                    insights.append(f"Growth detected! Today's revenue is up by {pct:.1f}% compared to yesterday.")
                else:
                    insights.append(f"Sales dropped by {abs(pct):.1f}% today. Review operations to identify any bottlenecks.")
            else:
                insights.append("Not enough daily data to compute comparative trends.")

            # Fetch daily payment breakdown
            breakdown = manager.run_query("""
                SELECT payment_method, SUM(total_amount)
                FROM orders
                WHERE created_at::date = (
                    SELECT MAX(created_at::date) FROM orders WHERE status != 'voided'
                )
                AND status != 'voided'
                GROUP BY payment_method
            """)
            if breakdown:
                for row in breakdown:
                    if row[0]:
                        method = row[0].capitalize()
                        if method in payment_breakdown: payment_breakdown[method] = float(row[1])

        elif report_type == 'monthly':
            sales = manager.run_query("""
                SELECT TO_CHAR(date, 'YYYY-MM') as month, SUM(daily_sales)
                FROM sales GROUP BY month ORDER BY month DESC LIMIT 2
            """)
            if len(sales) >= 2:
                this_month, last_month = sales[0][1], sales[1][1]
                diff = this_month - last_month
                pct = (diff / last_month * 100) if last_month > 0 else 0
                if diff > 0:
                    insights.append(f"Excellent monthly trajectory! Revenue increased by {pct:.1f}% compared to last month.")
                    insights.append("Recommendation: Maintain stock of top-selling items to ride the momentum.")
                else:
                    insights.append(f"Monthly revenue is down {abs(pct):.1f}%. Consider running targeted promotions or refreshing the menu offerings.")
            else:
                insights.append("Building monthly momentum. Keep up the consistent service!")

            # Fetch monthly payment breakdown
            breakdown = manager.run_query("""
                SELECT payment_method, SUM(total_amount)
                FROM orders
                WHERE TO_CHAR(created_at, 'YYYY-MM') = (
                    SELECT MAX(TO_CHAR(created_at, 'YYYY-MM'))
                    FROM orders WHERE status != 'voided'
                )
                AND status != 'voided'
                GROUP BY payment_method
            """)
            if breakdown:
                for row in breakdown:
                    if row[0]:
                        method = row[0].capitalize()
                        if method in payment_breakdown: payment_breakdown[method] = float(row[1])

        # 3. General AI tip
        import random
        tips = [
            "Tip: Engaging with customers directly can boost loyalty program signups.",
            "Tip: Highlighting side items during the checkout process can increase average order value.",
            "Tip: Keep fast-moving phone models and popular storage variants in stock.",
            "Tip: Bundle a phone with a case, screen protector, or charger to increase basket value."
        ]
        insights.append(random.choice(tips))

        return {"status": "success", "remarks": insights, "payment_breakdown": payment_breakdown}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 7. ROUTE: Export inventory to CSV
@app.get("/export-csv")
def export_csv():
    columns = [
        "sku", "brand", "model", "category", "price", "stock",
        "min_stock", "color", "storage", "unit",
    ]
    rows = manager.run_query(
        "SELECT sku, brand, model, category, price, stock, min_stock, color, storage, unit FROM menu_items ORDER BY category, brand, model",
    )
    df = pd.DataFrame(rows, columns=columns)

    stream = io.StringIO()
    df.to_csv(stream, index=False)

    return StreamingResponse(
        io.BytesIO(stream.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=mobwiz_inventory.csv"}
    )

# 8.5 ROUTE: Export Database
@app.get("/export-db")
def export_db():
    tables = {
        "inventory.csv": (
            "SELECT * FROM menu_items ORDER BY id",
            [
                "id", "name", "price", "category", "image_url", "image_path",
                "sku", "brand", "model", "color", "storage", "stock",
                "min_stock", "max_stock", "unit",
            ],
        ),
        "customers.csv": (
            "SELECT * FROM customers ORDER BY id",
            ["id", "name", "email", "points", "total_spent", "visits", "created_at"],
        ),
        "sales.csv": (
            "SELECT * FROM sales ORDER BY date",
            ["id", "date", "daily_sales", "transactions", "created_at"],
        ),
        "orders.csv": (
            "SELECT * FROM orders ORDER BY id",
            [
                "id", "total_amount", "tax", "discount", "customer_id",
                "payment_method", "status", "created_at",
            ],
        ),
        "order_items.csv": (
            "SELECT * FROM order_items ORDER BY id",
            ["id", "order_id", "menu_item_id", "quantity", "price"],
        ),
    }
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as backup:
        for filename, (query, columns) in tables.items():
            rows = manager.run_query(query)
            frame = pd.DataFrame(rows, columns=columns)
            backup.writestr(filename, frame.to_csv(index=False))
    archive.seek(0)
    return StreamingResponse(
        archive,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=mobwiz_backup.zip"},
    )

# 9. ROUTE: Get Transactions
@app.get("/transactions")
def get_transactions():
    try:
        orders = manager.run_query("""
            SELECT o.id, o.total_amount, o.tax, o.discount, o.payment_method, o.status, o.created_at, c.name
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            ORDER BY o.id DESC LIMIT 100
        """)
        res = []
        for o in orders:
            items = manager.run_query("""
                SELECT oi.quantity, oi.price, COALESCE(m.name, 'Deleted Item')
                FROM order_items oi
                LEFT JOIN menu_items m ON oi.menu_item_id = m.id
                WHERE oi.order_id = ?
            """, (o[0],))
            res.append({
                "id": o[0], "total": o[1], "tax": o[2], "discount": o[3],
                "payment_method": o[4], "status": o[5], "created_at": o[6],
                "customer_name": o[7] or "Walk-in",
                "items": [{"qty": i[0], "price": i[1], "name": i[2]} for i in items]
            })
        return {"status": "success", "transactions": res}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 10. ROUTE: Void Transaction & Refund
@app.post("/void-transaction/{order_id}")
def void_transaction(order_id: int):
    try:
        with manager.connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT total_amount, customer_id, status, created_at::date
                    FROM orders WHERE id = %s FOR UPDATE
                    """,
                    (order_id,),
                )
                order = cursor.fetchone()
                if not order:
                    raise ValueError("Order not found")
                total_amount, customer_id, status, order_date = order

                if status == "voided":
                    raise ValueError("Order already voided")
                cursor.execute(
                    "UPDATE orders SET status = 'voided' WHERE id = %s",
                    (order_id,),
                )

                cursor.execute(
                    "SELECT menu_item_id, quantity FROM order_items WHERE order_id = %s",
                    (order_id,),
                )
                for menu_item_id, order_qty in cursor.fetchall():
                    if menu_item_id is not None:
                        cursor.execute(
                            "UPDATE menu_items SET stock = stock + %s WHERE id = %s",
                            (order_qty, menu_item_id),
                        )

                cursor.execute(
                    """
                    UPDATE sales
                    SET daily_sales = daily_sales - %s,
                        transactions = transactions - 1
                    WHERE date = %s
                    """,
                    (total_amount, order_date),
                )

                if customer_id:
                    cursor.execute(
                        """
                        UPDATE customers
                        SET total_spent = total_spent - %s, points = points - %s
                        WHERE id = %s
                        """,
                        (total_amount, int(total_amount // 10), customer_id),
                    )
        return {"status": "success", "message": "Transaction voided and stock restored."}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# 8. ROUTE: Export sales to CSV
@app.get("/export-sales-csv")
def export_sales_csv():
    columns = ["id", "date", "daily_sales", "transactions", "created_at"]
    rows = manager.run_query("SELECT * FROM sales ORDER BY date ASC")
    df = pd.DataFrame(rows, columns=columns)

    stream = io.StringIO()
    df.to_csv(stream, index=False)

    return StreamingResponse(
        io.BytesIO(stream.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sales_report.csv"}
    )