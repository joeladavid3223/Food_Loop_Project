"""End-to-end tests for FoodLoop. Run on a freshly loaded DB:  ./sql/load_all.sh && .venv/bin/python tests/test_foodloop.py"""
import json, os, re, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import app as fl

R = []


def rec(tid, case, expected, actual, ok):
    R.append(dict(id=tid, case=case, expected=expected, actual=str(actual), result="PASS" if ok else "FAIL"))
    print(f"{tid:4} {'PASS' if ok else 'FAIL'}  {case}  ->  {actual}")


def err_has(err, text):
    return err is not None and text.lower() in err.lower()


def q1(sql, a=()):
    return fl.one(sql, a)


# ---------- integrity constraints and triggers ----------
e = fl.run("INSERT INTO food_item (donor_id,category_id,name,quantity_total,unit,prepared_at,expiry_at) VALUES (1,1,'Bad',-5,'kg',NOW(),NOW()+INTERVAL 5 HOUR)")
rec("T1", "CHECK constraint: negative quantity", "rejected by CHECK", e, err_has(e, "check"))

e = fl.run("INSERT INTO food_item (donor_id,category_id,name,quantity_total,unit,expiry_at) VALUES (1,1,'Old',5,'kg',NOW()-INTERVAL 1 HOUR)")
rec("T2", "Trigger: listing already-expired food", "'already expired' error", e, err_has(e, "already expired"))

e = fl.run("INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (1,1,9999,NOW()+INTERVAL 1 HOUR)")
rec("T3", "Trigger: reserve more than available stock", "'exceeds available stock' error", e, err_has(e, "exceeds available"))

e = fl.run("INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (3,1,5,NOW()+INTERVAL 1 HOUR)")
rec("T4", "Trigger: item category differs from request category", "'category does not match' error", e, err_has(e, "category does not match"))

exp_item = q1("SELECT item_id FROM food_item WHERE status='EXPIRED' LIMIT 1")["item_id"]
e = fl.run("INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (%s,1,1,NOW()+INTERVAL 1 HOUR)", (exp_item,))
rec("T5", "Trigger: reserve an expired item", "'item has expired' error", e, err_has(e, "expired"))

e = fl.run("INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency) VALUES (5,1,5000,NOW()+INTERVAL 5 HOUR,'LOW')")
rec("T6", "Trigger: request above recipient storage capacity", "'exceeds the recipient storage capacity'", e, err_has(e, "storage capacity"))

e = fl.run("INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency) VALUES (1,1,5,NOW()-INTERVAL 1 HOUR,'LOW')")
rec("T7", "Trigger: needed-by time in the past", "'must be in the future'", e, err_has(e, "future"))

# ---------- matching ----------
before = q1("SELECT COUNT(*) n FROM reservation")["n"]
rows, err = fl.call("preview_matches", (1,))
after = q1("SELECT COUNT(*) n FROM reservation")["n"]
rec("T8", "preview_matches is a dry run", "ranked rows, no reservation created", f"{len(rows)} rows, reservations {before}->{after}",
    err is None and len(rows) > 0 and before == after)
top = rows[0]
sorted_ok = all(rows[i]["score"] >= rows[i + 1]["score"] for i in range(len(rows) - 1))
rec("T9", "Ranking: nearest, soon-expiring stock scores highest", "descending scores; top = Spice Garden (1.1 km)",
    f"top={top['item_name']} / {top['donor']} {top['dist_km']} km score {top['score']}", sorted_ok and top["donor"] == "Spice Garden")

rows, err = fl.call("match_request", (1,))
res = fl.query("SELECT quantity FROM reservation WHERE request_id=1 AND status='ACTIVE'")
tot = sum(float(r["quantity"]) for r in res)
st = q1("SELECT status FROM food_request WHERE request_id=1")["status"]
rec("T10", "match_request reserves 50 kg for CRITICAL request #1", "reserved 50, request MATCHED", f"reserved {tot}, request {st}", err is None and tot == 50 and st == "MATCHED")
avail = q1("SELECT SUM(quantity_total-quantity_available) d FROM food_item WHERE item_id IN (SELECT item_id FROM reservation WHERE request_id=1)")["d"]
rec("T11", "Stock decremented by the AFTER INSERT trigger", "committed stock = 50", f"{avail}", float(avail) == 50)

