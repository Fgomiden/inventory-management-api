from decimal import Decimal


def _create_product(client, **overrides):
    payload = {"sku": "SKU-T1", "name": "Teclado", "price": "10.00", **overrides}
    return client.post("/products", json=payload)


def _movement(client, product_id, type_, quantity):
    return client.post(
        "/inventory-movements",
        json={"product_id": product_id, "type": type_, "quantity": quantity},
    )


def test_health_db(client):
    assert client.get("/health/db").json() == {"db": "ok"}


def test_create_product_starts_with_zero_quantity(client):
    r = _create_product(client)
    assert r.status_code == 201
    assert r.json()["quantity"] == 0
    assert Decimal(r.json()["price"]) == Decimal("10.00")


def test_duplicate_sku_returns_409(client):
    assert _create_product(client).status_code == 201
    assert _create_product(client).status_code == 409


def test_quantity_is_not_accepted_on_create(client):
    assert _create_product(client, quantity=50).status_code == 422


def test_negative_price_returns_422(client):
    assert _create_product(client, price="-1").status_code == 422


def test_get_unknown_product_returns_404(client):
    assert client.get("/products/9999").status_code == 404


def test_patch_rules(client):
    pid = _create_product(client).json()["id"]

    assert client.patch(f"/products/{pid}", json={}).status_code == 400
    assert client.patch(f"/products/{pid}", json={"name": None}).status_code == 422

    r = client.patch(f"/products/{pid}", json={"price": "25.50"})
    assert r.status_code == 200
    assert Decimal(r.json()["price"]) == Decimal("25.50")


def test_in_movement_increases_balance(client):
    pid = _create_product(client).json()["id"]

    assert _movement(client, pid, "IN", 50).status_code == 201
    assert client.get(f"/products/{pid}").json()["quantity"] == 50


def test_out_beyond_balance_returns_409_and_keeps_balance(client):
    pid = _create_product(client).json()["id"]
    _movement(client, pid, "IN", 10)

    assert _movement(client, pid, "OUT", 11).status_code == 409

    assert client.get(f"/products/{pid}").json()["quantity"] == 10
    assert len(client.get("/inventory-movements").json()) == 1


def test_movement_for_unknown_product_returns_404(client):
    assert _movement(client, 9999, "IN", 1).status_code == 404


def test_list_movements_filters_by_type(client):
    pid = _create_product(client).json()["id"]
    _movement(client, pid, "IN", 10)
    _movement(client, pid, "OUT", 2)

    r = client.get("/inventory-movements", params={"product_id": pid, "type": "OUT"})
    assert [m["type"] for m in r.json()] == ["OUT"]
