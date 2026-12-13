import json, re, struct, os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

FIG = "report/fig"
R = json.load(open("report/build/results.json"))
TM = json.load(open("report/build/timing.json"))
logic = open("sql/logic.sql").read()
schema = open("sql/schema.sql").read()

def between(src, start, end):
    a = src.index(start); b = src.index(end, a) + len(end)
    return src[a:b]

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, m, Inches(1))
st = doc.styles["Normal"]
st.font.name = "Times New Roman"; st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.5

def run_fmt(r, size=None, bold=None, italic=None, font=None, color=None):
    if size: r.font.size = Pt(size)
    if bold is not None: r.bold = bold
    if italic is not None: r.italic = italic
    if font:
        r.font.name = font; r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    if color: r.font.color.rgb = RGBColor.from_string(color)

def P(text="", bold=False, align="j", size=12, italic=False, after=6, before=0, spacing=1.5, keep=False, indent=None):
    p = doc.add_paragraph()
    p.alignment = {"j": WD_ALIGN_PARAGRAPH.JUSTIFY, "c": WD_ALIGN_PARAGRAPH.CENTER, "l": WD_ALIGN_PARAGRAPH.LEFT, "r": WD_ALIGN_PARAGRAPH.RIGHT}[align]
    p.paragraph_format.space_after = Pt(after); p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.line_spacing = spacing
    if keep: p.paragraph_format.keep_with_next = True
    if indent: p.paragraph_format.left_indent = Inches(indent)
    rich(p, text, size, bold, italic)
    return p

def rich(p, text, size=12, bold=False, italic=False):
    # **bold** inline markup
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not part: continue
        r = p.add_run(part); run_fmt(r, size, bold or i % 2 == 1, italic)

def pagebreak():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

def chapter(num, title):
    pagebreak()
    P(f"CHAPTER {num}", bold=True, align="c", size=16, after=0, keep=True)
    P(title, bold=True, align="c", size=16, after=12, keep=True)

def H(text):
    P(text, bold=True, align="l", size=13, before=8, after=4, keep=True)

def bullets(items, num=False):
    for i, t in enumerate(items, 1):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.35); p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(3); p.paragraph_format.line_spacing = 1.5
        rich(p, (f"{i}. " if num else "•  ") + t)

def shade(cell, hexcolor):
    tcPr = cell._element.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor); tcPr.append(sh)

def caption(text):
    P(text, align="c", size=11, italic=False, after=10, spacing=1.15)

def table(header, rows, widths, cap, size=9.5):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    k = 6.2 / sum(widths); widths = [w * k for w in widths]
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; shade(c, "D9E8DF")
        r = c.paragraphs[0].add_run(h); run_fmt(r, size, True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            rich(p, str(v), size)
            if str(v) == "PASS": p.runs[0].font.color.rgb = RGBColor(0x1F, 0x7A, 0x4D); p.runs[0].bold = True
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0; p.paragraph_format.space_after = Pt(2); p.paragraph_format.space_before = Pt(2)
    # repeat header row
    trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    caption(cap)

def png_size(path):
    with open(path, "rb") as f:
        d = f.read(24)
    return struct.unpack(">II", d[16:24])

def figure(name, cap, maxw=6.2, dpi=150, maxh=8.2):
    path = f"{FIG}/{name}.png"
    w, h = png_size(path)
    w_in = min(maxw, w / dpi); h_in = w_in * h / w
    if h_in > maxh: w_in = w_in * maxh / h_in
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2); p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(path, width=Inches(w_in))
    caption(cap)

def listing(code, cap, size=8):
    code = code.strip("\n")
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]; c.width = Inches(6.2); shade(c, "F4F6F5"); c.text = ""
    lines = code.split("\n")
    p = c.paragraphs[0]
    for i, ln in enumerate(lines):
        if i: p = c.add_paragraph()
        p.paragraph_format.line_spacing = 1.0; p.paragraph_format.space_after = Pt(0); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(ln.replace("\t", "    ")); run_fmt(r, size, font="Courier New")
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    caption(cap)

def add_page_number(section, start=None):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for el in ("begin", None, "end"):
        r = p.add_run()
        if el:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), el); r._r.append(f)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = "PAGE"; r._r.append(it)
    if start:
        pg = OxmlElement("w:pgNumType"); pg.set(qn("w:start"), str(start)); section._sectPr.append(pg)

# ------------------------------------------------------------------ COVER
NAME = "ARUL PRAKASH M (URK24CS9043)"
TITLE = "FOODLOOP: AN INTELLIGENT FOOD REDISTRIBUTION AND EXPIRY TRACKING SYSTEM USING MYSQL"
P("STUDENT NAME (REG.NO)", bold=True, align="c", size=16, before=30, after=40)
P("SCHOOL OF COMPUTER SCIENCE AND TECHNOLOGY", bold=True, align="c", size=14, after=2)
P("DIVISION OF COMPUTER SCIENCE AND ENGINEERING", bold=True, align="c", size=14, after=30)
P("A PROJECT BASED EVALUATION REPORT", bold=True, align="c", size=14, after=30)
P("SUBMITTED BY", bold=True, align="c", size=13, after=2); P(NAME, bold=True, align="c", size=13, after=26)
P("COURSE CODE", bold=True, align="c", size=13, after=2); P("23CS2013", align="c", size=13, after=26)
P("COURSE NAME", bold=True, align="c", size=13, after=2); P("DATABASE MANAGEMENT SYSTEMS", align="c", size=13, after=40)
P("OCTOBER 2026", bold=True, align="c", size=13)
pagebreak()
P("ONLINE CERTIFICATE", bold=True, align="c", size=16, after=12)
P("(Paste the online course completion certificate on this page.)", align="c", size=11, italic=True)
pagebreak()
P("STUDENT NAME (Reg.No(s))", bold=True, align="c", size=16, before=10, after=40)
P(TITLE, bold=True, align="c", size=18, before=20, after=30)
P("A REAL TIME PROJECT REPORT", bold=True, align="c", size=14, after=24)
P("Submitted by", align="c", size=13, after=2); P("ARUL PRAKASH M(URK24CS9043)", bold=True, align="c", size=13, after=120)
P("DIVISION OF COMPUTER SCIENCE AND ENGINEERING", bold=True, align="c", size=13, after=2)
P("OCTOBER 2026", bold=True, align="c", size=13)

