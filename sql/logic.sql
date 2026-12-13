USE foodloop;
SET GLOBAL event_scheduler = ON;

DELIMITER $$

-- ===================== FUNCTIONS =====================
CREATE FUNCTION haversine_km(lat1 DOUBLE, lon1 DOUBLE, lat2 DOUBLE, lon2 DOUBLE)
RETURNS DOUBLE DETERMINISTIC
BEGIN
  RETURN 6371 * 2 * ASIN(SQRT(
      POW(SIN(RADIANS(lat2 - lat1) / 2), 2) +
      COS(RADIANS(lat1)) * COS(RADIANS(lat2)) * POW(SIN(RADIANS(lon2 - lon1) / 2), 2)));
END$$

CREATE FUNCTION urgency_rank(u VARCHAR(10)) RETURNS INT DETERMINISTIC
BEGIN
  RETURN CASE u WHEN 'LOW' THEN 1 WHEN 'MEDIUM' THEN 2 WHEN 'HIGH' THEN 3 ELSE 4 END;
END$$

-- ===================== HELPER PROCEDURES (no transactions; callable from triggers) =====================
CREATE PROCEDURE notify(IN p_audience VARCHAR(10), IN p_target INT, IN p_msg VARCHAR(255), IN p_kind VARCHAR(10))
BEGIN
  INSERT INTO notification (audience, target_id, message, kind) VALUES (p_audience, p_target, p_msg, p_kind);
END$$

-- OPEN <-> MATCHED depending on how much live reserved stock covers the request
CREATE PROCEDURE sync_request_status(IN p_request_id INT)
BEGIN
  DECLARE v_status VARCHAR(10);
  DECLARE v_need, v_covered DECIMAL(10,2);
  SELECT status, qty_needed INTO v_status, v_need FROM food_request WHERE request_id = p_request_id;
  IF v_status IN ('OPEN','MATCHED') THEN
    SELECT IFNULL(SUM(quantity),0) INTO v_covered FROM reservation
     WHERE request_id = p_request_id AND status IN ('ACTIVE','CONFIRMED');
    UPDATE food_request SET status = IF(v_covered >= v_need, 'MATCHED', 'OPEN')
     WHERE request_id = p_request_id AND status <> IF(v_covered >= v_need, 'MATCHED', 'OPEN');
  END IF;
END$$

CREATE PROCEDURE sync_after_delivery(IN p_reservation_id INT)
BEGIN
  DECLARE v_item, v_req INT;
  DECLARE v_need, v_done DECIMAL(10,2);
  SELECT item_id, request_id INTO v_item, v_req FROM reservation WHERE reservation_id = p_reservation_id;
  SELECT qty_needed INTO v_need FROM food_request WHERE request_id = v_req;
  SELECT IFNULL(SUM(r.quantity),0) INTO v_done FROM reservation r
    JOIN delivery d ON d.reservation_id = r.reservation_id AND d.status = 'DELIVERED'
   WHERE r.request_id = v_req;
  IF v_done >= v_need THEN
    UPDATE food_request SET status = 'FULFILLED' WHERE request_id = v_req;
  END IF;
  UPDATE food_item SET status = 'DISTRIBUTED'
   WHERE item_id = v_item AND quantity_available = 0 AND status <> 'EXPIRED'
     AND NOT EXISTS (SELECT 1 FROM reservation r
                      WHERE r.item_id = v_item AND r.status IN ('ACTIVE','CONFIRMED')
                        AND NOT EXISTS (SELECT 1 FROM delivery d
                                         WHERE d.reservation_id = r.reservation_id AND d.status = 'DELIVERED'));
END$$

-- ===================== TRIGGERS =====================
-- food_item
CREATE TRIGGER trg_item_bi BEFORE INSERT ON food_item FOR EACH ROW
BEGIN
  IF NEW.expiry_at <= NOW() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot list food that is already expired';
  END IF;
  SET NEW.quantity_available = NEW.quantity_total;
  SET NEW.status = 'AVAILABLE';
END$$

CREATE TRIGGER trg_item_ai AFTER INSERT ON food_item FOR EACH ROW
BEGIN
  INSERT INTO audit_log(entity, entity_id, action)
  VALUES ('food_item', NEW.item_id, CONCAT('Listed ', NEW.quantity_total, ' ', NEW.unit, ' of ', NEW.name));
  CALL notify('admin', NULL, CONCAT('New listing: ', NEW.quantity_total, ' ', NEW.unit, ' of ', NEW.name), 'info');
END$$

CREATE TRIGGER trg_item_au AFTER UPDATE ON food_item FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log(entity, entity_id, action)
    VALUES ('food_item', NEW.item_id, CONCAT('Status ', OLD.status, ' -> ', NEW.status));
  END IF;
