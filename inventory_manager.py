import sqlite3

import database_setup

DB_PATH = database_setup.DB_PATH


def run_query(query, params=()):
    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.cursor()
        cursor.execute(query, params)
        connection.commit()
        return cursor.fetchall()


def list_products():
    return run_query(
        """
        SELECT id, sku, brand, model, category, price, stock, min_stock, max_stock
        FROM menu_items
        ORDER BY category, brand, model
        """
    )
