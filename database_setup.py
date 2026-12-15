import os
import sqlite3

from auth import hash_password


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.abspath(os.environ.get("MOBWIZ_DATA_DIR", BASE_DIR))
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "mobwiz.db")
LEGACY_DB_PATH = os.path.join(BASE_DIR, "restaurant.db")

if not os.path.exists(DB_PATH) and os.path.exists(LEGACY_DB_PATH):
    os.replace(LEGACY_DB_PATH, DB_PATH)

PRODUCTS = [
    ("IPH16PM-256-TI", "Apple", "iPhone 16 Pro Max", "Smartphones", 5099, 8, 2, "256GB", "Titanium", "unit"),
    ("IPH16P-256-TI", "Apple", "iPhone 16 Pro", "Smartphones", 4599, 10, 2, "256GB", "Titanium", "unit"),
    ("IPH16-128-BK", "Apple", "iPhone 16", "Smartphones", 3499, 12, 3, "128GB", "Black", "unit"),
    ("IPH15-128-BL", "Apple", "iPhone 15", "Smartphones", 2799, 7, 2, "128GB", "Blue", "unit"),
    ("SAM-S25U-256-TI", "Samsung", "Galaxy S25 Ultra", "Smartphones", 5099, 6, 2, "256GB", "Titanium Gray", "unit"),
    ("SAM-S25P-256-SI", "Samsung", "Galaxy S25+", "Smartphones", 4299, 8, 2, "256GB", "Silver", "unit"),
    ("SAM-S25-128-NV", "Samsung", "Galaxy S25", "Smartphones", 3599, 10, 2, "128GB", "Navy", "unit"),
    ("SAM-A56-256-GR", "Samsung", "Galaxy A56 5G", "Smartphones", 1699, 14, 4, "256GB", "Awesome Graphite", "unit"),
    ("PIX-9PXL-256-OB", "Google", "Pixel 9 Pro XL", "Smartphones", 4499, 5, 2, "256GB", "Obsidian", "unit"),
    ("PIX-9-128-OB", "Google", "Pixel 9", "Smartphones", 3299, 6, 2, "128GB", "Obsidian", "unit"),
    ("APL-IPADAIR-128-BL", "Apple", "iPad Air 11-inch", "Tablets", 2499, 4, 1, "128GB", "Blue", "unit"),
    ("SAM-TABS10-256-GR", "Samsung", "Galaxy Tab S10+", "Tablets", 3999, 3, 1, "256GB", "Moonstone Gray", "unit"),
    ("APL-WATCH10-42-JB", "Apple", "Apple Watch Series 10", "Wearables", 1699, 5, 1, "42mm", "Jet Black", "unit"),
    ("SAM-WATCH7-44-GR", "Samsung", "Galaxy Watch7", "Wearables", 1099, 4, 1, "44mm", "Green", "unit"),
    ("APL-APP2-USB-C", "Apple", "AirPods Pro (2nd gen)", "Audio", 999, 9, 2, "USB-C", "White", "unit"),
    ("APL-APP4-ANC", "Apple", "AirPods 4 with ANC", "Audio", 749, 6, 2, "ANC", "White", "unit"),
    ("SAM-BUDS3P-SI", "Samsung", "Galaxy Buds3 Pro", "Audio", 899, 5, 1, "Pro", "Silver", "unit"),
    ("APL-CHG-30W", "Apple", "USB-C 30W Power Adapter", "Accessories", 199, 18, 5, "30W", "White", "unit"),
    ("APL-MAGS-CASE16", "Apple", "MagSafe Silicone Case (iPhone 16)", "Accessories", 229, 12, 3, "iPhone 16", "Black", "unit"),
    ("UNV-SCRN-GLASS", "MobWiz", "Tempered Glass Screen Protector", "Accessories", 79, 24, 6, "Universal", "Clear", "unit"),
]