END$$

-- food_request
CREATE TRIGGER trg_request_bi BEFORE INSERT ON food_request FOR EACH ROW
BEGIN
  DECLARE v_cap DECIMAL(8,2);
  SELECT capacity_kg INTO v_cap FROM recipient WHERE recipient_id = NEW.recipient_id;
  IF NEW.qty_needed > v_cap THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Requested quantity exceeds the recipient storage capacity';
  END IF;
  IF NEW.needed_by <= NOW() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Needed-by time must be in the future';
  END IF;
  SET NEW.status = 'OPEN';
END$$

CREATE TRIGGER trg_request_ai AFTER INSERT ON food_request FOR EACH ROW
BEGIN
  INSERT INTO audit_log(entity, entity_id, action)
  VALUES ('food_request', NEW.request_id, CONCAT('Request created: ', NEW.qty_needed, ' needed, urgency ', NEW.urgency));
  CALL notify('admin', NULL, CONCAT('New ', NEW.urgency, ' request #', NEW.request_id, ' for ', NEW.qty_needed), 'info');
END$$

CREATE TRIGGER trg_request_au AFTER UPDATE ON food_request FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log(entity, entity_id, action)
    VALUES ('food_request', NEW.request_id, CONCAT('Status ', OLD.status, ' -> ', NEW.status));
    IF NEW.status = 'FULFILLED' THEN
      CALL notify('recipient', NEW.recipient_id, CONCAT('Request #', NEW.request_id, ' has been fully delivered'), 'success');
    ELSEIF NEW.status = 'CANCELLED' THEN
      CALL notify('admin', NULL, CONCAT('Request #', NEW.request_id, ' was cancelled'), 'warning');
    END IF;
  END IF;
END$$

-- reservation: validation + stock accounting
CREATE TRIGGER trg_res_bi BEFORE INSERT ON reservation FOR EACH ROW
BEGIN
  DECLARE v_avail DECIMAL(8,2);
  DECLARE v_exp DATETIME;
  DECLARE v_icat, v_rcat INT;
  DECLARE v_rstatus VARCHAR(10);

  SELECT quantity_available, expiry_at, category_id INTO v_avail, v_exp, v_icat
    FROM food_item WHERE item_id = NEW.item_id FOR UPDATE;
  SELECT category_id, status INTO v_rcat, v_rstatus FROM food_request WHERE request_id = NEW.request_id;

  IF v_exp <= NOW() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot reserve: item has expired';
  END IF;
  IF NEW.quantity > v_avail THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot reserve: quantity exceeds available stock';
  END IF;
  IF v_icat <> v_rcat THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot reserve: item category does not match request';
  END IF;
  IF v_rstatus <> 'OPEN' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot reserve: request is not open';
  END IF;
  IF NEW.hold_until > v_exp THEN SET NEW.hold_until = v_exp; END IF;
END$$

CREATE TRIGGER trg_res_ai AFTER INSERT ON reservation FOR EACH ROW
BEGIN
  DECLARE v_name VARCHAR(100);
  DECLARE v_donor, v_recip INT;
  UPDATE food_item SET quantity_available = quantity_available - NEW.quantity WHERE item_id = NEW.item_id;
  UPDATE food_item SET status = 'RESERVED'
   WHERE item_id = NEW.item_id AND quantity_available = 0 AND status = 'AVAILABLE';
  INSERT INTO audit_log(entity, entity_id, action)
  VALUES ('reservation', NEW.reservation_id,
          CONCAT('Reserved ', NEW.quantity, ' of item ', NEW.item_id, ' for request ', NEW.request_id));
  SELECT name, donor_id INTO v_name, v_donor FROM food_item WHERE item_id = NEW.item_id;
  SELECT recipient_id INTO v_recip FROM food_request WHERE request_id = NEW.request_id;
  CALL notify('recipient', v_recip, CONCAT(NEW.quantity, ' of ', v_name, ' reserved for your request #', NEW.request_id), 'info');
  CALL notify('donor', v_donor, CONCAT(NEW.quantity, ' of your ', v_name, ' was reserved for request #', NEW.request_id), 'info');
  CALL sync_request_status(NEW.request_id);
END$$

CREATE TRIGGER trg_res_bu BEFORE UPDATE ON reservation FOR EACH ROW
BEGIN
  IF OLD.status IN ('RELEASED','EXPIRED') AND NEW.status <> OLD.status THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Reservation is closed and cannot change status';
  END IF;
  IF OLD.status = 'CONFIRMED' AND NEW.status = 'ACTIVE' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Confirmed reservation cannot go back to active';
  END IF;
  IF OLD.status = 'ACTIVE' AND NEW.status = 'CONFIRMED' AND OLD.hold_until < NOW() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Reservation hold has lapsed';
  END IF;