# new section with page numbers starting at 4
s2 = doc.add_section(WD_SECTION.NEW_PAGE)
add_page_number(s2, 4)

# ------------------------------------------------------------------ ABSTRACT
P("ABSTRACT", bold=True, align="c", size=16, after=10)
P("Surplus food from restaurants, hotels and supermarkets is often thrown away while NGOs and shelters nearby run short, mainly because nobody can see which food exists, how long it will stay safe, and who needs it. This project, FoodLoop, is a food redistribution and expiry tracking system built on a relational MySQL database. It records donors, recipients, food stock, requests, reservations, volunteer deliveries and waste, and it lets the database itself enforce the rules: stock cannot be oversold, expired food cannot be listed or reserved, and the same stock cannot be reserved twice for the same request.")
P("A Flask web application with role-based login (admin, donor, recipient, volunteer) sits on top of the database. A recipient states what they need, where, by when and how urgently. A stored procedure then ranks the available food by distance (Haversine formula), time left before expiry, quantity fit and urgency, locks the chosen rows with SELECT ... FOR UPDATE and creates reservations. Volunteers are assigned automatically, and the delivery moves through ASSIGNED, PICKED_UP and DELIVERED (or FAILED, which returns the stock). Scheduled MySQL events move expired food into the waste records, release lapsed holds and warn donors about unclaimed food.")
P("**Objectives and scope.** The objectives were to design a normalised schema with strong integrity rules, to put the matching and lifecycle logic inside the database as procedures, triggers, events and views, to prevent double booking under concurrent use, and to give each type of user a simple interface. The scope covers a single MySQL server, city-scale distances (30 km limit) and food measured in kg or litres.")
P("**Key features.**", after=2)
bullets(["Twelve tables in third normal form with CHECK, UNIQUE and foreign-key constraints and a generated column that blocks duplicate live reservations.",
"Fifteen triggers, fifteen stored procedures, two stored functions, three scheduled events and nine views, including window-function and CTE analytics.",
"Intelligent matching: urgency-weighted score of distance, freshness and quantity, with a dry-run preview before anything is reserved.",
"Concurrency control with transactions and row locks, tested with two simultaneous sessions competing for the same 100 litres of milk.",
"Web interface with role-based access, CSRF protection, hashed passwords, live notifications and impact analytics."])
P(f"Thirty-six automated tests (25 on the database and 11 on the application) all passed. Matching and a single reservation take about one millisecond on the demonstration data, and the race test never oversold stock: two simultaneous requests received 60 and 40 litres out of exactly 100.")

# ------------------------------------------------------------------ CHAPTER 1
chapter(1, "INTRODUCTION")
H("1.1 Background Information")
P("A Database Management System (DBMS) stores data in an organised, persistent and shareable way and gives a language to query and change it. A relational DBMS such as MySQL keeps data in tables linked by keys, protects it with integrity constraints, and guarantees through transactions that a group of changes either happens completely or not at all. InnoDB, the default MySQL engine, adds row-level locking so that many users can work at the same time without corrupting each other's data.")
P("Food waste is a large and well documented problem. The FAO estimated in 2011 that roughly one third of the food produced for human consumption is lost or wasted every year, and the UNEP Food Waste Index Report 2021 put the food wasted in 2019 at about 931 million tonnes. At the same time, many people go without enough food. Restaurants, banquet halls and supermarkets regularly hold safe, edible surplus that has only a few hours of shelf life left. Charities can use it, but the two sides rarely find each other in time.")
P("A database is a natural fit for this problem. The surplus is inventory with a deadline, the needs are requests with a priority, and the link between them is a reservation that must never be granted twice. These are the exact things a relational database is good at: constraints, triggers, transactions, scheduled jobs and analytical queries.")
H("1.2 Problem Statement")
P("Surplus food is usually redistributed by phone calls and messaging groups. This has several weaknesses. Nobody has one current list of what food is available and when it expires, so food is wasted before it is found. Two charities may be promised the same tray of food, or a donor may promise more than they have. Volunteers are assigned by hand, and nobody can tell afterwards how much food was rescued, how much was wasted and why. A spreadsheet cannot stop an expired item being sent, cannot lock stock while two coordinators work at once, and cannot raise an alert at the right time.")
P("**Problem statement:** Design and build a relational database system, FoodLoop, that tracks surplus food and its expiry time, matches available food to recipients by location, quantity and urgency, prevents duplicate reservations even under concurrent use, tracks every delivery, and records waste so that food wastage can be measured and reduced. The business rules must be enforced by the database itself, not only by the user interface.")
H("1.3 Motivation")
bullets(["**Social value:** food that would be thrown away reaches people who need it, and the system reports meals provided and carbon emissions avoided.",
"**Database depth:** matching, double-booking prevention and expiry handling need triggers, procedures, events, locking and window functions, which are the core of a DBMS course.",
"**Trustworthy rules:** because the rules sit in the database, every client (web, script, future mobile app) is bound by the same checks.",
"**Measurable results:** views and analytical queries turn the day-to-day records into waste percentages, donor rankings and delivery performance."])
H("1.4 Objectives")
bullets(["Design a normalised relational schema (third normal form) for donors, recipients, food, requests, reservations, deliveries, waste, notifications and users.",
"Enforce integrity with primary and foreign keys, CHECK and UNIQUE constraints, and triggers that reject invalid reservations.",
"Implement an intelligent matching procedure that ranks food by distance, expiry, quantity and urgency, and a dry-run preview of the result.",
"Prevent double booking with transactions, SELECT ... FOR UPDATE locks and a unique key on live reservations.",
"Automate expiry handling, lapsed holds and donor alerts with MySQL events and keep an audit trail with triggers.",
"Provide a role-based web interface and analytics (views, window functions, CTEs).",
"Verify the system with automated tests, including a two-session concurrency test."], num=True)
H("1.5 Scope of the Project")
P("The system targets one city or district served by a single MySQL server. Distances are straight-line (Haversine) and are limited to 30 km, which suits urban redistribution. Food is measured by weight or volume, and one item has one expiry time. Payments, route optimisation with live traffic, temperature sensors and a native mobile app are out of scope. The demonstration data describes Bengaluru: six donors, five recipients, four volunteers, six food categories and 24 food items with their history.")
H("1.6 Overview of DBMS Concepts Used")
table(["DBMS concept", "How it is used in this project"], [
["ER modelling and normalisation", "Twelve entities with one-to-many relationships; food_item and food_request are linked many-to-many through the reservation table. Schema is in 3NF/BCNF."],
["Integrity constraints", "Primary keys, foreign keys, NOT NULL, ENUM, DEFAULT, UNIQUE (phone numbers, usernames), CHECK (quantity > 0, expiry_at > prepared_at, stock <= total, valid latitude/longitude)."],
["Generated column and UNIQUE key", "reservation.live_key is non-NULL only while a reservation holds stock; a UNIQUE index on it forbids a second live reservation of the same item for the same request."],
["Triggers", "Fifteen BEFORE/AFTER triggers validate input, keep stock and statuses consistent, write audit_log and raise notifications."],
["Stored procedures and functions", "match_request, preview_matches, confirm_reservation, release_reservation, assign_delivery, update_delivery, cancel_request, register_partner and others; functions haversine_km and urgency_rank."],
["Transactions and locking", "START TRANSACTION / COMMIT / ROLLBACK with exit handlers; SELECT ... FOR UPDATE on requests, candidate items and volunteers."],
["Events (scheduler)", "ev_expire_items (hourly), ev_release_lapsed_holds (5 minutes), ev_raise_expiry_alerts (30 minutes)."],
["Views", "expiring_soon, available_stock, open_requests_by_urgency, donor_leaderboard, impact_summary, volunteer_stats, recipient_fulfilment, category_waste, monthly_activity."],
["Joins, subqueries, CTEs, window functions", "RANK(), ROW_NUMBER() and SUM() OVER for rankings and running totals; WITH clauses for waste percentage; UNION ALL for monthly activity; NOT EXISTS anti-joins."],
["Indexing", "Composite indexes on (status, expiry_at), (status, urgency, needed_by) and on latitude/longitude; plan compared with EXPLAIN."],
["Security", "Hashed passwords, parameterised queries, role-based access, CSRF tokens, and one role per login enforced by a CHECK constraint."],
], [1.9, 4.4], "Table 1.1: DBMS concepts applied in the project")
H("1.7 Technologies Used")
table(["Component", "Technology", "Purpose"], [
["Database", "MySQL 9.7.1 (written for MySQL 8.0+), InnoDB engine", "Tables, constraints, triggers, procedures, events, views"],
["Backend", "Python 3.13, Flask 3.1", "Web routes, sessions, role checks, JSON APIs"],
["Database driver", "PyMySQL 1.2", "Parameterised queries and stored procedure calls"],
["Authentication", "Werkzeug password hashing (scrypt), Flask sessions", "Login and password storage"],
["Frontend", "HTML, CSS, vanilla JavaScript, inline SVG", "Responsive interface, charts, map, notification bell (no external libraries)"],
["Testing", "Python test script, MySQL command-line client", "36 automated tests against a freshly loaded database"],
], [1.3, 2.4, 2.6], "Table 1.2: Technology stack")