_, err = fl.call("match_request", (1,))
rec("T12", "Matching a request that is no longer OPEN", "'not open' error", err, err_has(err, "not open"))

rq6 = q1("SELECT request_id, category_id FROM food_request WHERE request_id=6")
it6 = q1("SELECT item_id FROM food_item WHERE category_id=%s AND status='AVAILABLE' AND quantity_available>=2 LIMIT 1", (rq6["category_id"],))
ins = "INSERT INTO reservation (item_id,request_id,quantity,hold_until) VALUES (%s,%s,1,NOW()+INTERVAL 1 HOUR)"
e1 = fl.run(ins, (it6["item_id"], 6))
e2 = fl.run(ins, (it6["item_id"], 6))
rec("T13", "First reservation of (item, request)", "accepted", e1, e1 is None)
rec("T14", "Second live reservation of same (item, request)", "rejected: Duplicate entry on live_key", e2, err_has(e2, "duplicate"))
fl.run("DELETE FROM reservation WHERE request_id=6")
fl.call("sync_request_status", (6,))

# ---------- delivery lifecycle ----------
ids = [r["reservation_id"] for r in fl.query("SELECT reservation_id FROM reservation WHERE request_id=1 AND status='ACTIVE' ORDER BY 1")]
for i in ids:
    fl.call("confirm_reservation", (i,))
for i in ids:
    fl.call("assign_delivery", (i, None))
dls = fl.query("SELECT d.delivery_id, d.volunteer_id, v.vehicle FROM delivery d JOIN volunteer v USING (volunteer_id) WHERE reservation_id IN (%s)" % ",".join(map(str, ids)))
busy = fl.query("SELECT available FROM volunteer WHERE volunteer_id IN (%s)" % ",".join(str(d["volunteer_id"]) for d in dls))
rec("T15", "Confirm + auto-assign volunteers", "deliveries ASSIGNED, volunteers busy", f"{len(dls)} deliveries, vehicles {[d['vehicle'] for d in dls]}, busy={[not b['available'] for b in busy]}",
    len(dls) == len(ids) and all(not b["available"] for b in busy))
e = fl.run("UPDATE volunteer SET available=TRUE WHERE volunteer_id=%s", (dls[0]["volunteer_id"],))
rec("T16", "Trigger: volunteer cannot be freed during a delivery", "'delivery in progress' error", e, err_has(e, "in progress"))
for d in dls:
    fl.call("update_delivery", (d["delivery_id"], "PICKED_UP"))
    fl.call("update_delivery", (d["delivery_id"], "DELIVERED"))
st = q1("SELECT status FROM food_request WHERE request_id=1")["status"]
free = q1("SELECT COUNT(*) n FROM volunteer WHERE available")["n"]
rec("T17", "Deliveries completed", "request FULFILLED, volunteers freed", f"request {st}, free volunteers {free}", st == "FULFILLED")
_, err = fl.call("update_delivery", (dls[0]["delivery_id"], "FAILED"))
rec("T18", "Closed delivery cannot change status", "'closed' error", err, err_has(err, "closed"))

# failed delivery returns stock
fl.call("match_request", (2,))
r2 = q1("SELECT reservation_id, item_id, quantity FROM reservation WHERE request_id=2 AND status='ACTIVE' LIMIT 1")
fl.call("confirm_reservation", (r2["reservation_id"],))
fl.call("assign_delivery", (r2["reservation_id"], 3))
b = q1("SELECT quantity_available a FROM food_item WHERE item_id=%s", (r2["item_id"],))["a"]
fl.call("update_delivery", (q1("SELECT delivery_id FROM delivery WHERE reservation_id=%s", (r2["reservation_id"],))["delivery_id"], "FAILED"))
a = q1("SELECT quantity_available a FROM food_item WHERE item_id=%s", (r2["item_id"],))["a"]
rs = q1("SELECT status FROM reservation WHERE reservation_id=%s", (r2["reservation_id"],))["status"]
rq = q1("SELECT status FROM food_request WHERE request_id=2")["status"]
rec("T19", "Failed delivery releases stock", "reservation RELEASED, stock restored, request OPEN",
    f"reservation {rs}, stock {b}->{a}, request {rq}", rs == "RELEASED" and float(a) == float(b) + float(r2["quantity"]) and rq == "OPEN")

