-- Full lifecycle demo. Run after load_all.sh:  mysql -uroot < sql/demo_flow.sql
USE foodloop;
SELECT '1. Preview, then match critical request #1 (50 kg cooked meals)' AS step;
CALL preview_matches(1);
CALL match_request(1);
SELECT '2. Match the other open requests' AS step;
CALL match_request(2); CALL match_request(4); CALL match_request(5);

SELECT '3. Confirm and deliver request #1' AS step;
SET @a = (SELECT MIN(reservation_id) FROM reservation WHERE request_id = 1 AND status = 'ACTIVE');
SET @b = (SELECT MAX(reservation_id) FROM reservation WHERE request_id = 1 AND status = 'ACTIVE');
CALL confirm_reservation(@a); CALL confirm_reservation(@b);
CALL assign_delivery(@a, NULL); CALL assign_delivery(@b, NULL);
SET @da = (SELECT delivery_id FROM delivery WHERE reservation_id = @a);
SET @db = (SELECT delivery_id FROM delivery WHERE reservation_id = @b);
CALL update_delivery(@da,'PICKED_UP'); CALL update_delivery(@da,'DELIVERED'); CALL update_delivery(@db,'DELIVERED');
SELECT request_id, status FROM food_request WHERE request_id <= 6;

SELECT '4. A failed delivery returns the stock' AS step;
SET @c = (SELECT MIN(reservation_id) FROM reservation WHERE request_id = 2 AND status = 'ACTIVE');
SET @item = (SELECT item_id FROM reservation WHERE reservation_id = @c);
CALL confirm_reservation(@c);
CALL assign_delivery(@c, 3);
CALL update_delivery((SELECT delivery_id FROM delivery WHERE reservation_id = @c), 'FAILED');
SELECT reservation_id, status FROM reservation WHERE reservation_id = @c;
SELECT item_id, quantity_available, status FROM food_item WHERE item_id = @item;

SELECT '5. Cancel a request and release its held stock' AS step;
CALL cancel_request(4);
SELECT request_id, status FROM food_request WHERE request_id = 4;

SELECT '6. Impact and notifications' AS step;
SELECT * FROM impact_summary;
SELECT audience, target_id, kind, message FROM notification ORDER BY notification_id DESC LIMIT 8;
SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 10;
