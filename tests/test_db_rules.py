import pytest
from psycopg import errors

RECONCILIATION = """
    SELECT p.sku
    FROM products p
    LEFT JOIN inventory_movements m ON m.product_id = p.id
    GROUP BY p.id
    HAVING p.quantity <> COALESCE(SUM(CASE m.type WHEN 'IN' THEN m.quantity ELSE -m.quantity END), 0)
"""


def _movement(db, product_id, type_, quantity):
    db.execute(
        "INSERT INTO inventory_movements (product_id, type, quantity) VALUES (%s, %s, %s)",
        (product_id, type_, quantity),
    )


def _balance(db, product_id):
    return db.execute("SELECT quantity FROM products WHERE id = %s", (product_id,)).fetchone()[
        "quantity"
    ]


def test_duplicate_sku_is_rejected(make_product):
    make_product(sku="DUP")
    with pytest.raises(errors.UniqueViolation):
        make_product(sku="DUP")


def test_negative_price_is_rejected(make_product):
    with pytest.raises(errors.CheckViolation):
        make_product(price="-1")


def test_movements_update_balance_through_trigger(db, make_product):
    p = make_product()
    _movement(db, p["id"], "IN", 20)
    _movement(db, p["id"], "OUT", 3)
    assert _balance(db, p["id"]) == 17


def test_out_beyond_balance_fails_and_leaves_no_trace(db, make_product):
    p = make_product(quantity=5)  # gera 1 movimento IN
    with pytest.raises(errors.CheckViolation):
        _movement(db, p["id"], "OUT", 6)

    assert _balance(db, p["id"]) == 5
    total = db.execute("SELECT count(*) AS n FROM inventory_movements").fetchone()["n"]
    assert total == 1  # só o IN inicial: o INSERT do OUT foi desfeito junto


def test_cannot_delete_product_with_history(db, make_product):
    p = make_product(quantity=5)
    with pytest.raises(errors.ForeignKeyViolation):
        db.execute("DELETE FROM products WHERE id = %s", (p["id"],))


def test_balance_reconciles_with_history(db, make_product):
    a = make_product(sku="A", quantity=30)
    b = make_product(sku="B", quantity=10)
    _movement(db, a["id"], "OUT", 7)
    _movement(db, b["id"], "OUT", 10)
    _movement(db, b["id"], "IN", 4)

    assert db.execute(RECONCILIATION).fetchall() == []
