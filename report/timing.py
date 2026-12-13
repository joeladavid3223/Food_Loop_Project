import time, pymysql, json, subprocess
c=pymysql.connect(user="root",database="foodloop",autocommit=True); cu=c.cursor()
def t(f,n=50):
    s=time.perf_counter()
    for _ in range(n): f()
    return round((time.perf_counter()-s)/n*1000,2)
r={}
r["preview_matches"]=t(lambda:(cu.execute("CALL preview_matches(1)"),cu.fetchall(),[cu.nextset() for _ in range(2)]))
r["haversine_km"]=t(lambda:(cu.execute("SELECT haversine_km(12.97,77.59,12.93,77.62)"),cu.fetchall()),200)
r["expiring_soon"]=t(lambda:(cu.execute("SELECT * FROM expiring_soon"),cu.fetchall()),100)
r["impact_summary"]=t(lambda:(cu.execute("SELECT * FROM impact_summary"),cu.fetchall()),100)
import time as _t
tot=0
for _ in range(15):
    s0=_t.perf_counter(); cu.execute("CALL match_request(1)")
    while cu.nextset(): pass
    tot+=_t.perf_counter()-s0
    cu.execute("SELECT reservation_id FROM reservation WHERE request_id=1 AND status='ACTIVE'"); ids=[x[0] for x in cu.fetchall()]
    for i in ids:
        cu.execute("CALL release_reservation(%s)",(i,))
        while cu.nextset(): pass
r["match_request"]=round(tot/15*1000,2)
print(r); json.dump(r,open("report/build/timing.json","w"))
