SELECT * FROM (SELECT rc.name AS recipient, d.name AS donor, ROUND(haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude),1) AS km,
 ROW_NUMBER() OVER (PARTITION BY rc.recipient_id ORDER BY haversine_km(rc.latitude, rc.longitude, d.latitude, d.longitude)) AS nearest_rank
 FROM recipient rc CROSS JOIN donor d) t WHERE nearest_rank <= 2 ORDER BY recipient, nearest_rank;