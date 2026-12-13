USE foodloop;

-- Q1 JOIN: items expiring in the next 24h with donor and category (view)
SELECT * FROM expiring_soon WHERE hours_left <= 24;

-- Q2 GROUP BY + HAVING: categories with more than 50 units currently available
SELECT * FROM available_stock WHERE total_available > 50;

-- Q3 Subquery: donors who have listed more than the average listing quantity
SELECT d.name, SUM(fi.quantity_total) AS kg_listed
  FROM donor d JOIN food_item fi ON fi.donor_id = d.donor_id
 GROUP BY d.donor_id, d.name
HAVING SUM(fi.quantity_total) > (SELECT AVG(quantity_total) FROM food_item);

-- Q4 Window function: rank donors by quantity listed
SELECT * FROM donor_leaderboard ORDER BY donor_rank;

-- Q5 Window function: running total of wasted food
SELECT w.recorded_at, fi.name, w.quantity,
       SUM(w.quantity) OVER (ORDER BY w.waste_id) AS running_waste_kg
  FROM waste_record w JOIN food_item fi ON fi.item_id = w.item_id;

-- Q6 Waste percentage per category (CTE)
WITH listed AS (
  SELECT category_id, SUM(quantity_total) AS total FROM food_item GROUP BY category_id
), wasted AS (
  SELECT fi.category_id, SUM(w.quantity) AS waste
    FROM waste_record w JOIN food_item fi ON fi.item_id = w.item_id GROUP BY fi.category_id
)
SELECT fc.name AS category, l.total AS listed_kg, IFNULL(w.waste,0) AS wasted_kg,
       ROUND(100 * IFNULL(w.waste,0) / l.total, 1) AS waste_pct
  FROM listed l JOIN food_category fc ON fc.category_id = l.category_id
  LEFT JOIN wasted w ON w.category_id = l.category_id
 ORDER BY waste_pct DESC;

-- Q7 Open requests ordered by urgency (view with custom ordering function)
SELECT * FROM open_requests_by_urgency;

-- Q8 Requests still unmet: need minus live reservations (LEFT JOIN + aggregate)
SELECT r.request_id, rc.name, r.qty_needed,
       r.qty_needed - IFNULL(SUM(res.quantity),0) AS still_unmet
  FROM food_request r
  JOIN recipient rc ON rc.recipient_id = r.recipient_id
  LEFT JOIN reservation res ON res.request_id = r.request_id AND res.status IN ('ACTIVE','CONFIRMED')
 WHERE r.status IN ('OPEN','MATCHED')
 GROUP BY r.request_id, rc.name, r.qty_needed;

-- Q9 Nearest donors to each recipient using the Haversine function
SELECT rc.name AS recipient, d.name AS donor,
       ROUND(haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude),1) AS km,
       ROW_NUMBER() OVER (PARTITION BY rc.recipient_id
                          ORDER BY haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude)) AS nearest_rank
  FROM recipient rc CROSS JOIN donor d
 ORDER BY rc.name, nearest_rank;

-- Q10 Volunteer performance: deliveries completed and average delivery time
SELECT v.name, COUNT(d.delivery_id) AS deliveries,
       ROUND(AVG(TIMESTAMPDIFF(MINUTE, d.pickup_at, d.delivered_at)),1) AS avg_minutes
  FROM volunteer v LEFT JOIN delivery d ON d.volunteer_id = v.volunteer_id AND d.status = 'DELIVERED'
 GROUP BY v.volunteer_id, v.name;

-- Q11 Food saved vs wasted overall (conditional aggregation)
SELECT SUM(CASE WHEN d.status = 'DELIVERED' THEN r.quantity END) AS delivered_kg,
       (SELECT IFNULL(SUM(quantity),0) FROM waste_record) AS wasted_kg
  FROM reservation r LEFT JOIN delivery d ON d.reservation_id = r.reservation_id;

-- Q12 Items nobody has requested yet (NOT EXISTS anti-join)
SELECT fi.item_id, fi.name, fi.category_id FROM food_item fi
 WHERE fi.status = 'AVAILABLE'
   AND NOT EXISTS (SELECT 1 FROM food_request r
                    WHERE r.category_id = fi.category_id AND r.status = 'OPEN');

-- Q13 Audit trail for one request
SELECT * FROM audit_log WHERE entity IN ('food_request','reservation') ORDER BY log_id DESC LIMIT 15;

-- Q14 Index effect: compare plans with and without the expiry index
EXPLAIN SELECT * FROM food_item USE INDEX (PRIMARY)
 WHERE status = 'AVAILABLE' AND expiry_at < NOW() + INTERVAL 6 HOUR;
EXPLAIN SELECT * FROM food_item FORCE INDEX (idx_item_status_expiry)
 WHERE status = 'AVAILABLE' AND expiry_at < NOW() + INTERVAL 6 HOUR;