END$$

CREATE TRIGGER trg_res_au AFTER UPDATE ON reservation FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log(entity, entity_id, action)
    VALUES ('reservation', NEW.reservation_id, CONCAT('Status ', OLD.status, ' -> ', NEW.status));
    IF NEW.status IN ('RELEASED','EXPIRED') THEN
      UPDATE food_item SET quantity_available = quantity_available + NEW.quantity WHERE item_id = NEW.item_id;
      UPDATE food_item SET status = 'AVAILABLE'
       WHERE item_id = NEW.item_id AND status = 'RESERVED' AND expiry_at > NOW();
    END IF;
    CALL sync_request_status(NEW.request_id);
  END IF;
END$$

-- volunteer cannot be marked free while a delivery is in progress
CREATE TRIGGER trg_volunteer_bu BEFORE UPDATE ON volunteer FOR EACH ROW
BEGIN
  IF NEW.available = TRUE AND OLD.available = FALSE AND
     EXISTS (SELECT 1 FROM delivery WHERE volunteer_id = NEW.volunteer_id AND status IN ('ASSIGNED','PICKED_UP')) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Volunteer has a delivery in progress';
  END IF;
END$$

-- delivery
CREATE TRIGGER trg_delivery_bi BEFORE INSERT ON delivery FOR EACH ROW
BEGIN
  DECLARE v_rstatus VARCHAR(10);
  DECLARE v_avail BOOLEAN;
  SELECT status INTO v_rstatus FROM reservation WHERE reservation_id = NEW.reservation_id;
  SELECT available INTO v_avail FROM volunteer WHERE volunteer_id = NEW.volunteer_id FOR UPDATE;
  IF v_rstatus <> 'CONFIRMED' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only confirmed reservations can be delivered';
  END IF;
  IF NOT v_avail THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Volunteer is not available';
  END IF;
  SET NEW.status = 'ASSIGNED';
END$$

CREATE TRIGGER trg_delivery_ai AFTER INSERT ON delivery FOR EACH ROW
BEGIN
  DECLARE v_name VARCHAR(100);
  DECLARE v_donor_name VARCHAR(100);
  SELECT fi.name, d.name INTO v_name, v_donor_name
    FROM reservation r JOIN food_item fi ON fi.item_id = r.item_id JOIN donor d ON d.donor_id = fi.donor_id
   WHERE r.reservation_id = NEW.reservation_id;
  UPDATE volunteer SET available = FALSE WHERE volunteer_id = NEW.volunteer_id;
  INSERT INTO audit_log(entity, entity_id, action)
  VALUES ('delivery', NEW.delivery_id, CONCAT('Assigned to volunteer ', NEW.volunteer_id));
  CALL notify('volunteer', NEW.volunteer_id, CONCAT('New pickup: ', v_name, ' from ', v_donor_name), 'info');
END$$

CREATE TRIGGER trg_delivery_bu BEFORE UPDATE ON delivery FOR EACH ROW
BEGIN
  IF OLD.status IN ('DELIVERED','FAILED') AND NEW.status <> OLD.status THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Delivery is closed and cannot change status';
  END IF;
  IF NEW.status = 'PICKED_UP' AND NEW.pickup_at IS NULL THEN SET NEW.pickup_at = NOW(); END IF;
  IF NEW.status = 'DELIVERED' THEN
    IF NEW.pickup_at IS NULL THEN SET NEW.pickup_at = NOW(); END IF;
    IF NEW.delivered_at IS NULL THEN SET NEW.delivered_at = NOW(); END IF;
  END IF;
END$$

