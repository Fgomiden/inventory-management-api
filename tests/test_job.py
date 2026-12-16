import csv

from app.config import settings
from jobs.low_inventory_report import fetch_low_inventory, main


def test_fetch_low_inventory_returns_only_low_products_ordered_by_shortfall(db, make_product):
    make_product(sku="A", min_quantity=5, quantity=2)    # falta 3
    make_product(sku="B", min_quantity=10, quantity=0)   # falta 10
    make_product(sku="C", min_quantity=5, quantity=50)   # saudável

    rows = fetch_low_inventory(db)

    assert [r["sku"] for r in rows] == ["B", "A"]
    assert rows[0]["shortfall"] == 10


def test_product_exactly_at_minimum_is_included(db, make_product):
    # Documenta a regra de negócio da view (<=). Se você optou por "<", inverta o assert.
    make_product(sku="EDGE", min_quantity=5, quantity=5)

    assert [r["sku"] for r in fetch_low_inventory(db)] == ["EDGE"]


def test_main_writes_report_and_exits_zero(db, make_product, tmp_path):
    make_product(sku="LOW", min_quantity=10, quantity=1)

    code = main(["--output-dir", str(tmp_path), "--date", "2026-11-03"])

    assert code == 0
    with (tmp_path / "low_inventory_2026-11-03.csv").open(newline="", encoding="utf-8") as f:
        assert [r["sku"] for r in csv.DictReader(f)] == ["LOW"]


def test_main_exits_one_when_database_is_unreachable(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_url", "postgresql://app:x@localhost:1/none")

    assert main(["--output-dir", str(tmp_path), "--date", "2026-11-03"]) == 1
    assert not list(tmp_path.glob("*.csv"))  # sem arquivo = o job não rodou