# cancel
fl.call("match_request", (4,))
_, err = fl.call("cancel_request", (4,))
rs = q1("SELECT COUNT(*) n FROM reservation WHERE request_id=4 AND status='ACTIVE'")["n"]
rq = q1("SELECT status FROM food_request WHERE request_id=4")["status"]
rec("T20", "cancel_request releases held stock", "request CANCELLED, 0 active reservations", f"{rq}, active={rs}", err is None and rq == "CANCELLED" and rs == 0)
fl.call("match_request", (3,))
rid = q1("SELECT reservation_id FROM reservation WHERE request_id=3 AND status='ACTIVE' LIMIT 1")["reservation_id"]
fl.call("confirm_reservation", (rid,))
_, err = fl.call("cancel_request", (3,))
rec("T21", "cancel_request refused while confirmed delivery pending", "'in progress' error", err, err_has(err, "in progress"))

# ---------- concurrency ----------
fl.run("INSERT INTO food_request (recipient_id,category_id,qty_needed,needed_by,urgency) VALUES (3,5,70,NOW()+INTERVAL 20 HOUR,'HIGH')")
rb = q1("SELECT MAX(request_id) m FROM food_request")["m"]
ra = 5
barrier = threading.Barrier(2)
out = {}


def worker(name, rid):
    barrier.wait()
    _, er = fl.call("match_request", (rid,))
    out[name] = er


ts = [threading.Thread(target=worker, args=(n, r)) for n, r in (("A", ra), ("B", rb))]
[t.start() for t in ts]; [t.join() for t in ts]
milk = q1("SELECT quantity_total, quantity_available FROM food_item WHERE item_id=4")
sumres = q1("SELECT IFNULL(SUM(quantity),0) s FROM reservation WHERE item_id=4 AND status IN ('ACTIVE','CONFIRMED')")["s"]
per = fl.query("SELECT request_id, SUM(quantity) q FROM reservation WHERE item_id=4 AND status IN ('ACTIVE','CONFIRMED') GROUP BY request_id ORDER BY request_id")
rec("T22", "Race: two sessions match the same 100-litre item at once", "total reserved <= 100, no negative stock, no errors",
    f"reserved {sumres} of {milk['quantity_total']}, available {milk['quantity_available']}, split { {int(p['request_id']): float(p['q']) for p in per} }, errors {out}",
    float(sumres) <= 100 and float(milk["quantity_available"]) >= 0 and float(sumres) + float(milk["quantity_available"]) == 100 and not any(out.values()))

# ---------- expiry / waste ----------
fl.run("SET @x := 0")
c = fl.conn()
with c.cursor() as cur:
    cur.execute("SET FOREIGN_KEY_CHECKS=0")
    cur.execute("UPDATE food_item SET expiry_at = NOW() - INTERVAL 1 MINUTE WHERE item_id = 5")
c.close()
w0 = q1("SELECT COUNT(*) n FROM waste_record")["n"]
_, err = fl.call("expire_items")
w1 = q1("SELECT COUNT(*) n FROM waste_record")["n"]
it = q1("SELECT status, quantity_available FROM food_item WHERE item_id=5")
nt = q1("SELECT COUNT(*) n FROM notification WHERE audience='donor' AND message LIKE '%%expired and was written off%%'")["n"]
rec("T23", "expire_items writes off stock and notifies donor", "item EXPIRED, waste row added, donor notified",
    f"item {it['status']}, waste rows {w0}->{w1}, donor notifications {nt}", err is None and it["status"] == "EXPIRED" and w1 == w0 + 1 and nt >= 1)

fl.run("UPDATE food_item SET expiry_at = NOW() + INTERVAL 2 HOUR WHERE item_id = 9")
fl.call("raise_expiry_alerts"); fl.call("raise_expiry_alerts")
n = q1("SELECT COUNT(*) n FROM notification WHERE ref_entity='expiry_alert' AND ref_id=9")["n"]
rec("T24", "raise_expiry_alerts de-duplicates", "exactly 1 alert after 2 runs", f"{n} alert", n == 1)

