USE foodloop;

INSERT INTO food_category (name, storage_type, typical_shelf_life_hours) VALUES
('Cooked Meals','chilled',8),('Bakery','ambient',48),('Fruits','ambient',96),
('Vegetables','chilled',120),('Dairy','chilled',72),('Packaged Food','ambient',720);

INSERT INTO donor (name,type,phone,address,city,latitude,longitude) VALUES
('Spice Garden','restaurant','9000000001','MG Road','Bengaluru',12.975600,77.605900),
('FreshMart Koramangala','supermarket','9000000002','80 Feet Rd, Koramangala','Bengaluru',12.935200,77.624500),
('Hotel Grand Orchid','hotel','9000000003','Whitefield Main Rd','Bengaluru',12.969800,77.750000),
('Baker''s Basket','other','9000000004','Indiranagar 100ft Rd','Bengaluru',12.971900,77.641200),
('Green Leaf Veg Hub','supermarket','9000000005','Jayanagar 4th Block','Bengaluru',12.925000,77.583000),
('Tandoor Tales','restaurant','9000000006','HSR Layout Sector 2','Bengaluru',12.911600,77.647400);

INSERT INTO recipient (name,type,phone,address,city,latitude,longitude,capacity_kg) VALUES
('Asha Kiran Shelter','shelter','8000000001','Shivajinagar','Bengaluru',12.985700,77.605700,150),
('Hope Foundation','NGO','8000000002','BTM Layout','Bengaluru',12.916600,77.610100,200),
('City Food Bank','food_bank','8000000003','Malleshwaram','Bengaluru',13.003500,77.564400,500),
('Seva Trust Kitchen','NGO','8000000004','Marathahalli','Bengaluru',12.956900,77.701100,120),
('Sunrise Orphanage','shelter','8000000005','Electronic City','Bengaluru',12.845200,77.660300,80);

INSERT INTO volunteer (name,phone,vehicle,city,available) VALUES
('Rahul S','7000000001','bike','Bengaluru',TRUE),
('Priya N','7000000002','car','Bengaluru',TRUE),
('Imran K','7000000003','van','Bengaluru',TRUE),
('Divya R','7000000004','bike','Bengaluru',FALSE);

-- Food items: mix of fresh, near-expiry and already expired
INSERT INTO food_item (donor_id,category_id,name,quantity_total,quantity_available,unit,prepared_at,expiry_at,status) VALUES
(1,1,'Veg Biryani',40,40,'kg',NOW()-INTERVAL 2 HOUR,NOW()+INTERVAL 6 HOUR,'AVAILABLE'),
(1,1,'Dal Rice',30,30,'kg',NOW()-INTERVAL 3 HOUR,NOW()+INTERVAL 4 HOUR,'AVAILABLE'),
(2,3,'Bananas',60,60,'kg',NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 2 DAY,'AVAILABLE'),
(2,5,'Milk Packets',100,100,'l',NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 20 HOUR,'AVAILABLE'),
(2,6,'Biscuit Cartons',80,80,'kg',NOW()-INTERVAL 30 DAY,NOW()+INTERVAL 60 DAY,'AVAILABLE'),
(3,1,'Buffet Leftovers',70,70,'kg',NOW()-INTERVAL 1 HOUR,NOW()+INTERVAL 7 HOUR,'AVAILABLE'),
(4,2,'Bread Loaves',25,25,'kg',NOW()-INTERVAL 10 HOUR,NOW()+INTERVAL 30 HOUR,'AVAILABLE'),
(4,2,'Buns',15,15,'kg',NOW()-INTERVAL 20 HOUR,NOW()+INTERVAL 5 HOUR,'AVAILABLE'),
(5,4,'Tomatoes',50,50,'kg',NOW()-INTERVAL 2 DAY,NOW()+INTERVAL 2 DAY,'AVAILABLE'),
(5,4,'Spinach',20,20,'kg',NOW()-INTERVAL 1 DAY,NOW()+INTERVAL 10 HOUR,'AVAILABLE'),
(6,1,'Chapati Curry',35,35,'kg',NOW()-INTERVAL 1 HOUR,NOW()+INTERVAL 5 HOUR,'AVAILABLE'),
(6,1,'Yesterday Pulao',20,20,'kg',NOW()-INTERVAL 20 HOUR,NOW()-INTERVAL 5 HOUR,'AVAILABLE'),
(5,3,'Overripe Mangoes',30,30,'kg',NOW()-INTERVAL 5 DAY,NOW()-INTERVAL 1 DAY,'AVAILABLE'),
(2,5,'Curd Tubs',40,40,'kg',NOW()-INTERVAL 4 DAY,NOW()-INTERVAL 2 HOUR,'AVAILABLE');

INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency,status) VALUES
(1,1,50,NOW()+INTERVAL 3 HOUR,'CRITICAL','OPEN'),
(2,3,40,NOW()+INTERVAL 1 DAY,'MEDIUM','OPEN'),
(3,6,60,NOW()+INTERVAL 5 DAY,'LOW','OPEN'),
(4,2,30,NOW()+INTERVAL 6 HOUR,'HIGH','OPEN'),
(5,5,60,NOW()+INTERVAL 10 HOUR,'HIGH','OPEN'),
(1,4,30,NOW()+INTERVAL 1 DAY,'MEDIUM','OPEN');