# ------------------------------------------------------------------ CHAPTER 2
chapter(2, "SYSTEM DESIGN")
H("2.1 Architecture and High-Level Design")
P("FoodLoop uses a layered architecture (Figure 2.1). The unusual choice is that the business rules live in the database layer, not in the web application. The web layer is thin: it authenticates the user, checks the role, and calls the database. Because every rule is enforced by constraints, triggers and procedures, the same checks apply no matter which client is used.")
figure("fig_arch", "Fig 2.1: Layered architecture of FoodLoop", maxw=6.0)
bullets(["**Client layer:** the four kinds of user, working in a web browser.",
"**Interface layer:** Flask routes, session login, role guard and a CSRF token on every form.",
"**Data access layer:** PyMySQL with parameterised SQL. Matching and lifecycle changes call stored procedures.",
"**Database logic layer:** 15 procedures, 2 functions, 15 triggers, 3 events and 9 views in MySQL.",
"**Storage layer:** twelve InnoDB tables in third normal form."])
H("2.2 Matching Process")
P("The core of the system is the match_request procedure (Figure 2.2). When a recipient files a request, a trigger first checks that it is valid: the quantity must fit the recipient's storage capacity and the needed-by time must be in the future. The procedure then starts a transaction and locks the request row. It builds a list of candidate items: same category, not expired, within 30 km, and still fresh when it would arrive (travel at 20 km/h plus 30 minutes of handling). Each candidate gets a score from three components between 0 and 1: closeness, expiry (food that expires sooner scores higher, so it is used first), and how much of the need it covers. Urgency changes the weights: a CRITICAL request puts 60% weight on distance, a LOW request only 30%, so urgent requests get the nearest food while relaxed requests help use up food that expires soon.")
figure("fig_match", "Fig 2.2: Matching procedure with urgency-weighted scoring", maxw=5.6)
P("The candidate rows are locked with SELECT ... FOR UPDATE, so a competing session waits until this transaction commits and then sees the reduced stock. The procedure walks down the ranked list and inserts one reservation per item until the need is covered. An AFTER INSERT trigger subtracts the reserved quantity from the item, and the request becomes MATCHED when it is fully covered. A separate procedure, preview_matches, runs the same scoring without locking or writing anything, so the user can see the ranking before committing.")
H("2.3 Product Working Flow")
P("Figure 2.3 shows the life of the records. A reservation starts ACTIVE with a two-hour hold, becomes CONFIRMED when the coordinator or recipient confirms it, and then gets a volunteer. If the hold lapses or the food expires, an event marks it EXPIRED and the stock is returned. A delivery moves ASSIGNED, PICKED_UP, DELIVERED. If it fails at either step, the reservation is RELEASED, the stock returns to the donor's item, the request goes back to OPEN so it can be matched again, and the volunteer is freed. Trigger checks reject illegal jumps such as DELIVERED to FAILED.")
figure("fig_state", "Fig 2.3: Status transitions of deliveries and reservations", maxw=6.0)
H("2.4 Data Model")
P("Figure 2.4 shows the entity-relationship diagram. A donor lists many food items, and a recipient makes many requests. Food items and requests are linked many-to-many: one request can be served by several items, and one item can serve several requests. The reservation table is the associative entity that resolves this and carries its own attributes (quantity, hold time, status). Each reservation has at most one delivery, and a volunteer performs many deliveries. The audit_log and notification tables are written by triggers, and app_user links each login to exactly one donor, recipient or volunteer profile (or none for an administrator).")
figure("fig_er", "Fig 2.4: Entity-relationship diagram of FoodLoop", maxw=6.2)
P("Listing 2.1 gives the SQL definition of the four central tables. The CHECK constraints reject impossible data, the foreign keys keep the links valid, and the generated column live_key with its UNIQUE index is the structural guard against duplicate reservations.")
core = between(schema, "CREATE TABLE food_item", ");") + "\n\n" + between(schema, "CREATE TABLE reservation", ");")
listing(core, "Listing 2.1: SQL definition of food_item and reservation (sql/schema.sql)")
H("2.5 Normalisation")
bullets(["**1NF:** every column holds one atomic value. Items, reservations and deliveries are separate rows, not lists inside another row.",
"**2NF:** every table has a single-column surrogate key, so no attribute depends on only part of a key.",
"**3NF:** no transitive dependencies. Donor address and coordinates live in donor, not in food_item; shelf life and storage type live in food_category; recipient details live in recipient, not in food_request; volunteer details live in volunteer, not in delivery.",
"**BCNF:** every determinant is a candidate key. Phone numbers, usernames and category names are unique candidate keys."])
H("2.6 Database Program Catalogue")
P("Table 2.1 lists the stored programs, what each one does and when it runs.")
table(["Object", "Type", "Purpose"], [
["haversine_km, urgency_rank", "Functions", "Great-circle distance in km; maps LOW..CRITICAL to 1..4 for scoring and ordering"],
["build_match_candidates", "Procedure", "Builds the filtered and scored candidate list; locks rows when asked"],
["preview_matches", "Procedure", "Dry run of matching; returns ranked items and the planned allocation"],
["match_request", "Procedure", "Transactional matching: lock, rank, reserve, commit"],
["confirm_reservation, release_reservation", "Procedures", "Move a reservation to CONFIRMED or RELEASED with checks"],
["assign_delivery, update_delivery", "Procedures", "Pick the nearest free volunteer; move delivery status"],
["cancel_request", "Procedure", "Cancel a request and free stock on hold; refused while confirmed deliveries are in progress"],
["register_partner", "Procedure", "Create a profile and its login in one transaction"],
["sync_request_status, sync_after_delivery, notify", "Procedures", "Helpers called by triggers: OPEN/MATCHED/FULFILLED status, item DISTRIBUTED status, notifications"],
["expire_items, release_lapsed_holds, raise_expiry_alerts", "Procedures", "Maintenance jobs run by events or from the admin page"],
["trg_item_bi/ai/au", "Triggers", "Reject expired or invalid listings, set quantity_available, audit status changes, notify donors"],
["trg_request_bi/ai/au", "Triggers", "Check storage capacity and needed-by time; notify; audit"],
["trg_res_bi/ai/bu/au", "Triggers", "Reject expired, oversized, wrong-category or not-open reservations; deduct stock; guard status changes; return stock on release"],
["trg_volunteer_bu, trg_delivery_bi/ai/bu/au", "Triggers", "Volunteer availability, one delivery at a time, legal status moves, stock return on failed delivery, request fulfilment"],
["ev_expire_items, ev_release_lapsed_holds, ev_raise_expiry_alerts", "Events", "Run every hour, 5 minutes and 30 minutes"],
["9 views", "Views", "expiring_soon, available_stock, open_requests_by_urgency, donor_leaderboard, impact_summary, volunteer_stats, recipient_fulfilment, category_waste, monthly_activity"],
], [2.3, 0.9, 3.1], "Table 2.1: Stored programs of the FoodLoop database")
H("2.7 Safety and Integrity Design")
P("Because several people use the system at once and food safety is involved, every layer assumes that its input may be wrong:")
bullets(["**Constraints first:** CHECK, UNIQUE and foreign keys reject bad data before any trigger runs.",
"**No expired food:** triggers refuse to list or reserve food whose expiry time has passed, and an hourly event writes off food that expires while waiting.",
"**No overselling:** the BEFORE INSERT trigger on reservation compares the quantity with quantity_available while holding a row lock.",
"**No duplicate reservations:** the UNIQUE key on live_key rejects a second live reservation of the same item for the same request.",
"**Atomic procedures:** every multi-step procedure uses a transaction with an exit handler that rolls back and re-raises the error.",
"**Least privilege in the application:** donors see only their own listings, recipients only their own requests, and volunteers only their own deliveries; a role guard redirects other pages.",
"**Web security:** passwords are stored as scrypt hashes, every SQL statement is parameterised, and every POST form carries a CSRF token.",
"**Audit trail:** triggers write every important status change to audit_log with its time."])

