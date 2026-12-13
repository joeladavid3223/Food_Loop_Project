import os
import secrets
from decimal import Decimal
from functools import wraps

import pymysql
from pymysql.cursors import DictCursor
from flask import (Flask, render_template, request, redirect, url_for, flash,
                   session, jsonify, abort, g)
from flask.json.provider import DefaultJSONProvider
from werkzeug.security import generate_password_hash, check_password_hash


class Provider(DefaultJSONProvider):
    @staticmethod
    def default(o):
        if isinstance(o, Decimal):
            return float(o)
        return DefaultJSONProvider.default(o)


app = Flask(__name__)
app.json = Provider(app)
app.secret_key = os.environ.get("SECRET_KEY", "foodloop-dev-secret")

DB = dict(
    host=os.environ.get("DB_HOST", "127.0.0.1"),
    user=os.environ.get("DB_USER", "root"),
    password=os.environ.get("DB_PASSWORD", ""),
    database="foodloop",
    cursorclass=DictCursor,
    autocommit=True,
)


def conn():
    return pymysql.connect(**DB)


def query(sql, args=None):
    c = conn()
    try:
        with c.cursor() as cur:
            cur.execute(sql, args or ())
            return cur.fetchall()
    finally:
        c.close()


def one(sql, args=None):
    rows = query(sql, args)
    return rows[0] if rows else None


def call(proc, args=()):
    """Call a stored procedure; return (rows, error). Triggers raise readable messages."""
    c = conn()
    try:
        with c.cursor() as cur:
            cur.callproc(proc, args)
            rows = cur.fetchall()
            while cur.nextset():
                pass
            return rows, None
    except pymysql.MySQLError as e:
        return [], e.args[-1] if e.args else str(e)
    finally:
        c.close()


def run(sql, args=()):
    c = conn()
    try:
        with c.cursor() as cur:
            cur.execute(sql, args)
        return None
    except pymysql.MySQLError as e:
        return e.args[-1] if e.args else str(e)
    finally:
        c.close()


def done(err, ok_msg):
    flash(err if err else ok_msg, "danger" if err else "success")
    return err is None


def dt(v):
    return v.replace("T", " ") if v else v


# ---------------------------------------------------------------- auth
def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    if "user" not in g:
        g.user = one("SELECT user_id, username, role, donor_id, recipient_id, volunteer_id "
                     "FROM app_user WHERE user_id=%s", (uid,))
    return g.user


def login_required(roles=None):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **k):
            u = current_user()
            if not u:
                return redirect(url_for("login", next=request.path))
            if roles and u["role"] not in roles:
                flash("Your role does not have access to that page.", "warning")
                return redirect(url_for("dashboard"))
            return f(*a, **k)
        return wrapper
    return deco


def profile_id(u):
    return {"donor": u["donor_id"], "recipient": u["recipient_id"], "volunteer": u["volunteer_id"]}.get(u["role"])


@app.before_request
def csrf_guard():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("_csrf") != session["csrf"]:
        abort(400, "Invalid or missing CSRF token")


@app.context_processor
def inject():
    u = current_user()
    unread = 0
    if u:
        unread = one(*notif_scope(u, "SELECT COUNT(*) n FROM notification WHERE is_read=FALSE AND "))["n"]
    return dict(me=u, unread=unread, csrf=session.get("csrf"))


