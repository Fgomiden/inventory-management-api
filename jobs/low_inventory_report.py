"""Relatório diário de produtos com estoque no mínimo ou abaixo dele.

Uso:
    uv run python -m jobs.low_inventory_report
    uv run python -m jobs.low_inventory_report --output-dir /tmp/reports --date 2026-11-02

Códigos de saída: 0 = sucesso (com ou sem produtos em alerta), 1 = erro.
"""

import argparse
import csv
import logging
import os
import sys
from datetime import date
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

logger = logging.getLogger("low_inventory_report")

FIELDS = ["sku", "name", "quantity", "min_quantity", "shortfall"]

QUERY = """
    SELECT sku, name, quantity, min_quantity,
           (min_quantity - quantity) AS shortfall
    FROM low_inventory
    ORDER BY shortfall DESC, sku
"""


def fetch_low_inventory(conn: psycopg.Connection) -> list[dict]:
    """Lê a view low_inventory. Separada do main() para ser testável."""
    return conn.execute(QUERY).fetchall()


def write_report(rows: list[dict], output_dir: Path, report_date: date) -> Path:
    """Grava o CSV de forma atômica e idempotente (mesma data = mesmo arquivo)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    final = output_dir / f"low_inventory_{report_date.isoformat()}.csv"
    tmp = final.with_suffix(".csv.tmp")

    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    tmp.replace(final)  # rename atômico: ninguém lê um arquivo pela metade
    return final


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Daily low inventory report")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(os.environ.get("REPORT_DIR", "reports")),
    )
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        default=None,
        help="Report date (YYYY-MM-DD). Default: today. Useful for backfills.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
    )

    report_date = args.date or date.today()
    logger.info("job started report_date=%s", report_date)

    try:
        from app.config import settings  # import tardio: erro de config cai no except

        with psycopg.connect(
            settings.database_url, row_factory=dict_row, connect_timeout=10
        ) as conn:
            conn.read_only = True  # o job nunca altera dados
            rows = fetch_low_inventory(conn)

        path = write_report(rows, args.output_dir, report_date)
    except Exception:
        logger.exception("job failed")
        return 1

    if rows:
        logger.warning("%d product(s) at or below minimum inventory", len(rows))
        for r in rows:
            logger.info(
                "sku=%s quantity=%s min=%s shortfall=%s",
                r["sku"],
                r["quantity"],
                r["min_quantity"],
                r["shortfall"],
            )
    else:
        logger.info("no products at or below minimum inventory")

    logger.info("report written path=%s rows=%d", path, len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