# ------------------------------------------------------------------ CHAPTER 3
chapter(3, "IMPLEMENTATION AND SCREEN SHOT")
H("3.1 Development Environment")
table(["Item", "Details"], [
["Operating system", "macOS 26.2 (Darwin 25.2)"],
["Database", "MySQL 9.7.1 Community Server, InnoDB, event scheduler enabled; MySQL command-line client"],
["Language and runtime", "Python 3.13.13 in a virtual environment"],
["Main libraries", "Flask 3.1.3, PyMySQL 1.2.3, Werkzeug 3.1.9, cryptography 50.0.2"],
["Browser used for screenshots", "Google Chrome (headless mode)"],
["Testing", "tests/test_foodloop.py (Python) against a freshly loaded database"],
], [1.9, 4.4], "Table 3.1: Development environment")
H("3.2 Project Structure")
listing("""foodloop/
|-- sql/
|   |-- schema.sql           12 tables, constraints, indexes (159 lines)
|   |-- seed.sql             Bengaluru demo data with 150 days of history
|   |-- logic.sql            functions, procedures, triggers, events, views (638 lines)
|   |-- queries.sql          14 analytical queries (joins, window, CTE, EXPLAIN)
|   |-- demo_flow.sql        scripted end-to-end scenario
|   |-- concurrency_demo.sql two-session double-booking demo
|   `-- load_all.sh          rebuilds everything in one command
|-- app/
|   |-- app.py               Flask routes, login, roles, CSRF, JSON APIs (502 lines)
|   |-- seed_users.py        creates the demo logins with hashed passwords
|   |-- static/style.css, app.js     styling, SVG charts, map, match preview modal
|   `-- templates/           base, login, register, dashboard, inventory, requests,
|                            deliveries, partners, analytics, activity
|-- tests/test_foodloop.py   36 automated tests
|-- docs/ER_and_normalization.md
`-- README.md""", "Listing 3.1: Project structure")
H("3.3 Schema and Integrity Layer")
P("schema.sql creates the database, the twelve tables and six indexes. The constraints in Listing 2.1 do most of the validation. A few rules cannot be written as column constraints because they compare rows from different tables, for example reserving more than is available or reserving food of the wrong category. These are enforced by the BEFORE INSERT trigger on reservation (Listing 3.2). The trigger locks the item row with FOR UPDATE before reading its stock, so two sessions cannot both pass the check on the same stock.")
listing(between(logic, "CREATE TRIGGER trg_res_bi", "END$$"), "Listing 3.2: Reservation validation trigger (sql/logic.sql)")
P("The AFTER INSERT trigger then reduces quantity_available, marks the item RESERVED when nothing is left, writes the audit row, notifies the recipient and donor, and calls sync_request_status to update the request.")
H("3.4 Matching Engine")
P("Distance is calculated by the stored function haversine_km (Listing 3.3), which gives the great-circle distance between two latitude/longitude points. Using a function means the same formula is used by the matching procedure, the analytical queries and the partner map.")
listing(between(logic, "CREATE FUNCTION haversine_km", "END$$"), "Listing 3.3: Haversine distance function (sql/logic.sql)")
P("build_match_candidates (Listing 3.4) selects eligible items, removes those beyond 30 km or that would not arrive fresh, and computes the three component scores and the final weighted score. Weights depend on urgency through urgency_rank.")
cand = between(logic, "  SET o_w_dist = 0.30", "SET o_w_exp  = 1 - o_w_dist - o_w_qty;") + "\n  ...\n" + between(logic, "  -- within 30 km and still fresh", "SET score = o_w_dist * dist_score + o_w_exp * exp_score + o_w_qty * qty_score;")
listing(cand, "Listing 3.4: Weights, filters and scoring (sql/logic.sql, build_match_candidates)")
P("match_request (Listing 3.5) wraps this in a transaction. It locks the request, refuses requests that are not OPEN, builds the candidates with locking enabled, and reserves items best-first. If anything fails, the exit handler rolls back the whole transaction.")
listing(between(logic, "  START TRANSACTION;\n\n  SELECT status INTO v_status FROM food_request WHERE request_id = p_request_id FOR UPDATE;\n  IF v_status IS NULL THEN\n    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Request not found';", "CLOSE cur;"), "Listing 3.5: Transactional matching loop (sql/logic.sql, match_request)")
H("3.5 Expiry, Waste and Scheduled Events")
P("Food that is not claimed before its expiry time becomes waste. The expire_items procedure releases any active reservations on expired items, notifies each donor, writes a waste_record row for the unclaimed quantity and marks the item EXPIRED, all in one transaction. Three MySQL events run the maintenance automatically (Listing 3.6); the admin Analytics page can also run them on demand.")
listing(between(logic, "CREATE PROCEDURE expire_items()", "END$$") + "\n\n" + between(logic, "CREATE EVENT ev_expire_items", "ev_raise_expiry_alerts ON SCHEDULE EVERY 30 MINUTE DO CALL raise_expiry_alerts()$$"), "Listing 3.6: Expiry procedure and scheduled events (sql/logic.sql)")
H("3.6 Application Layer and User Roles")
P("app.py contains the Flask routes. A login_required decorator checks the session and the role, a before_request hook rejects any POST without a valid CSRF token, and all database access uses parameterised queries. Pages and actions depend on the role (Table 3.2). The recipient page can show a match preview as a pop-up before the user confirms matching, using the /api/preview endpoint, which calls preview_matches.")
table(["Role", "Pages and actions"], [
["Admin", "Dashboard, Inventory (all), Requests (match, preview, cancel, confirm, release), Deliveries (assign, update), Partners (volunteer availability), Analytics, maintenance jobs, Activity"],
["Donor", "Dashboard, own Inventory (list surplus food), own Deliveries, notifications"],
["Recipient", "Dashboard, own Requests (create, cancel, confirm), own Deliveries, notifications"],
["Volunteer", "Dashboard, own Deliveries (pick up, deliver, mark failed), availability toggle, notifications"],
], [1.1, 5.2], "Table 3.2: Roles and what each can do")
H("3.7 Real-Time Application Example and SQL Implementation")
P("The system was applied to the demonstration data (6 donors, 5 recipients, 4 volunteers, 24 food items, 12 requests). Table 3.3 shows a typical sequence of user actions, the database operation each one runs, and the result observed in the test runs and in the scripted demonstration (sql/demo_flow.sql).")
table(["User action", "Database operation", "Observed result"], [
["Recipient files a CRITICAL request for 50 kg of cooked meals (request #1); coordinator previews matches", "CALL preview_matches(1);", "Ranked list: Veg Biryani (Spice Garden, 1.1 km, score 0.921), Dal Rice (0.886), Chapati Curry (0.738), Buffet Leftovers (0.666). Planned allocation 40 kg + 10 kg. Nothing written."],
["Coordinator confirms matching", "CALL match_request(1);", "Two reservations (40 + 10 kg). Stock reduced by 50 kg by trigger. Request becomes MATCHED."],
["Reservations confirmed and volunteers assigned", "CALL confirm_reservation(id); CALL assign_delivery(id, NULL);", "Nearest free volunteers assigned, who become unavailable. Deliveries ASSIGNED."],
["Volunteers pick up and deliver", "CALL update_delivery(id, 'PICKED_UP'); CALL update_delivery(id, 'DELIVERED');", "Request FULFILLED; volunteers free again; donor and recipient notified."],
["A delivery fails", "CALL update_delivery(id, 'FAILED');", "Reservation RELEASED, item stock restored (20 kg to 60 kg in the test), request back to OPEN."],
["Recipient cancels a matched request", "CALL cancel_request(4);", "Held reservation released, request CANCELLED. Refused if a confirmed delivery is under way."],
["Two coordinators match two requests for the same 100 L of milk at the same moment", "CALL match_request(5); CALL match_request(13);  (two sessions)", "Reserved 60 L and 40 L, total exactly 100 L, available 0. No error and no overselling."],
["Food passes its expiry time", "CALL expire_items();  (also hourly event)", "Item EXPIRED, waste_record row added, donor notified."],
["Management asks for impact figures", "SELECT * FROM impact_summary;", "After the demonstration: 435 kg delivered, 870 meals (estimate), 1087.5 kg CO2e avoided, 230 kg wasted, rescue rate 65.4%."],
["A new restaurant registers itself", "CALL register_partner('donor', ...);", "Donor profile and login created in one transaction; if the username exists, nothing is created."],
], [2.0, 2.0, 2.3], "Table 3.3: User actions, database operations and observed results")
H("3.8 Screenshots")
P("The following screenshots show the system running on the development machine. The terminal images are the real output of the MySQL client and of the test script.")
figure("ui_login", "Fig 3.1: Login page")
figure("ui_dashboard", "Fig 3.2: Administrator dashboard: impact banner, expiry alerts, delivered versus wasted chart, partner map", maxh=7.4)
figure("ui_inventory", "Fig 3.3: Inventory with expiry colour codes and donor listing form", maxh=7.0)
figure("ui_requests", "Fig 3.4: Requests ordered by urgency with match, preview and cancel actions", maxh=7.0)
figure("ui_deliveries", "Fig 3.5: Delivery tracking with volunteer assignment and status buttons", maxh=7.0)
figure("ui_partners", "Fig 3.6: Partner directory and volunteer availability", maxh=7.0)
figure("ui_analytics", "Fig 3.7: Analytics: waste by category, donor leaderboard, recipient fulfilment, volunteer performance", maxh=8.0)
figure("ui_activity", "Fig 3.8: Notifications and audit trail", maxh=7.0)
figure("t_tables", "Fig 3.9: Tables of the foodloop database and the structure of food_item")
figure("t_logic", "Fig 3.10: Stored functions and procedures, scheduled events and triggers in the database")
figure("t_preview", "Fig 3.11: preview_matches output for the critical request #1 (dry run)")
figure("t_views", "Fig 3.12: Views for expiring stock, impact and open requests by urgency")
figure("t_queries", "Fig 3.13: Analytical queries: donor ranking (window function), waste per category (CTE) and two nearest donors per recipient")
figure("t_explain", "Fig 3.14: EXPLAIN comparing a full table scan with the (status, expiry_at) index")
figure("t_reject", "Fig 3.15: Constraints and triggers rejecting invalid data")