CREATE TRIGGER trg_delivery_au AFTER UPDATE ON delivery FOR EACH ROW
BEGIN
  DECLARE v_donor, v_recip INT;
  DECLARE v_name, v_rname VARCHAR(100);
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log(entity, entity_id, action)
    VALUES ('delivery', NEW.delivery_id, CONCAT('Status ', OLD.status, ' -> ', NEW.status));
    SELECT fi.donor_id, fi.name, rq.recipient_id, rc.name INTO v_donor, v_name, v_recip, v_rname
      FROM reservation r JOIN food_item fi ON fi.item_id = r.item_id
      JOIN food_request rq ON rq.request_id = r.request_id
      JOIN recipient rc ON rc.recipient_id = rq.recipient_id
     WHERE r.reservation_id = NEW.reservation_id;
    IF NEW.status IN ('DELIVERED','FAILED') THEN
      UPDATE volunteer SET available = TRUE WHERE volunteer_id = NEW.volunteer_id;
    END IF;
    IF NEW.status = 'PICKED_UP' THEN
      CALL notify('recipient', v_recip, CONCAT(v_name, ' has been picked up and is on its way'), 'info');
    ELSEIF NEW.status = 'DELIVERED' THEN
      CALL notify('donor', v_donor, CONCAT('Your ', v_name, ' was delivered to ', v_rname, '. Thank you!'), 'success');
      CALL notify('recipient', v_recip, CONCAT(v_name, ' has been delivered'), 'success');
      CALL sync_after_delivery(NEW.reservation_id);
    ELSEIF NEW.status = 'FAILED' THEN
      CALL notify('admin', NULL, CONCAT('Delivery #', NEW.delivery_id, ' of ', v_name, ' failed; stock released'), 'danger');
      UPDATE reservation SET status = 'RELEASED' WHERE reservation_id = NEW.reservation_id;
    END IF;
  END IF;
END$$

-- ===================== MATCHING =====================
-- Builds tmp_match: eligible items with distance, freshness and score.
-- Urgency shifts weights: urgent requests favour nearby food, relaxed ones favour soon-to-expire food (FEFO).
CREATE PROCEDURE build_match_candidates(IN p_request_id INT, IN p_lock BOOLEAN,
    OUT o_need DECIMAL(10,2), OUT o_remaining DECIMAL(10,2),
    OUT o_w_dist DOUBLE, OUT o_w_exp DOUBLE, OUT o_w_qty DOUBLE)
BEGIN
  DECLARE v_cat INT;
  DECLARE v_urg VARCHAR(10);
  DECLARE v_lat, v_lon DOUBLE;
  DECLARE v_covered DECIMAL(10,2);
  DECLARE v_lock INT;

  SELECT r.category_id, r.qty_needed, r.urgency, rc.latitude, rc.longitude
    INTO v_cat, o_need, v_urg, v_lat, v_lon
    FROM food_request r JOIN recipient rc ON rc.recipient_id = r.recipient_id
   WHERE r.request_id = p_request_id;
  IF v_cat IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request not found';
  END IF;

  SET o_w_dist = 0.30 + 0.10 * (urgency_rank(v_urg) - 1);
  SET o_w_qty  = 0.20;
  SET o_w_exp  = 1 - o_w_dist - o_w_qty;

  SELECT IFNULL(SUM(quantity),0) INTO v_covered FROM reservation
   WHERE request_id = p_request_id AND status IN ('ACTIVE','CONFIRMED');
  SET o_remaining = o_need - v_covered;

  IF p_lock THEN
    SELECT COUNT(*) INTO v_lock FROM food_item
     WHERE category_id = v_cat AND status = 'AVAILABLE' AND quantity_available > 0 AND expiry_at > NOW()
       FOR UPDATE;
  END IF;

  DROP TEMPORARY TABLE IF EXISTS tmp_match;
  CREATE TEMPORARY TABLE tmp_match (
    item_id INT, item_name VARCHAR(100), donor VARCHAR(100),
    quantity_available DECIMAL(8,2), expiry_at DATETIME,
    dist_km DOUBLE, hours_left DOUBLE,
    dist_score DOUBLE, exp_score DOUBLE, qty_score DOUBLE, score DOUBLE
  );

  INSERT INTO tmp_match (item_id,item_name,donor,quantity_available,expiry_at,dist_km)
  SELECT fi.item_id, fi.name, d.name, fi.quantity_available, fi.expiry_at,
         haversine_km(v_lat, v_lon, d.latitude, d.longitude)
    FROM food_item fi JOIN donor d ON d.donor_id = fi.donor_id
   WHERE fi.category_id = v_cat AND fi.status = 'AVAILABLE'
     AND fi.quantity_available > 0 AND fi.expiry_at > NOW()
     AND NOT EXISTS (SELECT 1 FROM reservation x WHERE x.item_id = fi.item_id
                        AND x.request_id = p_request_id AND x.status IN ('ACTIVE','CONFIRMED'));

  -- within 30 km and still fresh on arrival (assume 20 km/h + 30 min handling)
  DELETE FROM tmp_match
   WHERE dist_km > 30 OR TIMESTAMPDIFF(MINUTE, NOW(), expiry_at) < dist_km * 3 + 30;

  UPDATE tmp_match SET
    hours_left = TIMESTAMPDIFF(MINUTE, NOW(), expiry_at) / 60,
    dist_score = GREATEST(0, 1 - dist_km / 30),
    exp_score  = 1 - LEAST(TIMESTAMPDIFF(MINUTE, NOW(), expiry_at) / 60, 72) / 72,
    qty_score  = LEAST(quantity_available, o_need) / o_need;
  UPDATE tmp_match SET score = o_w_dist * dist_score + o_w_exp * exp_score + o_w_qty * qty_score;