def _table_exists(cursor, table_name):
    cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def _seed_products(cursor):
    cursor.executemany(
        """
        INSERT OR IGNORE INTO menu_items
            (sku, brand, model, name, category, price, stock, min_stock, max_stock, storage, color, unit)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                sku, brand, model, model, category, price, stock, min_stock,
                max(stock * 2, 10), storage, color, unit
            )
            for sku, brand, model, category, price, stock, min_stock, storage, color, unit in PRODUCTS
        ],
    )


def _initial_password(environment_key, local_default):
    password = os.environ.get(environment_key, local_default)
    if os.environ.get("RENDER") and len(password) < 12:
        raise RuntimeError("{} must be at least 12 characters".format(environment_key))
    return password


def setup_database():
    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")

        legacy_restaurant_schema = (
            _table_exists(cursor, "ingredients") or _table_exists(cursor, "recipes")
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS menu_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                category TEXT,
                image_url TEXT,
                image_path TEXT,
                sku TEXT UNIQUE,
                brand TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL DEFAULT '',
                storage TEXT NOT NULL DEFAULT '',
                stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
                min_stock INTEGER NOT NULL DEFAULT 2 CHECK (min_stock >= 0),
                max_stock INTEGER NOT NULL DEFAULT 10 CHECK (max_stock >= 0),
                unit TEXT NOT NULL DEFAULT 'unit'
            )
            """
        )

        columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(menu_items)").fetchall()
        }
        product_columns = {
            "sku": "TEXT",
            "brand": "TEXT NOT NULL DEFAULT ''",
            "model": "TEXT NOT NULL DEFAULT ''",
            "color": "TEXT NOT NULL DEFAULT ''",
            "storage": "TEXT NOT NULL DEFAULT ''",
            "stock": "INTEGER NOT NULL DEFAULT 0",
            "min_stock": "INTEGER NOT NULL DEFAULT 2",
            "max_stock": "INTEGER NOT NULL DEFAULT 10",
            "unit": "TEXT NOT NULL DEFAULT 'unit'",
            "image_url": "TEXT",
            "image_path": "TEXT",
        }
        for column, definition in product_columns.items():
            if column not in columns:
                cursor.execute(
                    "ALTER TABLE menu_items ADD COLUMN {} {}".format(column, definition)
                )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE,
                points INTEGER DEFAULT 0,
                total_spent REAL DEFAULT 0.0,
                visits INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL UNIQUE,
                daily_sales REAL NOT NULL,
                transactions INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                total_amount REAL NOT NULL,
                tax REAL NOT NULL,
                discount REAL NOT NULL,
                customer_id INTEGER,
                payment_method TEXT DEFAULT 'Cash',
                status TEXT DEFAULT 'completed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        order_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "payment_method" not in order_columns:
            cursor.execute(
                "ALTER TABLE orders ADD COLUMN payment_method TEXT DEFAULT 'Cash'"
            )
        if "status" not in order_columns:
            cursor.execute(
                "ALTER TABLE orders ADD COLUMN status TEXT DEFAULT 'completed'"
            )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                menu_item_id INTEGER,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        if legacy_restaurant_schema:
            cursor.execute("DELETE FROM order_items")
            cursor.execute("DELETE FROM orders")
            cursor.execute("DELETE FROM sales")
            cursor.execute("DELETE FROM customers")
            cursor.execute("DROP TABLE IF EXISTS recipes")
            cursor.execute("DROP TABLE IF EXISTS ingredients")
            cursor.execute("DELETE FROM menu_items")

        _seed_products(cursor)

        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            cursor.executemany(
                "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                [
                    (
                        "manager",
                        hash_password(_initial_password("MOBWIZ_MANAGER_PASSWORD", "manager")),
                        "manager",
                    ),
                    (
                        "cashier",
                        hash_password(_initial_password("MOBWIZ_CASHIER_PASSWORD", "cashier")),
                        "cashier",
                    ),
                ],
            )


setup_database()
print("MobWiz database is ready.")