# ------------------------------------------------------------------ CHAPTER 4
chapter(4, "TESTING AND VALIDATION")
H("4.1 Testing Approach")
P("The most important behaviour of FoodLoop is in the database, so testing was done at three levels:")
bullets(["**Constraint and trigger tests:** invalid data is sent directly to MySQL to prove that the database, not the interface, rejects it.",
"**Procedure and lifecycle tests:** the matching, confirmation, delivery, failure, cancellation, expiry and alert procedures are run and the resulting rows are checked against expected values.",
"**Concurrency and application tests:** two threads call match_request at the same instant on the same stock; the Flask test client checks login, role restrictions, CSRF protection, password hashing and registration."], num=True)
P("All tests are in tests/test_foodloop.py. The script is run on a freshly loaded database (./sql/load_all.sh), prints one line per test and saves the results to a file. Every expected value is stated before the check and compared with the real database state, not with the interface.")
H("4.2 Database Test Cases")
db_rows = [[x["id"], x["case"], x["expected"], x["actual"].replace("None", "no error"), x["result"]] for x in R if int(x["id"][1:]) <= 25]
table(["No.", "Test case", "Expected result", "Actual result", "Result"], db_rows, [0.4, 1.7, 1.6, 2.1, 0.5], "Table 4.1: Database tests (T1 to T25): 25 passed, 0 failed", size=8.5)
figure("t_tests", "Fig 4.1: Output of the automated test suite (36 of 36 passed)")
H("4.3 Application Test Cases")
ap_rows = [[x["id"], x["case"], x["expected"], x["actual"], x["result"]] for x in R if int(x["id"][1:]) > 25]
table(["No.", "Test case", "Expected result", "Actual result", "Result"], ap_rows, [0.4, 1.8, 1.5, 2.1, 0.5], "Table 4.2: Application tests (T26 to T36): 11 passed, 0 failed", size=8.5)
P(f"Timing of the main operations was measured on the local MySQL server with the demonstration data (average of repeated runs): preview_matches {TM['preview_matches']} ms, match_request including its reservations {TM['match_request']} ms, haversine_km {TM['haversine_km']} ms, expiring_soon view {TM['expiring_soon']} ms and impact_summary view {TM['impact_summary']} ms.")
H("4.4 Defects Found During Development")
bullets(["**Missing default on quantity_available.** The first version declared the column NOT NULL without a default and relied on a BEFORE INSERT trigger to copy quantity_total into it. MySQL checks NOT NULL columns before the trigger runs, so every insert failed with \"Field 'quantity_available' doesn't have a default value\". The column was given DEFAULT 0 and the trigger now sets it.",
"**Demonstration script with fixed identifiers.** The first demo_flow.sql used fixed item and request numbers. After the seed data was reloaded the numbers changed and the script failed. It was rewritten to look up identifiers with variables, and now runs cleanly on any reloaded database.",
"**A test that passed for the wrong reason.** The first test of the negative-quantity CHECK constraint failed on a missing prepared_at value instead of on the constraint itself, so it would have passed even if the constraint were missing. The test was corrected to supply every required column and to assert that the error mentions the CHECK constraint.",
"**Oversized icon in the interface.** The sign-out icon inside a button had no size and filled the sidebar. A rule limiting button icons to 16 pixels fixed it."])
H("4.5 Validation Against Requirements")
table(["Requirement", "Validation evidence", "Status"], [
["Track surplus food and expiry", "expiring_soon view with RED/AMBER/GREEN alerts; T2, T5, T23, T24", "Met"],
["Match food by location, quantity and urgency", "preview_matches and match_request; T8, T9, T10 and Fig 3.11", "Met"],
["Prevent duplicate reservations", "UNIQUE live_key (T14); stock check trigger (T3); race test (T22)", "Met"],
["Track deliveries", "assign_delivery / update_delivery lifecycle; T15 to T19", "Met"],
["Minimise and measure waste", "expire_items writes waste_record (T23); category_waste and impact_summary views (T25)", "Met"],
["Rules enforced inside the database", "T1 to T7, T12, T16, T18 and T21 reject invalid actions with no help from the interface", "Met"],
["Safe, role-based access", "T26 to T36: login redirect, CSRF, hashed passwords, role restrictions, registration rollback", "Met"],
["MySQL as the DBMS", "All logic in MySQL 9.7.1 stored programs; Flask only calls the database", "Met"],
], [2.0, 3.6, 0.7], "Table 4.3: Validation of the system against its requirements")

