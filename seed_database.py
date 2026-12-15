import sqlite3

from database_setup import DB_PATH, PRODUCTS


with sqlite3.connect(DB_PATH) as connection:
    connection.executemany(
        """
        INSERT INTO menu_items
            (sku, brand, model, name, category, price, stock, min_stock, max_stock, storage, color, unit)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sku) DO UPDATE SET
            brand = excluded.brand,
            model = excluded.model,
            name = excluded.name,
            category = excluded.category,
            price = excluded.price,
            stock = excluded.stock,
            min_stock = excluded.min_stock,
            max_stock = excluded.max_stock,
            storage = excluded.storage,
            color = excluded.color,
            unit = excluded.unit
        """,
        [
            (
                sku, brand, model, model, category, price, stock, min_stock,
                max(stock * 2, 10), storage, color, unit
            )
            for sku, brand, model, category, price, stock, min_stock, storage, color, unit in PRODUCTS
        ],
    )

print("MobWiz starter phones, tablets, wearables, audio, and accessories are ready.")