-- ===== Historical activity (previous months) so analytics charts have trends =====
INSERT INTO food_item (donor_id,category_id,name,quantity_total,quantity_available,unit,prepared_at,expiry_at,status) VALUES
(1,1,'Wedding Buffet Surplus',60,0,'kg',NOW()-INTERVAL 150 DAY,NOW()-INTERVAL 149 DAY,'DISTRIBUTED'),
(2,3,'Apples',80,0,'kg',NOW()-INTERVAL 125 DAY,NOW()-INTERVAL 118 DAY,'DISTRIBUTED'),
(4,2,'Sandwich Loaves',30,0,'kg',NOW()-INTERVAL 95 DAY,NOW()-INTERVAL 93 DAY,'DISTRIBUTED'),
(3,1,'Conference Lunch',90,0,'kg',NOW()-INTERVAL 65 DAY,NOW()-INTERVAL 64 DAY,'DISTRIBUTED'),
(5,4,'Carrots',70,0,'kg',NOW()-INTERVAL 35 DAY,NOW()-INTERVAL 28 DAY,'DISTRIBUTED'),
(6,1,'Festival Meals',55,0,'kg',NOW()-INTERVAL 12 DAY,NOW()-INTERVAL 11 DAY,'DISTRIBUTED'),
(2,5,'Yogurt Cups',45,0,'kg',NOW()-INTERVAL 100 DAY,NOW()-INTERVAL 97 DAY,'EXPIRED'),
(5,3,'Guavas',40,0,'kg',NOW()-INTERVAL 70 DAY,NOW()-INTERVAL 66 DAY,'EXPIRED'),
(1,1,'Banquet Rice',35,0,'kg',NOW()-INTERVAL 40 DAY,NOW()-INTERVAL 39 DAY,'EXPIRED'),
(4,2,'Croissants',20,0,'kg',NOW()-INTERVAL 8 DAY,NOW()-INTERVAL 6 DAY,'EXPIRED');
-- items 15..24
INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency,status,created_at) VALUES
(1,1,60,NOW()-INTERVAL 149 DAY,'HIGH','FULFILLED',NOW()-INTERVAL 150 DAY),
(2,3,80,NOW()-INTERVAL 120 DAY,'MEDIUM','FULFILLED',NOW()-INTERVAL 125 DAY),
(4,2,30,NOW()-INTERVAL 94 DAY,'LOW','FULFILLED',NOW()-INTERVAL 95 DAY),
(3,1,90,NOW()-INTERVAL 64 DAY,'CRITICAL','FULFILLED',NOW()-INTERVAL 65 DAY),
(2,4,70,NOW()-INTERVAL 30 DAY,'MEDIUM','FULFILLED',NOW()-INTERVAL 35 DAY),
(5,1,55,NOW()-INTERVAL 11 DAY,'HIGH','FULFILLED',NOW()-INTERVAL 12 DAY);
-- requests 7..12
INSERT INTO reservation (item_id,request_id,quantity,reserved_at,hold_until,status) VALUES
(15,7,60,NOW()-INTERVAL 150 DAY,NOW()-INTERVAL 149 DAY,'CONFIRMED'),
(16,8,80,NOW()-INTERVAL 125 DAY,NOW()-INTERVAL 124 DAY,'CONFIRMED'),
(17,9,30,NOW()-INTERVAL 95 DAY,NOW()-INTERVAL 94 DAY,'CONFIRMED'),
(18,10,90,NOW()-INTERVAL 65 DAY,NOW()-INTERVAL 64 DAY,'CONFIRMED'),
(19,11,70,NOW()-INTERVAL 35 DAY,NOW()-INTERVAL 34 DAY,'CONFIRMED'),
(20,12,55,NOW()-INTERVAL 12 DAY,NOW()-INTERVAL 11 DAY,'CONFIRMED');
INSERT INTO delivery (reservation_id,volunteer_id,pickup_at,delivered_at,status) VALUES
((SELECT reservation_id FROM reservation WHERE item_id=15),3,NOW()-INTERVAL 150 DAY,NOW()-INTERVAL 150 DAY+INTERVAL 52 MINUTE,'DELIVERED'),
((SELECT reservation_id FROM reservation WHERE item_id=16),2,NOW()-INTERVAL 125 DAY,NOW()-INTERVAL 125 DAY+INTERVAL 40 MINUTE,'DELIVERED'),
((SELECT reservation_id FROM reservation WHERE item_id=17),1,NOW()-INTERVAL 95 DAY,NOW()-INTERVAL 95 DAY+INTERVAL 25 MINUTE,'DELIVERED'),
((SELECT reservation_id FROM reservation WHERE item_id=18),3,NOW()-INTERVAL 65 DAY,NOW()-INTERVAL 65 DAY+INTERVAL 65 MINUTE,'DELIVERED'),
((SELECT reservation_id FROM reservation WHERE item_id=19),2,NOW()-INTERVAL 35 DAY,NOW()-INTERVAL 35 DAY+INTERVAL 38 MINUTE,'DELIVERED'),
((SELECT reservation_id FROM reservation WHERE item_id=20),1,NOW()-INTERVAL 12 DAY,NOW()-INTERVAL 12 DAY+INTERVAL 30 MINUTE,'DELIVERED');
INSERT INTO waste_record (item_id,quantity,reason,recorded_at) VALUES
(21,45,'expired',NOW()-INTERVAL 97 DAY),(22,40,'expired',NOW()-INTERVAL 66 DAY),
(23,35,'expired',NOW()-INTERVAL 39 DAY),(24,20,'expired',NOW()-INTERVAL 6 DAY);
