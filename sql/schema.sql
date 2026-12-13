-- FoodLoop schema (MySQL 8+)
DROP DATABASE IF EXISTS foodloop;
CREATE DATABASE foodloop CHARACTER SET utf8mb4;
USE foodloop;

CREATE TABLE donor (
  donor_id   INT AUTO_INCREMENT PRIMARY KEY,
  name       VARCHAR(100) NOT NULL,
  type       ENUM('restaurant','supermarket','hotel','other') NOT NULL DEFAULT 'restaurant',
  phone      VARCHAR(15)  NOT NULL UNIQUE,
  address    VARCHAR(200) NOT NULL,
  city       VARCHAR(50)  NOT NULL,
  latitude   DECIMAL(9,6) NOT NULL,
  longitude  DECIMAL(9,6) NOT NULL,
  CHECK (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)
);

CREATE TABLE recipient (
  recipient_id INT AUTO_INCREMENT PRIMARY KEY,
  name         VARCHAR(100) NOT NULL,
  type         ENUM('NGO','shelter','food_bank') NOT NULL DEFAULT 'NGO',
  phone        VARCHAR(15)  NOT NULL UNIQUE,
  address      VARCHAR(200) NOT NULL,
  city         VARCHAR(50)  NOT NULL,
  latitude     DECIMAL(9,6) NOT NULL,
  longitude    DECIMAL(9,6) NOT NULL,
  capacity_kg  DECIMAL(8,2) NOT NULL CHECK (capacity_kg > 0)
);

CREATE TABLE food_category (
  category_id INT AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(50) NOT NULL UNIQUE,
  storage_type ENUM('ambient','chilled','frozen') NOT NULL DEFAULT 'ambient',
  typical_shelf_life_hours INT NOT NULL CHECK (typical_shelf_life_hours > 0)
);

CREATE TABLE food_item (
  item_id            INT AUTO_INCREMENT PRIMARY KEY,
  donor_id           INT NOT NULL,
  category_id        INT NOT NULL,
  name               VARCHAR(100) NOT NULL,
  quantity_total     DECIMAL(8,2) NOT NULL CHECK (quantity_total > 0),
  quantity_available DECIMAL(8,2) NOT NULL DEFAULT 0,
  unit               VARCHAR(10)  NOT NULL DEFAULT 'kg',
  prepared_at        DATETIME NOT NULL,
  expiry_at          DATETIME NOT NULL,
  status ENUM('AVAILABLE','RESERVED','DISTRIBUTED','EXPIRED') NOT NULL DEFAULT 'AVAILABLE',
  FOREIGN KEY (donor_id)    REFERENCES donor(donor_id),
  FOREIGN KEY (category_id) REFERENCES food_category(category_id),
  CHECK (expiry_at > prepared_at),
  CHECK (quantity_available >= 0 AND quantity_available <= quantity_total)
);

CREATE TABLE food_request (
  request_id   INT AUTO_INCREMENT PRIMARY KEY,
  recipient_id INT NOT NULL,
  category_id  INT NOT NULL,
  qty_needed   DECIMAL(8,2) NOT NULL CHECK (qty_needed > 0),
  needed_by    DATETIME NOT NULL,
  urgency      ENUM('LOW','MEDIUM','HIGH','CRITICAL') NOT NULL DEFAULT 'MEDIUM',
  status       ENUM('OPEN','MATCHED','FULFILLED','CANCELLED') NOT NULL DEFAULT 'OPEN',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (recipient_id) REFERENCES recipient(recipient_id),
  FOREIGN KEY (category_id)  REFERENCES food_category(category_id)
);

CREATE TABLE reservation (
  reservation_id INT AUTO_INCREMENT PRIMARY KEY,
  item_id        INT NOT NULL,
  request_id     INT NOT NULL,
  quantity       DECIMAL(8,2) NOT NULL CHECK (quantity > 0),
  reserved_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  hold_until     DATETIME NOT NULL,
  status         ENUM('ACTIVE','CONFIRMED','RELEASED','EXPIRED') NOT NULL DEFAULT 'ACTIVE',
  -- generated column: non-NULL only while the reservation holds stock,
  -- so UNIQUE forbids a duplicate live reservation of one item for one request
  live_key VARCHAR(40) AS (IF(status IN ('ACTIVE','CONFIRMED'), CONCAT(item_id,'-',request_id), NULL)) STORED,
  UNIQUE KEY uq_live_reservation (live_key),
  FOREIGN KEY (item_id)    REFERENCES food_item(item_id),
  FOREIGN KEY (request_id) REFERENCES food_request(request_id)
);

