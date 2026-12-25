import sqlite3
from . import config


def load_schema(conn, sql_path=None):
    sql_path = sql_path or config.SHOP_SQL
    with open(sql_path, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()


def connect(path=None):
    """Создаёт соединение с уже загруженной базой.

    По умолчанию база хранится в памяти (":memory:").
    Для обычного чата можно передать путь к файлу shop.db.
    """
    conn = sqlite3.connect(path if path else ":memory:")
    conn.row_factory = sqlite3.Row
    load_schema(conn)
    return conn


def get_customer(conn, email):
    return conn.execute(
        "SELECT * FROM customers WHERE email = ?", (email,)
    ).fetchone()


def get_orders(conn, customer_id):
    return conn.execute(
        "SELECT o.id, c.title AS course_title, o.status, o.amount, "
        "       o.progress_pct, o.created_at, o.comment "
        "FROM orders o JOIN courses c ON o.course_id = c.id "
        "WHERE o.customer_id = ? ORDER BY o.id",
        (customer_id,),
    ).fetchall()


def get_order(conn, order_id, customer_id):
    return conn.execute(
        "SELECT o.id, c.title AS course_title, o.status, o.amount, "
        "       o.progress_pct, o.created_at, o.comment, "
        "       c.price AS course_price, c.start_date AS course_start, "
        "       c.status AS course_status "
        "FROM orders o JOIN courses c ON o.course_id = c.id "
        "WHERE o.id = ? AND o.customer_id = ?",
        (order_id, customer_id),
    ).fetchone()


def get_certificate(conn, order_id):
    return conn.execute(
        "SELECT * FROM certificates WHERE order_id = ?", (order_id,)
    ).fetchone()


def insert_certificate(conn, order_id, created_at):
    conn.execute(
        "INSERT INTO certificates (order_id, created_at) VALUES (?, ?)",
        (order_id, created_at),
    )
    conn.commit()


def insert_refund(conn, order_id, amount, created_at, reason):
    conn.execute(
        "INSERT INTO refunds (order_id, amount, created_at, reason) "
        "VALUES (?, ?, ?, ?)",
        (order_id, amount, created_at, reason),
    )
    conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
    conn.commit()
