from database_setup import connect_db


def run_query(query, params=()):
    with connect_db() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query.replace("?", "%s"), params)
            return cursor.fetchall() if cursor.description else []


def list_products():
    return run_query(
        """
        SELECT id, sku, brand, model, category, price, stock, min_stock, max_stock
        FROM menu_items
        ORDER BY category, brand, model
        """
    )
