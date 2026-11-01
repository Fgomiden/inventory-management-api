# app/routers/products.py
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import errors

from app.db import get_conn
from app.schemas import ProductCreate, ProductRead, ProductUpdate

router = APIRouter(prefix="/products", tags=["products"])


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductCreate, conn: psycopg.Connection = Depends(get_conn)):
    try:
        row = conn.execute(
            """
            INSERT INTO products (sku, name, price, min_quantity)
            VALUES (%(sku)s, %(name)s, %(price)s, %(min_quantity)s)
            RETURNING *
            """,
            body.model_dump(),
        ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"SKU '{body.sku}' already exists",
        ) from None
    return row


@router.get("", response_model=list[ProductRead])
def list_products(
    search: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    conn: psycopg.Connection = Depends(get_conn),
):
    where = ""
    params: dict = {"limit": limit, "offset": offset}
    if search:
        where = "WHERE name ILIKE %(pattern)s OR sku ILIKE %(pattern)s"
        params["pattern"] = f"%{search}%"

    return conn.execute(
        f"SELECT * FROM products {where} ORDER BY id LIMIT %(limit)s OFFSET %(offset)s",
        params,
    ).fetchall()


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, conn: psycopg.Connection = Depends(get_conn)):
    row = conn.execute("SELECT * FROM products WHERE id = %s", (product_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return row


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    body: ProductUpdate,
    conn: psycopg.Connection = Depends(get_conn),
):
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update",
        )

    # Os nomes das colunas vêm das chaves de ProductUpdate (extra="forbid"),
    # nunca do cliente. Os valores continuam parametrizados.
    set_clause = ", ".join(f"{col} = %({col})s" for col in changes)
    row = conn.execute(
        f"UPDATE products SET {set_clause} WHERE id = %(id)s RETURNING *",
        {**changes, "id": product_id},
    ).fetchone()

    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return row
