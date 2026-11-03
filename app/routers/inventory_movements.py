import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import errors

from app.db import get_conn
from app.schemas import MovementCreate, MovementRead, MovementType

router = APIRouter(prefix="/inventory-movements", tags=["inventory-movements"])

BALANCE_CONSTRAINT = "products_quantity_check"

@router.post("", response_model=MovementRead, status_code=status.HTTP_201_CREATED)
def create_movement(body: MovementCreate, conn: psycopg.Connection = Depends(get_conn)):
    try:
        row = conn.execute(
            """
            INSERT INTO inventory_movements (product_id, type, quantity)
            VALUES (%s, %s, %s)
            RETURNING *
            """,
            (body.product_id, body.type.value, body.quantity),
        ).fetchone()
    except errors.ForeignKeyViolation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {body.product_id} not found",
        ) from None
    except errors.CheckViolation as exc:
        if exc.diag.constraint_name == BALANCE_CONSTRAINT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Insufficient inventory for this OUT movement",
            ) from None
        raise

    conn.commit()
    return row


@router.get("", response_model=list[MovementRead])
def list_movements(
    product_id: int | None = Query(default=None, gt=0),
    movement_type: MovementType | None = Query(default=None, alias="type"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    conn: psycopg.Connection = Depends(get_conn),
):
    conditions: list[str] = []
    params: dict = {"limit": limit, "offset": offset}

    if product_id is not None:
        conditions.append("product_id = %(product_id)s")
        params["product_id"] = product_id
    if movement_type is not None:
        conditions.append("type = %(type)s")
        params["type"] = movement_type.value

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    return conn.execute(
        f"""
        SELECT * FROM inventory_movements
        {where}
        ORDER BY created_at DESC, id DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        params,
    ).fetchall()


@router.get("/{movement_id}", response_model=MovementRead)
def get_movement(movement_id: int, conn: psycopg.Connection = Depends(get_conn)):
    row = conn.execute(
        "SELECT * FROM inventory_movements WHERE id = %s", (movement_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movement not found")
    return row