# ------------------------------------------------------------------ CHAPTER 5
chapter(5, "RESULTS AND DISCUSSION")
H("5.1 Presentation of the Final System")
P("The final product, FoodLoop, consists of:")
bullets(["**The MySQL database:** 12 tables, 2 functions, 15 procedures, 15 triggers, 3 events and 9 views, rebuilt in one command with sql/load_all.sh.",
"**The web application:** ten pages for four roles with login, registration, notifications, charts and a partner map.",
"**Scripts and tests:** 14 analytical queries, a scripted end-to-end demonstration, a two-session concurrency demonstration and 36 automated tests."])
P("A donor lists surplus food in two fields and a pickup window; a recipient states a need; the coordinator previews and confirms the match; a volunteer is assigned and the delivery is tracked until the recipient is served. Everything that is not delivered in time is written off automatically and appears in the waste analytics.")
H("5.2 Evaluation Against Objectives")
table(["Objective", "Outcome"], [
["Normalised schema", "Achieved: 12 tables in 3NF/BCNF with keys, CHECK, UNIQUE and a generated column."],
["Integrity enforced by the database", "Achieved: 15 triggers plus constraints; tests T1 to T7 and T16, T18, T21 show invalid actions are rejected."],
["Intelligent matching and preview", "Achieved: urgency-weighted score of distance, expiry and quantity; dry-run preview; tests T8 to T12."],
["No double booking under concurrency", "Achieved: FOR UPDATE locks and UNIQUE live_key; race test reserved exactly 100 of 100 litres (60 + 40)."],
["Automated expiry, holds and alerts", "Achieved: three events and procedures; tests T23 and T24."],
["Role-based interface and analytics", "Achieved: four roles, ten pages, nine views, window functions and CTEs."],
["Verified correctness", "Achieved: 36 of 36 automated tests passed."],
], [2.3, 4.0], "Table 5.1: Evaluation of objectives")
H("5.3 Observations")
bullets(["**Rules in the database pay off.** The tests that attack the database directly were rejected by the same messages that the web interface shows, so no client can bypass a rule.",
"**Concurrency is handled by locks, not luck.** In the race test both procedures succeeded without errors. The second one waited for the first, saw the reduced stock and took only what was left (60 L and 40 L of 100 L).",
f"**Fast enough for the use case.** Matching and reserving takes about {TM['match_request']} ms and a preview about {TM['preview_matches']} ms on the demonstration data; the analytic views take well under a millisecond.",
"**Urgency changes the outcome.** For the CRITICAL request the nearest cooked meals (1.1 km) ranked above larger but farther stock (15.7 km), as intended by the 60% distance weight.",
"**The index is used.** EXPLAIN shows the (status, expiry_at) index replacing a full scan (type range instead of ALL) for the expiry query. On 24 rows the gain is small, but the plan shows how it will scale.",
f"**Impact figures are visible.** The seed history gives 385 kg delivered, 770 estimated meals and a 62.6% rescue rate, rising to 435 kg and 65.4% after the scripted demonstration."])
H("5.4 Challenges Faced")
bullets(["**Rules that span tables.** CHECK constraints cannot look at other tables, so reservation rules (stock, category, expiry, request status) needed triggers.",
"**Duplicate reservation guard.** A plain UNIQUE (item, request) would also block a new reservation after an old one was released. The generated live_key column is NULL for closed reservations, and MySQL allows many NULLs in a unique index, so only live reservations conflict.",
"**Locking during scoring.** Locking only the chosen rows would let two sessions rank the same stock. The candidate rows are locked before scoring so that the second session waits.",
"**Triggers calling procedures.** Notification and status procedures are called from triggers, so they must not start transactions of their own. They were written as small helpers without transaction control.",
"**Timing-dependent data.** The seed data is relative to the current time, so expiry hours change as the day passes. The tests assert behaviour (ordering, totals, errors) rather than exact scores."])
H("5.5 Comparison with the Conventional Approach")
table(["Aspect", "Phone calls and spreadsheets", "FoodLoop"], [
["Finding available food", "Ask around; list is out of date", "Live inventory with expiry colour codes"],
["Choosing a recipient", "Whoever is called first", "Ranked by distance, expiry, quantity and urgency"],
["Double promises", "Possible; nothing prevents them", "Rejected by trigger, UNIQUE key and row locks"],
["Expired food", "Discovered when it is opened", "Cannot be listed or reserved; written off automatically"],
["Volunteer coordination", "Manual messages", "Nearest free volunteer assigned; status tracked"],
["Waste measurement", "Rarely recorded", "waste_record, category_waste and impact_summary"],
["Audit", "None", "audit_log written by triggers"],
], [1.7, 2.2, 2.4], "Table 5.2: Comparison with the conventional approach")

