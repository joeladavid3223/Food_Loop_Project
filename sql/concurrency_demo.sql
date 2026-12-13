-- Double-booking prevention demo. Needs TWO mysql sessions on database foodloop.
-- Reset first:  ./sql/load_all.sh
-- Setup (either session):
--   INSERT INTO food_request(recipient_id,category_id,qty_needed,needed_by,urgency)
--   VALUES (2,5,70,NOW()+INTERVAL 8 HOUR,'HIGH'),(3,5,70,NOW()+INTERVAL 8 HOUR,'HIGH');   -- requests 7 and 8
-- Session A:  CALL match_request(7);
-- Session B (at the same time):  CALL match_request(8);
-- match_request locks candidate rows with SELECT ... FOR UPDATE, so B waits for A.
-- Expected: only 100 litres of milk exist; reservations total exactly 100 (e.g. 70 + 30).
--   Request 8 stays OPEN with 40 unmet. Stock is never oversold.
SELECT request_id, item_id, quantity, status FROM reservation;
SELECT item_id, quantity_total, quantity_available, status FROM food_item WHERE item_id = 4;

-- Manual lock proof: Session A runs the next two lines and waits; Session B runs CALL match_request(7) and blocks.
-- START TRANSACTION; SELECT * FROM food_item WHERE category_id = 5 FOR UPDATE;   -- ... COMMIT; to release