END$$

-- Dry run: ranked candidates and how the need would be allocated, nothing is reserved
CREATE PROCEDURE preview_matches(IN p_request_id INT)
BEGIN
  DECLARE v_need, v_rem DECIMAL(10,2);
  DECLARE v_wd, v_we, v_wq DOUBLE;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    DROP TEMPORARY TABLE IF EXISTS tmp_match;
    RESIGNAL;
  END;
  CALL build_match_candidates(p_request_id, FALSE, v_need, v_rem, v_wd, v_we, v_wq);
  SELECT m.item_id, m.item_name, m.donor,
         ROUND(m.dist_km,1) AS dist_km, ROUND(m.hours_left,1) AS hours_left,
         m.quantity_available,
         ROUND(m.dist_score,3) AS dist_score, ROUND(m.exp_score,3) AS exp_score, ROUND(m.qty_score,3) AS qty_score,
         ROUND(m.score,3) AS score,
         LEAST(m.quantity_available,
               GREATEST(0, v_rem - (SUM(m.quantity_available) OVER (ORDER BY m.score DESC, m.expiry_at) - m.quantity_available))) AS allocate_qty,
         v_need AS qty_needed, v_rem AS remaining_need,
         ROUND(v_wd,2) AS w_dist, ROUND(v_we,2) AS w_exp, ROUND(v_wq,2) AS w_qty
    FROM tmp_match m ORDER BY m.score DESC, m.expiry_at;
  DROP TEMPORARY TABLE IF EXISTS tmp_match;
END$$

CREATE PROCEDURE match_request(IN p_request_id INT)
BEGIN
  DECLARE v_status VARCHAR(10);
  DECLARE v_item INT;
  DECLARE v_need, v_remaining, v_avail, v_take DECIMAL(10,2);
  DECLARE v_wd, v_we, v_wq DOUBLE;
  DECLARE done INT DEFAULT 0;
  DECLARE cur CURSOR FOR SELECT item_id, quantity_available FROM tmp_match ORDER BY score DESC, expiry_at;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = 1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    DROP TEMPORARY TABLE IF EXISTS tmp_match;
    RESIGNAL;
  END;

  START TRANSACTION;

  SELECT status INTO v_status FROM food_request WHERE request_id = p_request_id FOR UPDATE;
  IF v_status IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request not found';
  END IF;
  IF v_status <> 'OPEN' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request is not open for matching';
  END IF;

  CALL build_match_candidates(p_request_id, TRUE, v_need, v_remaining, v_wd, v_we, v_wq);

  OPEN cur;
  match_loop: LOOP
    FETCH cur INTO v_item, v_avail;
    IF done = 1 OR v_remaining <= 0 THEN LEAVE match_loop; END IF;
    SET v_take = LEAST(v_avail, v_remaining);
    INSERT INTO reservation (item_id, request_id, quantity, hold_until)
    VALUES (v_item, p_request_id, v_take, NOW() + INTERVAL 2 HOUR);
    SET v_remaining = v_remaining - v_take;
  END LOOP;
  CLOSE cur;

  COMMIT;

  SELECT m.item_id, m.item_name, m.donor,
         ROUND(m.dist_km,1) AS dist_km, ROUND(m.hours_left,1) AS hours_left,
         ROUND(m.score,3) AS score,
         IFNULL(r.quantity,0) AS reserved_qty,
         v_remaining AS still_unmet
    FROM tmp_match m
    LEFT JOIN reservation r ON r.item_id = m.item_id AND r.request_id = p_request_id AND r.status = 'ACTIVE'
   ORDER BY m.score DESC;

  DROP TEMPORARY TABLE IF EXISTS tmp_match;
END$$

-- ===================== WORKFLOW PROCEDURES =====================
CREATE PROCEDURE confirm_reservation(IN p_reservation_id INT)
BEGIN
  UPDATE reservation SET status = 'CONFIRMED' WHERE reservation_id = p_reservation_id AND status = 'ACTIVE';
  IF ROW_COUNT() = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No active reservation with that id';
  END IF;
END$$

CREATE PROCEDURE release_reservation(IN p_reservation_id INT)
BEGIN
  UPDATE reservation SET status = 'RELEASED'
   WHERE reservation_id = p_reservation_id AND status IN ('ACTIVE','CONFIRMED');
  IF ROW_COUNT() = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No open reservation with that id';
  END IF;
END$$