# ------------------------------------------------------------------ CONCLUSION
pagebreak()
P("CONCLUSION", bold=True, align="c", size=16, after=10)
P("**Summary.** This project built FoodLoop, a food redistribution and expiry tracking system on MySQL. Surplus food is recorded with its expiry time, recipients state their needs with an urgency, and a stored procedure matches them by distance, freshness and quantity. The database prevents expired, excessive or duplicate reservations, tracks every delivery through to success or failure, writes off expired food and records everything in an audit trail. A role-based Flask application gives donors, recipients, volunteers and administrators a simple way to use it.")
P("**Achievements.**", after=2)
bullets(["A normalised schema of twelve tables whose rules are enforced by constraints, triggers and a generated unique key.",
"A transactional, urgency-aware matching procedure with a safe dry-run preview.",
"Proven protection against double booking: two simultaneous sessions shared 100 litres as 60 and 40 with no oversell.",
"Automatic handling of expiry, lapsed holds and donor alerts through MySQL events.",
"Analytics with views, window functions and CTEs, and a clear impact summary (meals and CO2e).",
"36 automated tests, all passing, plus scripted demonstrations of the whole lifecycle."])
P("**Limitations.**", after=2)
bullets(["Distance is straight-line (Haversine), not road distance, and the 20 km/h travel speed is an assumption.",
"Meals per kg (2) and CO2e per kg (2.5) are planning estimates, not measured values.",
"One expiry time per item; no temperature monitoring or food-safety certification.",
"A single MySQL server; no replication or high availability.",
"The database user in the demonstration has no password and the web server runs in development mode, so a real deployment needs proper credentials, HTTPS and a production server."])
P("**Future enhancements.**", after=2)
bullets(["Road distances and travel time from a routing service, and route batching for volunteers carrying several pickups.",
"A mobile app with camera upload and push notifications for volunteers.",
"Sensor or QR-based tracking of storage temperature and pickup confirmation.",
"Learning typical demand per recipient to suggest what donors should prepare.",
"Read replicas and partitioning of history tables for larger cities, and finer database privileges per role."])