CREATE TABLE volunteer (
  volunteer_id INT AUTO_INCREMENT PRIMARY KEY,
  name      VARCHAR(100) NOT NULL,
  phone     VARCHAR(15)  NOT NULL UNIQUE,
  vehicle   ENUM('bike','car','van') NOT NULL DEFAULT 'bike',
  city      VARCHAR(50)  NOT NULL,
  available BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE delivery (
  delivery_id    INT AUTO_INCREMENT PRIMARY KEY,
  reservation_id INT NOT NULL UNIQUE,
  volunteer_id   INT NOT NULL,
  pickup_at      DATETIME NULL,
  delivered_at   DATETIME NULL,
  status ENUM('ASSIGNED','PICKED_UP','DELIVERED','FAILED') NOT NULL DEFAULT 'ASSIGNED',
  FOREIGN KEY (reservation_id) REFERENCES reservation(reservation_id),
  FOREIGN KEY (volunteer_id)   REFERENCES volunteer(volunteer_id),
  CHECK (delivered_at IS NULL OR pickup_at IS NULL OR delivered_at >= pickup_at)
);

CREATE TABLE waste_record (
  waste_id    INT AUTO_INCREMENT PRIMARY KEY,
  item_id     INT NOT NULL,
  quantity    DECIMAL(8,2) NOT NULL CHECK (quantity > 0),
  reason      VARCHAR(100) NOT NULL DEFAULT 'expired',
  recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (item_id) REFERENCES food_item(item_id)
);

CREATE TABLE audit_log (
  log_id    INT AUTO_INCREMENT PRIMARY KEY,
  entity    VARCHAR(30) NOT NULL,
  entity_id INT NOT NULL,
  action    VARCHAR(100) NOT NULL,
  logged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE notification (
  notification_id INT AUTO_INCREMENT PRIMARY KEY,
  audience   ENUM('donor','recipient','volunteer','admin') NOT NULL,
  target_id  INT NULL,
  message    VARCHAR(255) NOT NULL,
  kind       ENUM('info','success','warning','danger') NOT NULL DEFAULT 'info',
  ref_entity VARCHAR(30) NULL,
  ref_id     INT NULL,
  is_read    BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE app_user (
  user_id       INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(40)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role          ENUM('admin','donor','recipient','volunteer') NOT NULL,
  donor_id      INT NULL,
  recipient_id  INT NULL,
  volunteer_id  INT NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_login    DATETIME NULL,
  FOREIGN KEY (donor_id)     REFERENCES donor(donor_id),
  FOREIGN KEY (recipient_id) REFERENCES recipient(recipient_id),
  FOREIGN KEY (volunteer_id) REFERENCES volunteer(volunteer_id),
  UNIQUE (donor_id), UNIQUE (recipient_id), UNIQUE (volunteer_id),
  -- each non-admin account links to exactly one profile row matching its role
  CHECK ( (role='admin'     AND donor_id IS NULL     AND recipient_id IS NULL     AND volunteer_id IS NULL)
       OR (role='donor'     AND donor_id IS NOT NULL AND recipient_id IS NULL     AND volunteer_id IS NULL)
       OR (role='recipient' AND donor_id IS NULL     AND recipient_id IS NOT NULL AND volunteer_id IS NULL)
       OR (role='volunteer' AND donor_id IS NULL     AND recipient_id IS NULL     AND volunteer_id IS NOT NULL) )
);

CREATE INDEX idx_notification_ref ON notification(ref_entity, ref_id);
CREATE INDEX idx_notification_unread ON notification(is_read, created_at);
CREATE INDEX idx_item_status_expiry ON food_item(status, expiry_at);
CREATE INDEX idx_donor_geo     ON donor(latitude, longitude);
CREATE INDEX idx_recipient_geo ON recipient(latitude, longitude);
CREATE INDEX idx_request_status_urgency ON food_request(status, urgency, needed_by);