-- p_volunteer_id may be NULL: picks the smallest sufficient vehicle among free volunteers
CREATE PROCEDURE assign_delivery(IN p_reservation_id INT, IN p_volunteer_id INT)
BEGIN
  DECLARE v_qty DECIMAL(8,2);
  DECLARE v_vol INT DEFAULT p_volunteer_id;
  DECLARE v_need_rank INT;
  IF v_vol IS NULL THEN
    SELECT quantity INTO v_qty FROM reservation WHERE reservation_id = p_reservation_id;
    SET v_need_rank = CASE WHEN v_qty > 50 THEN 3 WHEN v_qty > 20 THEN 2 ELSE 1 END;
    SELECT volunteer_id INTO v_vol FROM volunteer
     WHERE available = TRUE
     ORDER BY (FIELD(vehicle,'bike','car','van') >= v_need_rank) DESC, FIELD(vehicle,'bike','car','van')
     LIMIT 1;
    IF v_vol IS NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No volunteer available';
    END IF;
  END IF;
  INSERT INTO delivery (reservation_id, volunteer_id) VALUES (p_reservation_id, v_vol);
  SELECT LAST_INSERT_ID() AS delivery_id, v_vol AS volunteer_id;
END$$

CREATE PROCEDURE update_delivery(IN p_delivery_id INT, IN p_status VARCHAR(10))
BEGIN
  UPDATE delivery SET status = p_status WHERE delivery_id = p_delivery_id;
END$$

-- Cancel a request and free any stock still on hold
CREATE PROCEDURE cancel_request(IN p_request_id INT)
BEGIN
  DECLARE v_status VARCHAR(10);
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  SELECT status INTO v_status FROM food_request WHERE request_id = p_request_id FOR UPDATE;
  IF v_status IS NULL OR v_status NOT IN ('OPEN','MATCHED') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only open or matched requests can be cancelled';
  END IF;
  IF EXISTS (SELECT 1 FROM reservation r
              WHERE r.request_id = p_request_id AND r.status = 'CONFIRMED'
                AND NOT EXISTS (SELECT 1 FROM delivery d WHERE d.reservation_id = r.reservation_id
                                   AND d.status IN ('DELIVERED','FAILED'))) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request has confirmed deliveries in progress';
  END IF;
  UPDATE reservation SET status = 'RELEASED' WHERE request_id = p_request_id AND status = 'ACTIVE';
  UPDATE food_request SET status = 'CANCELLED' WHERE request_id = p_request_id;
  COMMIT;
END$$

-- Register a donor / recipient / volunteer profile together with its login in one transaction
CREATE PROCEDURE register_partner(IN p_role VARCHAR(10), IN p_username VARCHAR(40), IN p_hash VARCHAR(255),
    IN p_name VARCHAR(100), IN p_phone VARCHAR(15), IN p_type VARCHAR(20), IN p_address VARCHAR(200),
    IN p_city VARCHAR(50), IN p_lat DECIMAL(9,6), IN p_lon DECIMAL(9,6), IN p_extra VARCHAR(20))
BEGIN
  DECLARE v_id INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  IF p_role = 'donor' THEN
    INSERT INTO donor (name,type,phone,address,city,latitude,longitude)
    VALUES (p_name, p_type, p_phone, p_address, p_city, p_lat, p_lon);
    SET v_id = LAST_INSERT_ID();
    INSERT INTO app_user (username,password_hash,role,donor_id) VALUES (p_username,p_hash,'donor',v_id);
  ELSEIF p_role = 'recipient' THEN
    INSERT INTO recipient (name,type,phone,address,city,latitude,longitude,capacity_kg)
    VALUES (p_name, p_type, p_phone, p_address, p_city, p_lat, p_lon, p_extra);
    SET v_id = LAST_INSERT_ID();
    INSERT INTO app_user (username,password_hash,role,recipient_id) VALUES (p_username,p_hash,'recipient',v_id);
  ELSEIF p_role = 'volunteer' THEN
    INSERT INTO volunteer (name,phone,vehicle,city) VALUES (p_name, p_phone, p_type, p_city);
    SET v_id = LAST_INSERT_ID();
    INSERT INTO app_user (username,password_hash,role,volunteer_id) VALUES (p_username,p_hash,'volunteer',v_id);
  ELSE
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unknown role';
  END IF;
  CALL notify('admin', NULL, CONCAT('New ', p_role, ' registered: ', p_name), 'info');
  COMMIT;
END$$

-- ===================== MAINTENANCE =====================
CREATE PROCEDURE release_lapsed_holds()
BEGIN
  UPDATE reservation SET status = 'EXPIRED' WHERE status = 'ACTIVE' AND hold_until < NOW();
