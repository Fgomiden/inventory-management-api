CREATE FUNCTION apply_inventory_movement() RETURNS trigger AS $$
BEGIN
  UPDATE products
     SET quantity = quantity + CASE NEW.type WHEN 'IN' THEN NEW.quantity
                                             ELSE -NEW.quantity END
   WHERE id = NEW.product_id;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_apply_movement
AFTER INSERT ON inventory_movements
FOR EACH ROW EXECUTE FUNCTION apply_inventory_movement();