def notif_scope(u, prefix):
    if u["role"] == "admin":
        return prefix + "audience='admin'", ()
    return prefix + "audience=%s AND target_id=%s", (u["role"], profile_id(u))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = one("SELECT * FROM app_user WHERE username=%s", (request.form["username"].strip(),))
        if u and check_password_hash(u["password_hash"], request.form["password"]):
            session.clear()
            session["uid"] = u["user_id"]
            session["csrf"] = secrets.token_hex(16)
            run("UPDATE app_user SET last_login=NOW() WHERE user_id=%s", (u["user_id"],))
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        role = f["role"]
        if role not in ("donor", "recipient", "volunteer"):
            abort(400)
        if len(f["password"]) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return render_template("register.html", form=f)
        extra = f.get("capacity_kg") or "0"
        ptype = f.get("vehicle") if role == "volunteer" else f.get("ptype")
        lat = f.get("latitude") or None
        lon = f.get("longitude") or None
        if role != "volunteer" and (lat is None or lon is None):
            flash("Latitude and longitude are required.", "danger")
            return render_template("register.html", form=f)
        _, err = call("register_partner", (role, f["username"].strip(), generate_password_hash(f["password"]),
                                           f["name"].strip(), f.get("phone"), ptype, f.get("address") or "",
                                           f.get("city") or "Bengaluru", lat, lon, extra))
        if err:
            if "Duplicate entry" in err and "username" in err:
                err = "That username is already taken."
            flash(err, "danger")
            return render_template("register.html", form=f)
        flash("Account created. Please sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form={})


# ---------------------------------------------------------------- dashboard
@app.route("/")
@login_required()
def dashboard():
    u = current_user()
    donor_filter = ("AND donor_id=%s", (u["donor_id"],)) if u["role"] == "donor" else ("", ())
    kpi = one("""SELECT
        (SELECT COUNT(*) FROM food_request WHERE status IN ('OPEN','MATCHED')) AS open_requests,
        (SELECT IFNULL(SUM(quantity_available),0) FROM food_item WHERE status='AVAILABLE' AND expiry_at>NOW()) AS stock_kg,
        (SELECT COUNT(*) FROM expiring_soon WHERE alert='RED') AS red_alerts,
        (SELECT COUNT(*) FROM delivery WHERE status IN ('ASSIGNED','PICKED_UP')) AS in_transit,
        (SELECT COUNT(*) FROM volunteer WHERE available) AS free_volunteers""")
    impact = one("SELECT * FROM impact_summary")
    monthly = query("SELECT * FROM monthly_activity ORDER BY month")
    catwaste = query("SELECT * FROM category_waste ORDER BY waste_pct DESC")
    expiring = query("SELECT * FROM expiring_soon WHERE 1=1 " + donor_filter[0] + " LIMIT 8", donor_filter[1])
    donors = query("SELECT donor_id id, name, latitude lat, longitude lon FROM donor")
    recips = query("SELECT recipient_id id, name, latitude lat, longitude lon FROM recipient")
    feed = []
    if u["role"] == "admin":
        feed = query("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 8")
    return render_template("dashboard.html", kpi=kpi, impact=impact, monthly=monthly, catwaste=catwaste,
                           expiring=expiring, donors=donors, recips=recips, feed=feed)


# ---------------------------------------------------------------- inventory
@app.route("/inventory", methods=["GET", "POST"])
@login_required(["admin", "donor"])
def inventory():
    u = current_user()
    if request.method == "POST":
        f = request.form
        donor_id = u["donor_id"] if u["role"] == "donor" else f["donor_id"]
        err = run("""INSERT INTO food_item (donor_id, category_id, name, quantity_total, unit, prepared_at, expiry_at)
                     VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                  (donor_id, f["category_id"], f["name"].strip(), f["quantity"], f["unit"],
                   dt(f["prepared_at"]) or None, dt(f["expiry_at"])))
        done(err, "Food listing added.")
        return redirect(url_for("inventory"))
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    cat = request.args.get("category", "")
    sql = """SELECT fi.*, d.name donor, fc.name category,
                    ROUND(TIMESTAMPDIFF(MINUTE, NOW(), fi.expiry_at)/60,1) hours_left
               FROM food_item fi JOIN donor d ON d.donor_id=fi.donor_id
               JOIN food_category fc ON fc.category_id=fi.category_id WHERE 1=1"""
    args = []
    if u["role"] == "donor":
        sql += " AND fi.donor_id=%s"; args.append(u["donor_id"])
    if q:
        sql += " AND (fi.name LIKE %s OR d.name LIKE %s)"; args += [f"%{q}%", f"%{q}%"]
    if status:
        sql += " AND fi.status=%s"; args.append(status)
    if cat:
        sql += " AND fi.category_id=%s"; args.append(cat)
    sql += " ORDER BY FIELD(fi.status,'AVAILABLE','RESERVED','DISTRIBUTED','EXPIRED'), fi.expiry_at LIMIT 200"
    items = query(sql, args)
    return render_template("inventory.html", items=items, q=q, status=status, cat=cat,
                           categories=query("SELECT * FROM food_category ORDER BY name"),
                           donors=query("SELECT donor_id, name FROM donor ORDER BY name"))


# ---------------------------------------------------------------- requests & matching
def can_touch_request(rid):
    u = current_user()
    r = one("SELECT recipient_id FROM food_request WHERE request_id=%s", (rid,))
    if not r:
        abort(404)
    return u["role"] == "admin" or (u["role"] == "recipient" and u["recipient_id"] == r["recipient_id"])


@app.route("/requests", methods=["GET", "POST"])
@login_required(["admin", "recipient"])
def requests_page():
    u = current_user()
    if request.method == "POST":
        f = request.form
        rid = u["recipient_id"] if u["role"] == "recipient" else f["recipient_id"]
        err = run("INSERT INTO food_request (recipient_id, category_id, qty_needed, needed_by, urgency) "
                  "VALUES (%s,%s,%s,%s,%s)", (rid, f["category_id"], f["qty_needed"], dt(f["needed_by"]), f["urgency"]))
        done(err, "Request created.")
        return redirect(url_for("requests_page"))
    where, args = ("", ())
    if u["role"] == "recipient":
        where, args = "WHERE r.recipient_id=%s", (u["recipient_id"],)
    reqs = query(f"""SELECT r.*, rc.name recipient, fc.name category,
                           IFNULL((SELECT SUM(quantity) FROM reservation x WHERE x.request_id=r.request_id
                                    AND x.status IN ('ACTIVE','CONFIRMED')),0) covered
                      FROM food_request r JOIN recipient rc ON rc.recipient_id=r.recipient_id
                      JOIN food_category fc ON fc.category_id=r.category_id {where}
                      ORDER BY FIELD(r.status,'OPEN','MATCHED','FULFILLED','CANCELLED'),
                               urgency_rank(r.urgency) DESC, r.needed_by LIMIT 100""", args)
    ids = [r["request_id"] for r in reqs]
    res_by = {}
    if ids:
        ph = ",".join(["%s"] * len(ids))
        for x in query(f"""SELECT x.*, fi.name item, d.name donor, dl.delivery_id, dl.status delivery_status
                             FROM reservation x JOIN food_item fi ON fi.item_id=x.item_id
                             JOIN donor d ON d.donor_id=fi.donor_id
                             LEFT JOIN delivery dl ON dl.reservation_id=x.reservation_id
                            WHERE x.request_id IN ({ph}) AND x.status IN ('ACTIVE','CONFIRMED')
                            ORDER BY x.reservation_id""", ids):
            res_by.setdefault(x["request_id"], []).append(x)
    return render_template("requests.html", reqs=reqs, res_by=res_by,
                           categories=query("SELECT * FROM food_category ORDER BY name"),
                           recipients=query("SELECT recipient_id, name FROM recipient ORDER BY name"))


@app.route("/api/preview/<int:rid>")
@login_required(["admin", "recipient"])
def preview(rid):
    if not can_touch_request(rid):
        abort(403)
    rows, err = call("preview_matches", (rid,))
    return jsonify(error=err, rows=rows)


@app.post("/match/<int:rid>")
@login_required(["admin"])
def match(rid):
    rows, err = call("match_request", (rid,))
    if not err:
        n = sum(1 for r in rows if r["reserved_qty"])
        left = rows[0]["still_unmet"] if rows else None
        msg = f"Reserved stock from {n} item(s)."
        if left:
            msg += f" {left} still unmet."
        flash(msg if n else "No suitable stock nearby right now.", "success" if n else "warning")
    else:
        flash(err, "danger")
    return redirect(url_for("requests_page"))


@app.post("/cancel/<int:rid>")
@login_required(["admin", "recipient"])
def cancel(rid):
    if not can_touch_request(rid):
        abort(403)
    _, err = call("cancel_request", (rid,))
    done(err, "Request cancelled and held stock released.")
    return redirect(url_for("requests_page"))


@app.post("/reservation/<int:rid>/<action>")
@login_required(["admin"])
def reservation(rid, action):
    if action == "confirm":
        _, err = call("confirm_reservation", (rid,)); done(err, "Reservation confirmed.")
    elif action == "release":
        _, err = call("release_reservation", (rid,)); done(err, "Reservation released.")
    elif action == "assign":
        vol = request.form.get("volunteer_id") or None
        _, err = call("assign_delivery", (rid, vol)); done(err, "Delivery assigned.")
        if not err:
            return redirect(url_for("deliveries"))
    else:
        abort(404)
    return redirect(request.referrer or url_for("requests_page"))


# ---------------------------------------------------------------- deliveries
NEXT = {"ASSIGNED": ("PICKED_UP", "FAILED"), "PICKED_UP": ("DELIVERED", "FAILED")}


@app.route("/deliveries")
@login_required(["admin", "volunteer", "donor", "recipient"])
def deliveries():
    u = current_user()
    flt, args = "", []
    if u["role"] == "volunteer":
        flt, args = "AND dl.volunteer_id=%s", [u["volunteer_id"]]
    elif u["role"] == "donor":
        flt, args = "AND fi.donor_id=%s", [u["donor_id"]]
    elif u["role"] == "recipient":
        flt, args = "AND rq.recipient_id=%s", [u["recipient_id"]]
    rows = query(f"""SELECT dl.*, x.quantity, fi.name item, d.name donor, rc.name recipient, v.name volunteer, v.vehicle,
                           ROUND(haversine_km(d.latitude,d.longitude,rc.latitude,rc.longitude),1) km
                      FROM delivery dl JOIN reservation x ON x.reservation_id=dl.reservation_id
                      JOIN food_item fi ON fi.item_id=x.item_id JOIN donor d ON d.donor_id=fi.donor_id
                      JOIN food_request rq ON rq.request_id=x.request_id
                      JOIN recipient rc ON rc.recipient_id=rq.recipient_id
                      JOIN volunteer v ON v.volunteer_id=dl.volunteer_id
                     WHERE (dl.status IN ('ASSIGNED','PICKED_UP') OR dl.delivery_id IN
                            (SELECT delivery_id FROM (SELECT delivery_id FROM delivery ORDER BY delivery_id DESC LIMIT 12) t))
                       {flt} ORDER BY dl.delivery_id DESC""", args)
    board = {s: [r for r in rows if r["status"] == s] for s in ("ASSIGNED", "PICKED_UP", "DELIVERED", "FAILED")}
    awaiting, vols = [], []
    if u["role"] == "admin":
        awaiting = query("""SELECT x.reservation_id, x.quantity, fi.name item, d.name donor, rc.name recipient
                              FROM reservation x JOIN food_item fi ON fi.item_id=x.item_id
                              JOIN donor d ON d.donor_id=fi.donor_id
                              JOIN food_request rq ON rq.request_id=x.request_id
                              JOIN recipient rc ON rc.recipient_id=rq.recipient_id
                              LEFT JOIN delivery dl ON dl.reservation_id=x.reservation_id
                             WHERE x.status='CONFIRMED' AND dl.delivery_id IS NULL ORDER BY x.reservation_id""")
        vols = query("SELECT volunteer_id, name, vehicle FROM volunteer WHERE available ORDER BY name")
    return render_template("deliveries.html", board=board, awaiting=awaiting, vols=vols, NEXT=NEXT)


@app.post("/delivery/<int:did>/<status>")
@login_required(["admin", "volunteer"])
def delivery_status(did, status):
    u = current_user()
    d = one("SELECT volunteer_id, status FROM delivery WHERE delivery_id=%s", (did,))
    if not d:
        abort(404)
    if u["role"] == "volunteer" and d["volunteer_id"] != u["volunteer_id"]:
        abort(403)
    if status not in NEXT.get(d["status"], ()):
        flash(f"Cannot move a {d['status']} delivery to {status}.", "danger")
    else:
        _, err = call("update_delivery", (did, status))
        done(err, f"Delivery marked {status.replace('_', ' ').lower()}.")
    return redirect(url_for("deliveries"))


# ---------------------------------------------------------------- partners (admin)
@app.route("/partners", methods=["GET", "POST"])
@login_required(["admin"])
def partners():
    if request.method == "POST":
        f = request.form
        kind = f["kind"]
        if kind == "donor":
            err = run("INSERT INTO donor (name,type,phone,address,city,latitude,longitude) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (f["name"], f["ptype"], f["phone"], f["address"], f["city"], f["latitude"], f["longitude"]))
        elif kind == "recipient":
            err = run("INSERT INTO recipient (name,type,phone,address,city,latitude,longitude,capacity_kg) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                      (f["name"], f["ptype"], f["phone"], f["address"], f["city"], f["latitude"], f["longitude"], f["capacity_kg"]))
        else:
            err = run("INSERT INTO volunteer (name,phone,vehicle,city) VALUES (%s,%s,%s,%s)",
                      (f["name"], f["phone"], f["vehicle"], f["city"]))
        done(err, f"{kind.title()} added.")
        return redirect(url_for("partners", tab=kind))
    return render_template("partners.html", tab=request.args.get("tab", "donor"),
                           donors=query("SELECT * FROM donor ORDER BY name"),
                           recipients=query("SELECT * FROM recipient ORDER BY name"),
                           volunteers=query("SELECT * FROM volunteer_stats ORDER BY name"))


@app.post("/volunteer/<int:vid>/toggle")
@login_required(["admin", "volunteer"])
def toggle_volunteer(vid):
    u = current_user()
    if u["role"] == "volunteer" and u["volunteer_id"] != vid:
        abort(403)
    err = run("UPDATE volunteer SET available = NOT available WHERE volunteer_id=%s", (vid,))
    done(err, "Availability updated.")
    return redirect(request.referrer or url_for("partners", tab="volunteer"))


# ---------------------------------------------------------------- analytics / activity
@app.route("/analytics")
@login_required()
def analytics():
    return render_template("analytics.html",
                           impact=one("SELECT * FROM impact_summary"),
                           monthly=query("SELECT * FROM monthly_activity ORDER BY month"),
                           catwaste=query("SELECT * FROM category_waste ORDER BY waste_pct DESC"),
                           leaders=query("SELECT * FROM donor_leaderboard ORDER BY donor_rank, name"),
                           fulfil=query("SELECT * FROM recipient_fulfilment ORDER BY fulfilment_pct DESC, name"),
                           vstats=query("SELECT * FROM volunteer_stats ORDER BY deliveries_done DESC, name"))


@app.post("/maintenance/<task>")
@login_required(["admin"])
def maintenance(task):
    procs = {"expire": ("expire_items", "Expired stock moved to waste records."),
             "holds": ("release_lapsed_holds", "Lapsed reservation holds released."),
             "alerts": ("raise_expiry_alerts", "Expiry alerts sent to donors.")}
    if task not in procs:
        abort(404)
    _, err = call(procs[task][0])
    done(err, procs[task][1])
    return redirect(request.referrer or url_for("analytics"))


@app.route("/activity")
@login_required()
def activity():
    u = current_user()
    sql, args = notif_scope(u, "SELECT * FROM notification WHERE ")
    notes = query(sql + " ORDER BY notification_id DESC LIMIT 60", args)
    audit = query("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 60") if u["role"] == "admin" else []
    return render_template("activity.html", notes=notes, audit=audit)


@app.post("/notifications/read")
@login_required()
def read_all():
    u = current_user()
    sql, args = notif_scope(u, "UPDATE notification SET is_read=TRUE WHERE ")
    run(sql, args)
    return redirect(request.referrer or url_for("activity"))


@app.route("/api/notifications")
@login_required()
def api_notifications():
    u = current_user()
    sql, args = notif_scope(u, "SELECT * FROM notification WHERE ")
    return jsonify(query(sql + " ORDER BY notification_id DESC LIMIT 6", args))


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5001)), debug=False)