# ------------------------------------------------------------------ REFERENCES
pagebreak()
P("REFERENCES", bold=True, align="c", size=16, after=10)
refs = [
"A. Silberschatz, H. F. Korth and S. Sudarshan, Database System Concepts, 7th ed., McGraw-Hill Education, 2019.",
"R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, 7th ed., Pearson, 2016.",
"E. F. Codd, \"A Relational Model of Data for Large Shared Data Banks,\" Communications of the ACM, vol. 13, no. 6, pp. 377-387, 1970.",
"Oracle Corporation, \"MySQL Reference Manual: Stored Objects (procedures, functions, triggers, events),\" https://dev.mysql.com/doc/refman/8.0/en/",
"Oracle Corporation, \"MySQL Reference Manual: InnoDB Locking Reads (SELECT ... FOR UPDATE) and Transaction Model,\" https://dev.mysql.com/doc/refman/8.0/en/",
"Oracle Corporation, \"MySQL Reference Manual: CREATE TABLE and Generated Columns; Window Functions; Common Table Expressions,\" https://dev.mysql.com/doc/refman/8.0/en/",
"R. W. Sinnott, \"Virtues of the Haversine,\" Sky and Telescope, vol. 68, no. 2, p. 159, 1984.",
"FAO, Global Food Losses and Food Waste: Extent, Causes and Prevention, Food and Agriculture Organization of the United Nations, Rome, 2011.",
"UNEP, Food Waste Index Report 2021, United Nations Environment Programme, Nairobi, 2021.",
"Pallets Projects, \"Flask documentation,\" https://flask.palletsprojects.com",
"Pallets Projects, \"Werkzeug: password hashing utilities,\" https://werkzeug.palletsprojects.com",
"PyMySQL contributors, \"PyMySQL: pure-Python MySQL client library,\" https://pymysql.readthedocs.io",
"OWASP Foundation, \"Cross-Site Request Forgery (CSRF),\" https://owasp.org/www-community/attacks/csrf",
]
bullets(refs)

# ------------------------------------------------------------------ EVALUATION SHEET
pagebreak()
P("EVALUATION SHEET", bold=True, align="c", size=16, after=14)
for l in ["Reg. No: URK24CS9043", "Name: ARUL PRAKASH M", "Course code: 23CS2013", "Course Name: DATABASE MANAGEMENT SYSTEMS"]:
    P(l, align="l", after=2)
P("", after=10)
table(["S. No", "Rubrics", "Maximum Marks", "Marks Obtained"], [
["1", "Online Certification Completion (Online Course)", "15", ""],
["2", "Problem statement and SQL implementation", "10", ""],
["3", "Application development", "12", ""],
["4", "Presentation & Documentation", "3", ""],
["", "Total", "40", ""]], [0.7, 3.4, 1.1, 1.1], "", size=11)

from docx.oxml import parse_xml
FRAME = ('<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
 'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
 'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><w:drawing>'
 '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">'
 '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>457200</wp:posOffset></wp:positionH>'
 '<wp:positionV relativeFrom="page"><wp:posOffset>457200</wp:posOffset></wp:positionV>'
 '<wp:extent cx="6644640" cy="9784080"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
 '<wp:docPr id="99" name="PageFrame"/><wp:cNvGraphicFramePr/>'
 '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:cNvSpPr/>'
 '<wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="6644640" cy="9784080"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
 '<a:noFill/><a:ln w="19050"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:ln></wps:spPr><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic>'
 '</wp:anchor></w:drawing></w:r>')
hp = doc.sections[0].header.paragraphs[0]
hp._p.append(parse_xml(FRAME))
doc.sections[1].header.is_linked_to_previous = True
os.makedirs("report/output", exist_ok=True)
doc.save("report/output/FoodLoop_Project_Report.docx")
print("saved")