END$$

-- Move expired stock into waste_record and tell the donors
CREATE PROCEDURE expire_items()
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  UPDATE reservation r JOIN food_item fi ON fi.item_id = r.item_id
     SET r.status = 'RELEASED'
   WHERE r.status = 'ACTIVE' AND fi.expiry_at <= NOW();
  INSERT INTO notification (audience, target_id, message, kind, ref_entity, ref_id)
  SELECT 'donor', donor_id, CONCAT(quantity_available, ' ', unit, ' of ', name, ' expired and was written off as waste'),
         'danger', 'expiry', item_id
    FROM food_item
   WHERE expiry_at <= NOW() AND quantity_available > 0 AND status IN ('AVAILABLE','RESERVED');
  INSERT INTO waste_record (item_id, quantity, reason)
  SELECT item_id, quantity_available, 'expired' FROM food_item
   WHERE expiry_at <= NOW() AND quantity_available > 0 AND status IN ('AVAILABLE','RESERVED');
  UPDATE food_item SET quantity_available = 0, status = 'EXPIRED'
   WHERE expiry_at <= NOW() AND quantity_available > 0 AND status IN ('AVAILABLE','RESERVED');
  COMMIT;
END$$

-- Warn donors once about unclaimed stock that expires within 3 hours
CREATE PROCEDURE raise_expiry_alerts()
BEGIN
  INSERT INTO notification (audience, target_id, message, kind, ref_entity, ref_id)
  SELECT 'donor', fi.donor_id,
         CONCAT(fi.name, ' expires in ', ROUND(TIMESTAMPDIFF(MINUTE, NOW(), fi.expiry_at) / 60, 1), ' h and is still unclaimed'),
         'warning', 'expiry_alert', fi.item_id
    FROM food_item fi
   WHERE fi.status = 'AVAILABLE' AND fi.quantity_available > 0
     AND fi.expiry_at > NOW() AND fi.expiry_at <= NOW() + INTERVAL 3 HOUR
     AND NOT EXISTS (SELECT 1 FROM notification n WHERE n.ref_entity = 'expiry_alert' AND n.ref_id = fi.item_id);
END$$

-- ===================== EVENTS =====================
CREATE EVENT ev_expire_items ON SCHEDULE EVERY 1 HOUR DO CALL expire_items()$$
CREATE EVENT ev_release_lapsed_holds ON SCHEDULE EVERY 5 MINUTE DO CALL release_lapsed_holds()$$
CREATE EVENT ev_raise_expiry_alerts ON SCHEDULE EVERY 30 MINUTE DO CALL raise_expiry_alerts()$$

DELIMITER ;

-- ===================== VIEWS =====================
CREATE OR REPLACE VIEW expiring_soon AS
SELECT fi.item_id, fi.donor_id, fi.name AS item, fc.name AS category, d.name AS donor, d.city,
       fi.quantity_available, fi.unit, fi.expiry_at,
       ROUND(TIMESTAMPDIFF(MINUTE, NOW(), fi.expiry_at) / 60, 1) AS hours_left,
       CASE WHEN fi.expiry_at <= NOW() + INTERVAL 6 HOUR THEN 'RED'
            WHEN fi.expiry_at <= NOW() + INTERVAL 24 HOUR THEN 'AMBER' ELSE 'GREEN' END AS alert
  FROM food_item fi
  JOIN donor d ON d.donor_id = fi.donor_id
  JOIN food_category fc ON fc.category_id = fi.category_id
 WHERE fi.status = 'AVAILABLE' AND fi.quantity_available > 0
   AND fi.expiry_at > NOW() AND fi.expiry_at <= NOW() + INTERVAL 48 HOUR
 ORDER BY fi.expiry_at;

CREATE OR REPLACE VIEW available_stock AS
SELECT fc.name AS category, COUNT(*) AS items, SUM(fi.quantity_available) AS total_available
  FROM food_item fi JOIN food_category fc ON fc.category_id = fi.category_id
 WHERE fi.status = 'AVAILABLE' AND fi.quantity_available > 0 AND fi.expiry_at > NOW()
 GROUP BY fc.name;

CREATE OR REPLACE VIEW open_requests_by_urgency AS
SELECT r.request_id, rc.name AS recipient, fc.name AS category, r.qty_needed, r.urgency, r.needed_by, r.status
  FROM food_request r
  JOIN recipient rc ON rc.recipient_id = r.recipient_id
  JOIN food_category fc ON fc.category_id = r.category_id
 WHERE r.status IN ('OPEN','MATCHED')
 ORDER BY urgency_rank(r.urgency) DESC, r.needed_by;