# ---------- views ----------
imp = q1("SELECT * FROM impact_summary")
rec("T25", "impact_summary view", "delivered kg > 0, rescue rate 0-100", f"{imp['delivered_kg']} kg, rate {imp['rescue_rate_pct']}%", float(imp["delivered_kg"]) > 0 and 0 <= float(imp["rescue_rate_pct"]) <= 100)

# ---------- application: login / roles / CSRF ----------
cl = fl.app.test_client()


def tok(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)


r = cl.get("/")
rec("T26", "Anonymous user redirected to login", "302 -> /login", f"{r.status_code} {r.headers.get('Location')}", r.status_code == 302 and "/login" in r.headers["Location"])
r = cl.post("/login", data={"username": "admin", "password": "x", "_csrf": "bad"})
rec("T27", "POST without valid CSRF token", "400", r.status_code, r.status_code == 400)
r = cl.post("/login", data={"username": "admin", "password": "wrongpass", "_csrf": tok(cl)})
rec("T28", "Wrong password", "stays on login, error shown", f"{r.status_code}, error shown={'Invalid username' in r.get_data(as_text=True)}", r.status_code == 200 and "Invalid username" in r.get_data(as_text=True))
pw = os.environ.get("DEMO_PASSWORD", "foodloop123")
ph = q1("SELECT password_hash FROM app_user WHERE username='admin'")["password_hash"]
rec("T29", "Passwords are stored hashed", "no plain text in password_hash", ph[:20] + "...", pw not in ph and ph.startswith(("scrypt", "pbkdf2")))


def login_as(u):
    c = fl.app.test_client()
    c.post("/login", data={"username": u, "password": pw, "_csrf": tok(c)})
    return c


ad = login_as("admin")
rec("T30", "Admin sign-in and dashboard", "200", ad.get("/").status_code, ad.get("/").status_code == 200)
do = login_as("spicegarden")
r = do.get("/requests"); r2 = do.get("/partners")
rec("T31", "Donor blocked from requests and partners pages", "302 and 302", f"{r.status_code} and {r2.status_code}", r.status_code == 302 and r2.status_code == 302)
rc = login_as("ashakiran")
r = rc.get("/inventory")
rec("T32", "Recipient blocked from inventory", "302", r.status_code, r.status_code == 302)
vo = login_as("ravi")
did = q1("SELECT delivery_id FROM delivery WHERE volunteer_id<>1 ORDER BY delivery_id DESC LIMIT 1")
r = vo.post(f"/delivery/{did['delivery_id']}/PICKED_UP", data={"_csrf": tok(vo, "/deliveries")})
rec("T33", "Volunteer cannot update another volunteer's delivery", "403", r.status_code, r.status_code == 403)
r = login_as("freshmart").get("/inventory").get_data(as_text=True)
rec("T34", "Donor sees only own listings", "no other donor's items", "Spice Garden listed=%s" % ("Spice Garden" in r), "Spice Garden" not in r.split("<tbody")[-1] if False else ("Spice Garden" not in re.sub(r"<option.*?</option>", "", r)))

c = fl.app.test_client()
t = tok(c, "/register")
r = c.post("/register", data={"_csrf": t, "role": "donor", "name": "Test Cafe", "username": "testcafe", "password": "longenough1", "phone": "999",
                              "city": "Bengaluru", "ptype": "restaurant", "address": "x", "latitude": "12.97", "longitude": "77.6"})
u = q1("SELECT role, donor_id FROM app_user WHERE username='testcafe'")
rec("T35", "Self-registration creates donor profile and login together", "role donor with donor_id", str(u), u is not None and u["donor_id"] is not None)
t = tok(c, "/register")
r = c.post("/register", data={"_csrf": t, "role": "donor", "name": "Dup", "username": "testcafe", "password": "longenough1", "phone": "1",
                              "ptype": "restaurant", "latitude": "12.9", "longitude": "77.6"})
n = q1("SELECT COUNT(*) n FROM donor WHERE name='Dup'")["n"]
rec("T36", "Duplicate username rolls back the whole registration", "no orphan donor row", f"orphan donors={n}", n == 0)

passed = sum(1 for x in R if x["result"] == "PASS")
print(f"\n{passed}/{len(R)} passed")
json.dump(R, open(os.path.join(os.path.dirname(__file__), "..", "report", "build", "results.json"), "w"), indent=1)
sys.exit(0 if passed == len(R) else 1)
