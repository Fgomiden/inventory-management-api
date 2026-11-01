CREATE VIEW low_inventory AS
SELECT id, sku, name, quantity, min_quantity
FROM products
WHERE quantity <= min_quantity;