CREATE OR REPLACE VIEW donor_leaderboard AS
SELECT d.donor_id, d.name, COUNT(DISTINCT fi.item_id) AS listings,
       IFNULL(SUM(fi.quantity_total),0) AS kg_listed,
       IFNULL(SUM(fi.quantity_total - fi.quantity_available),0) AS kg_committed,
       RANK() OVER (ORDER BY IFNULL(SUM(fi.quantity_total),0) DESC) AS donor_rank
  FROM donor d LEFT JOIN food_item fi ON fi.donor_id = d.donor_id
 GROUP BY d.donor_id, d.name;

-- Impact: 1 kg of food is roughly 2 meals and avoids about 2.5 kg CO2e (planning estimates)
CREATE OR REPLACE VIEW impact_summary AS
SELECT x.delivered_kg, x.deliveries, x.recipients_served, w.wasted_kg,
       ROUND(x.delivered_kg * 2)   AS meals_est,
       ROUND(x.delivered_kg * 2.5, 1) AS co2_avoided_kg,
       ROUND(100 * x.delivered_kg / NULLIF(x.delivered_kg + w.wasted_kg, 0), 1) AS rescue_rate_pct
  FROM (SELECT IFNULL(SUM(r.quantity),0) AS delivered_kg, COUNT(*) AS deliveries,
               COUNT(DISTINCT rq.recipient_id) AS recipients_served
          FROM delivery d JOIN reservation r ON r.reservation_id = d.reservation_id
          JOIN food_request rq ON rq.request_id = r.request_id
         WHERE d.status = 'DELIVERED') x
  CROSS JOIN (SELECT IFNULL(SUM(quantity),0) AS wasted_kg FROM waste_record) w;

CREATE OR REPLACE VIEW volunteer_stats AS
SELECT v.volunteer_id, v.name, v.vehicle, v.available,
       COUNT(CASE WHEN d.status = 'DELIVERED' THEN 1 END) AS deliveries_done,
       COUNT(CASE WHEN d.status = 'FAILED' THEN 1 END) AS deliveries_failed,
       IFNULL(SUM(CASE WHEN d.status = 'DELIVERED' THEN r.quantity END),0) AS kg_moved,
       ROUND(AVG(CASE WHEN d.status = 'DELIVERED' THEN TIMESTAMPDIFF(MINUTE, d.pickup_at, d.delivered_at) END),1) AS avg_minutes
  FROM volunteer v
  LEFT JOIN delivery d ON d.volunteer_id = v.volunteer_id
  LEFT JOIN reservation r ON r.reservation_id = d.reservation_id
 GROUP BY v.volunteer_id, v.name, v.vehicle, v.available;

CREATE OR REPLACE VIEW recipient_fulfilment AS
SELECT rc.recipient_id, rc.name, COUNT(rq.request_id) AS requests,
       SUM(rq.status = 'FULFILLED') AS fulfilled,
       SUM(rq.status = 'CANCELLED') AS cancelled,
       ROUND(100 * SUM(rq.status = 'FULFILLED') / NULLIF(COUNT(rq.request_id),0), 1) AS fulfilment_pct
  FROM recipient rc LEFT JOIN food_request rq ON rq.recipient_id = rc.recipient_id
 GROUP BY rc.recipient_id, rc.name;

CREATE OR REPLACE VIEW category_waste AS
WITH listed AS (
  SELECT category_id, SUM(quantity_total) AS total FROM food_item GROUP BY category_id
), wasted AS (
  SELECT fi.category_id, SUM(w.quantity) AS waste
    FROM waste_record w JOIN food_item fi ON fi.item_id = w.item_id GROUP BY fi.category_id
)
SELECT fc.name AS category, l.total AS listed_kg, IFNULL(w.waste,0) AS wasted_kg,
       ROUND(100 * IFNULL(w.waste,0) / l.total, 1) AS waste_pct
  FROM listed l JOIN food_category fc ON fc.category_id = l.category_id
  LEFT JOIN wasted w ON w.category_id = l.category_id;

CREATE OR REPLACE VIEW monthly_activity AS
SELECT m AS month, SUM(delivered_kg) AS delivered_kg, SUM(wasted_kg) AS wasted_kg
  FROM (SELECT DATE_FORMAT(d.delivered_at, '%Y-%m') AS m, r.quantity AS delivered_kg, 0 AS wasted_kg
          FROM delivery d JOIN reservation r ON r.reservation_id = d.reservation_id
         WHERE d.status = 'DELIVERED'
        UNION ALL
        SELECT DATE_FORMAT(recorded_at, '%Y-%m'), 0, quantity FROM waste_record) x
 GROUP BY m;
