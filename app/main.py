from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI

from app.db import get_conn, pool
from app.routers import inventory_movements, products


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True, timeout=10)
    yield
    pool.close()


app = FastAPI(title="Inventory Management API", lifespan=lifespan)
app.include_router(products.router)
app.include_router(inventory_movements.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db(conn: psycopg.Connection = Depends(get_conn)):
    conn.execute("SELECT 1")
    return {"db": "ok"}
