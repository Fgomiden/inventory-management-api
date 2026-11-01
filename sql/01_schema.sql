CREATE TABLE products (
  id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sku          VARCHAR(30)  NOT NULL UNIQUE,
  name         VARCHAR(120) NOT NULL,
  price        NUMERIC(10,2) NOT NULL CHECK (price >= 0),
  quantity     INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
  min_quantity INTEGER NOT NULL DEFAULT 5 CHECK (min_quantity >= 0),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inventory_movements (
  id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
  type       VARCHAR(3) NOT NULL CHECK (type IN ('IN','OUT')),
  quantity   INTEGER NOT NULL CHECK (quantity > 0),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_movements_product ON inventory_movements(product_id);

CREATE INDEX idx_movements_product_date
  ON inventory_movements (product_id, created_at DESC);
