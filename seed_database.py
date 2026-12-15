from database_setup import PRODUCTS, connect_db, setup_database


setup_database()
with connect_db() as connection:
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO menu_items
                (sku, brand, model, name, category, price, stock, min_stock,
                 max_stock, storage, color, unit)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (sku) DO UPDATE SET
                brand = EXCLUDED.brand,
                model = EXCLUDED.model,
                name = EXCLUDED.name,
                category = EXCLUDED.category,
                price = EXCLUDED.price,
                stock = EXCLUDED.stock,
                min_stock = EXCLUDED.min_stock,
                max_stock = EXCLUDED.max_stock,
                storage = EXCLUDED.storage,
                color = EXCLUDED.color,
                unit = EXCLUDED.unit
            """,
            [
                (
                    sku, brand, model, model, category, price, stock, min_stock,
                    max(stock * 2, 10), storage, color, unit
                )
                for sku, brand, model, category, price, stock, min_stock,
                storage, color, unit in PRODUCTS
            ],
        )

print("MobWiz starter phones, tablets, wearables, audio, and accessories are ready.")
