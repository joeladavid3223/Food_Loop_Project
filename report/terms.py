import sys; sys.path.insert(0,"report")
from term import *
sh("./sql/load_all.sh")
term("t_tables","mysql -uroot foodloop",my("SHOW FULL TABLES;")+"\n"+my("DESCRIBE food_item;")+"\n"+my("SELECT table_name, table_rows FROM information_schema.tables WHERE table_schema='foodloop' AND table_type='BASE TABLE' ORDER BY 1;"))
term("t_logic","mysql -uroot foodloop",my("SELECT routine_type, routine_name FROM information_schema.routines WHERE routine_schema='foodloop' ORDER BY routine_type, routine_name;")+"\n"+my("SELECT event_name, interval_value, interval_field, status FROM information_schema.events WHERE event_schema='foodloop';")+"\n"+my("SELECT trigger_name, event_manipulation, action_timing, event_object_table FROM information_schema.triggers WHERE trigger_schema='foodloop' ORDER BY event_object_table, action_timing;"))
import pymysql
def pv():
    c=pymysql.connect(user="root",database="foodloop");cu=c.cursor(pymysql.cursors.DictCursor);cu.execute("CALL preview_matches(1)");rows=cu.fetchall()
    cols=["item_id","item_name","donor","dist_km","hours_left","quantity_available","dist_score","exp_score","qty_score","score","allocate_qty"]
    data=[[str(r[k]) for k in cols] for r in rows];w=[max(len(c),*(len(d[i]) for d in data)) for i,c in enumerate(cols)]
    sep="+"+"+".join("-"*(x+2) for x in w)+"+";f=lambda v:"|"+"|".join(" "+x.ljust(w[i])+" " for i,x in enumerate(v))+"|"
    return "\n".join([sep,f(cols),sep,*[f(d) for d in data],sep])+"\n"
term("t_preview","mysql> CALL preview_matches(1);","mysql> SELECT request_id, recipient_id, category_id, qty_needed, urgency FROM food_request WHERE request_id=1;\n"+my("SELECT request_id, recipient_id, category_id, qty_needed, urgency FROM food_request WHERE request_id=1;")+"\nmysql> CALL preview_matches(1);\n"+pv())
term("t_views","mysql -uroot foodloop","mysql> SELECT * FROM expiring_soon;\n"+my("SELECT * FROM expiring_soon LIMIT 6;")+"\nmysql> SELECT * FROM impact_summary;\n"+my("SELECT * FROM impact_summary;")+"\nmysql> SELECT * FROM open_requests_by_urgency;\n"+my("SELECT * FROM open_requests_by_urgency;"))
rej="""INSERT INTO food_item (donor_id,category_id,name,quantity_total,unit,prepared_at,expiry_at) VALUES (1,1,'Bad',-5,'kg',NOW(),NOW()+INTERVAL 5 HOUR);
INSERT INTO food_item (donor_id,category_id,name,quantity_total,unit,prepared_at,expiry_at) VALUES (1,1,'Old',5,'kg',NOW()-INTERVAL 9 HOUR,NOW()-INTERVAL 1 HOUR);
INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (1,1,9999,NOW()+INTERVAL 1 HOUR);
INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (3,1,5,NOW()+INTERVAL 1 HOUR);
INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency) VALUES (5,1,5000,NOW()+INTERVAL 5 HOUR,'LOW');
INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency) VALUES (1,1,5,NOW()-INTERVAL 1 HOUR,'LOW');
INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (1,1,1,NOW()+INTERVAL 1 HOUR);
INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (1,1,1,NOW()+INTERVAL 1 HOUR);
"""
out=""
for st in rej.strip().split("\n"):
    out+="mysql> "+st.replace(" VALUES","\n        VALUES")+"\n"+(my(st) or "Query OK, 1 row affected (reservation accepted)\n")+"\n"
term("t_reject","Integrity rules enforced by CHECK constraints, triggers and UNIQUE keys",out)
r=sh(".venv/bin/python tests/test_foodloop.py")
term("t_tests","python tests/test_foodloop.py",chr(10).join((l[:158]+"..." if len(l)>161 else l) for l in r.split(chr(10))))
sh("./sql/load_all.sh")
d=sh("mysql -uroot -t --force foodloop < sql/demo_flow.sql")
open(f"{D}/demo_out.txt","w").write(d)
sh("./sql/load_all.sh")
