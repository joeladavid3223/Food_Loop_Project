import sys; sys.path.insert(0,"report")
from term import *
e1="EXPLAIN FORMAT=TRADITIONAL SELECT item_id, name, expiry_at FROM food_item USE INDEX (PRIMARY) WHERE status='AVAILABLE' AND expiry_at < NOW() + INTERVAL 6 HOUR;"
e2="EXPLAIN FORMAT=TRADITIONAL SELECT item_id, name, expiry_at FROM food_item FORCE INDEX (idx_item_status_expiry) WHERE status='AVAILABLE' AND expiry_at < NOW() + INTERVAL 6 HOUR;"
term("t_explain","EXPLAIN: full table scan versus idx_item_status_expiry","mysql> "+e1+"\n"+my(e1)+"\nmysql> "+e2+"\n"+my(e2))
q4="SELECT * FROM donor_leaderboard ORDER BY donor_rank;"
q6="SELECT * FROM category_waste ORDER BY waste_pct DESC;"
q9="""SELECT * FROM (SELECT rc.name AS recipient, d.name AS donor, ROUND(haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude),1) AS km,
 ROW_NUMBER() OVER (PARTITION BY rc.recipient_id ORDER BY haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude)) AS nearest_rank
 FROM recipient rc CROSS JOIN donor d) t WHERE nearest_rank <= 2 ORDER BY recipient, nearest_rank;"""
term("t_queries","Analytical queries: window function, CTE and Haversine ranking","mysql> "+q4+"\n"+my(q4)+"\nmysql> "+q6+"\n"+my(q6)+"\nmysql> SELECT ... ROW_NUMBER() OVER (PARTITION BY recipient ...) -- two nearest donors per recipient\n"+my(q9))
