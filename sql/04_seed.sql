INSERT INTO products (sku, name, price, quantity) VALUES
  ('SKU-001', 'Teclado Mecânico', 249.90, 0),
  ('SKU-002', 'Mouse Óptico',      59.90, 0);

INSERT INTO inventory_movements (product_id, type, quantity) VALUES
  (1, 'IN', 20), (1, 'OUT', 3), (2, 'IN', 10);
