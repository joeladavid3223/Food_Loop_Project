import struct, os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

FIG = "report/fig"
INK = RGBColor(0x22, 0x2B, 0x26); MUTE = RGBColor(0x6B, 0x74, 0x6E)
GREEN = RGBColor(0x2F, 0x6B, 0x4F); BG = RGBColor(0xFA, 0xF8, 0xF3); LINE = RGBColor(0xD9, 0xD4, 0xC8)
HEAD = "Georgia"; BODY = "Calibri"

prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
blank = prs.slide_layouts[6]
n = [0]

def tb(s, x, y, w, h, text, size=18, bold=False, color=INK, font=BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, sp=1.15):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); f = t.text_frame
    f.word_wrap = True; f.vertical_anchor = anchor
    f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0
    lines = text if isinstance(text, list) else [text]
    for i, ln in enumerate(lines):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph()
        p.alignment = align; p.line_spacing = sp
        if i: p.space_before = Pt(8)
        r = p.add_run(); r.text = ln; r.font.size = Pt(size); r.font.bold = bold
        r.font.color.rgb = color; r.font.name = font
    return t

def slide(title, kicker=None):
    s = prs.slides.add_slide(blank); n[0] += 1
    s.background.fill.solid(); s.background.fill.fore_color.rgb = BG
    if kicker: tb(s, 0.7, 0.45, 8, 0.3, kicker.upper(), 12, True, GREEN)
    tb(s, 0.7, 0.75, 11.9, 0.9, title, 30, False, INK, HEAD)
    tb(s, 12.2, 7.0, 0.5, 0.3, str(n[0]), 11, False, MUTE, align=PP_ALIGN.RIGHT)
    return s

def img(s, name, x, y, w, h, center=True):
    path = f"{FIG}/{name}.png"; d = open(path, "rb").read(24); iw, ih = struct.unpack(">II", d[16:24])
    k = min(w / iw, h / ih); pw, ph = iw * k, ih * k
    px = x + (w - pw) / 2 if center else x; py = y + (h - ph) / 2 if center else y
    pic = s.shapes.add_picture(path, Inches(px), Inches(py), Inches(pw), Inches(ph))
    pic.line.color.rgb = LINE; pic.line.width = Pt(0.75)
    return pic

def bullets(s, items, x, y, w, size=19, gap=10):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(5)); f = t.text_frame; f.word_wrap = True
    f.margin_left = f.margin_right = f.margin_top = 0
    for i, it in enumerate(items):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph()
        p.space_after = Pt(gap); p.line_spacing = 1.1
        r = p.add_run(); r.text = it; r.font.size = Pt(size); r.font.color.rgb = INK; r.font.name = BODY

def rule(s, x, y, w):
    l = s.shapes.add_connector(1, Inches(x), Inches(y), Inches(x + w), Inches(y)); l.line.color.rgb = LINE; l.line.width = Pt(1)

def notes(s, text): s.notes_slide.notes_text_frame.text = text

def code(s, text, x, y, w, h, size=11):
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    r.fill.solid(); r.fill.fore_color.rgb = RGBColor(0x1F, 0x26, 0x23); r.line.fill.background(); r.shadow.inherit = False
    f = r.text_frame; f.word_wrap = True; f.vertical_anchor = MSO_ANCHOR.TOP
    f.margin_left = f.margin_right = Inches(0.2); f.margin_top = Inches(0.15)
    for i, ln in enumerate(text.split("\n")):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph(); p.alignment = PP_ALIGN.LEFT
        rr = p.add_run(); rr.text = ln; rr.font.size = Pt(size); rr.font.name = "Menlo"; rr.font.color.rgb = RGBColor(0xE8, 0xE6, 0xDE)

# 1 title
s = prs.slides.add_slide(blank); n[0] += 1
s.background.fill.solid(); s.background.fill.fore_color.rgb = RGBColor(0x1F, 0x3D, 0x30)
tb(s, 0.9, 2.1, 11, 1.2, "FoodLoop", 66, False, RGBColor(0xFA, 0xF8, 0xF3), HEAD)
tb(s, 0.9, 3.4, 10.5, 1.0, "Food redistribution and expiry tracking, built on MySQL", 26, False, RGBColor(0xDD, 0xE8, 0xE0), HEAD)
rule(s, 0.9, 4.5, 3)
tb(s, 0.9, 4.75, 10, 2.0, ["Database Management Systems (23CS2013)", "Abel Dency : URK24CS9008", "Ricky Joel : URK24CS9007", "Joel David : URK24CS9003"], 17, False, RGBColor(0xC9, 0xD8, 0xCE))
notes(s, "Introduce the team and the project in one sentence: a database that connects surplus food to the people who need it before it expires.")

# 2 problem
s = slide("Surplus food is wasted while people go hungry", "The problem")
bullets(s, ["Restaurants, hotels and supermarkets end the day with edible surplus that has only a few hours of life left.",
"NGOs and shelters need that food, but the two sides find each other through phone calls and group chats.",
"Nobody has one current list of what exists and when it expires.",
"The same tray can be promised twice. A donor can promise more than they have. Expired food can be sent out.",
"Globally about 931 million tonnes of food were wasted in 2019 (UNEP Food Waste Index 2021)."], 0.7, 2.0, 7.4, 20, 16)
tb(s, 8.9, 2.1, 4.2, 1.0, "931 million", 42, False, GREEN, HEAD)
tb(s, 8.9, 3.1, 3.8, 1.0, "tonnes of food wasted worldwide in one year", 18, False, MUTE)
rule(s, 8.9, 4.3, 3.6)
tb(s, 8.9, 4.55, 3.8, 1.8, "A spreadsheet cannot lock stock while two people work at once, and cannot warn anyone when food is about to expire. A database can.", 16, False, INK)
notes(s, "Frame it as a data problem: inventory with a deadline, requests with a priority, and a reservation that must never be granted twice. That is exactly what a relational DBMS is for.")

# 3 what it does
s = slide("What FoodLoop does", "Overview")
steps = [("1  List", "A donor lists surplus food with quantity, category and expiry time."),
("2  Request", "A recipient says what they need, by when, and how urgent it is."),
("3  Match", "A stored procedure ranks the food and reserves it, inside a transaction."),
("4  Deliver", "The nearest free volunteer is assigned and the delivery is tracked."),
("5  Account", "Unclaimed food becomes waste on expiry; impact is measured.")]
x = 0.7
for t, d in steps:
    tb(s, x, 2.3, 2.3, 0.5, t, 22, False, GREEN, HEAD)
    rule(s, x, 2.9, 2.2)
    tb(s, x, 3.1, 2.25, 2.0, d, 16, False, INK)
    x += 2.45
tb(s, 0.7, 5.6, 11.9, 1.0, "Four logins: admin, donor, recipient, volunteer. Each sees only what is theirs.", 20, False, MUTE, HEAD)
notes(s, "Walk through the five steps left to right. Mention the four roles; the demo later will show the admin and a donor.")

# 4 architecture
s = slide("The rules live in the database", "Architecture")
img(s, "fig_arch", 0.7, 1.8, 6.2, 5.0)
bullets(s, ["Flask is a thin layer: login, role check, CSRF token, then call the database.",
"Matching and lifecycle changes are stored procedures.",
"Constraints and triggers apply to every client, so no screen, script or future app can bypass a rule.",
"15 procedures, 15 triggers, 2 functions, 3 events, 9 views over 12 InnoDB tables."], 7.4, 2.0, 5.2, 19)
notes(s, "This is the main design decision. The interface cannot oversell stock because the database refuses it.")

# 5 ER
s = slide("Twelve tables in third normal form", "Data model")
img(s, "fig_er", 0.7, 1.7, 8.2, 5.2)
bullets(s, ["Food items and requests are many-to-many, so reservation is the associative table. It has its own quantity, hold time and status.",
"One delivery per reservation; one volunteer does many deliveries.",
"audit_log and notification are filled by triggers.",
"app_user ties each login to one donor, recipient or volunteer."], 9.2, 1.9, 3.6, 16, 10)
notes(s, "Point at reservation in the middle. Mention normalisation: shelf life lives in food_category, coordinates in donor/recipient, nothing is repeated.")

# 6 integrity
s = slide("Bad data is rejected by MySQL itself", "Integrity")
code(s, """CREATE TABLE reservation (
  ...
  status ENUM('ACTIVE','CONFIRMED','RELEASED','EXPIRED'),
  live_key INT GENERATED ALWAYS AS
    (CASE WHEN status IN ('ACTIVE','CONFIRMED')
          THEN request_id END) STORED,
  UNIQUE KEY uq_live_reservation (item_id, live_key)
);""", 0.7, 1.9, 6.4, 2.6, 13)
tb(s, 0.7, 4.7, 6.4, 1.6, "live_key is NULL once a reservation is released. MySQL allows many NULLs in a unique index, so only live reservations can collide. A second live reservation of the same item for the same request is refused.", 15, False, MUTE)
bullets(s, ["CHECK: quantity > 0, expiry after preparation, valid latitude and longitude.",
"BEFORE INSERT trigger on reservation refuses: expired food, more than the stock, wrong category, a request that is not open.",
"Every refusal is a real error message, tested directly against MySQL."], 7.6, 1.95, 5.1, 18)
notes(s, "Explain the generated column carefully; teachers like it. A plain UNIQUE(item, request) would also block a new reservation after a release.")

# 7 matching
s = slide("Matching by distance, expiry and urgency", "The core feature")
img(s, "fig_match", 0.7, 1.7, 5.7, 5.2)
bullets(s, ["Candidates: same category, not expired, within 30 km, and still fresh on arrival (20 km/h plus 30 minutes).",
"Score = distance + expiry + quantity fit.",
"Urgency shifts the weights: CRITICAL puts 60% on distance, LOW only 30%.",
"preview_matches is a dry run, so the coordinator sees the ranking first.",
"Example, request #1 (50 kg, critical): Veg Biryani 0.921 gives 40 kg, Dal Rice 0.886 gives 10 kg."], 6.9, 1.9, 5.8, 17, 9)
notes(s, "Haversine function computes distance. Food expiring sooner scores higher so it is used first.")

# 8 concurrency
s = slide("Two coordinators, one 100-litre stock", "Concurrency")
code(s, """START TRANSACTION;
SELECT status FROM food_request
  WHERE request_id = ? FOR UPDATE;
CALL build_match_candidates(..., TRUE, ...);  -- locks rows
-- loop: INSERT INTO reservation ...
COMMIT;""", 0.7, 1.9, 6.6, 2.3, 14)
tb(s, 0.7, 4.5, 6.6, 1.8, "The candidate rows are locked before scoring, so a competing session waits and then sees the reduced stock.", 17, False, INK)
tb(s, 8.2, 1.9, 4.4, 1.0, "60 L + 40 L", 44, False, GREEN, HEAD)
tb(s, 8.2, 3.0, 4.4, 2.5, ["Two sessions ran match_request on the same milk at the same instant.", "Both succeeded, no errors. Total reserved: exactly 100 L. Available: 0."], 17, False, INK)
notes(s, "This is test T22. Two threads, same stock. Without FOR UPDATE both would read 100 and oversell.")

# 9 lifecycle + events
s = slide("Lifecycle rules and scheduled expiry", "Lifecycle")
img(s, "fig_state", 0.7, 1.8, 7.4, 4.5)
bullets(s, ["Reservation holds last 2 hours. A failed delivery releases the stock and reopens the request.",
"Illegal status jumps such as DELIVERED to FAILED are rejected by triggers.",
"ev_expire_items, hourly: writes off expired food into waste_record.",
"ev_release_lapsed_holds, every 5 min.",
"ev_raise_expiry_alerts, every 30 min, once per item."], 8.5, 1.95, 4.3, 16, 9)
notes(s, "Events are MySQL's built-in scheduler, so no cron job is needed.")

# 10 app
s = slide("The application", "Demo")
img(s, "ui_dashboard", 0.7, 1.7, 5.2, 4.7)
img(s, "ui_requests", 6.3, 1.7, 6.3, 4.7)
tb(s, 0.7, 6.55, 5.2, 0.6, "Dashboard: impact, expiry alerts, charts, partner map", 13, False, MUTE)
tb(s, 6.3, 6.55, 6.3, 0.6, "Requests by urgency with preview, match and cancel. Donors and volunteers see only their own records.", 13, False, MUTE)
notes(s, "Switch to the live app here. Suggested demo: preview matches for request 1, match it, confirm, assign a volunteer, mark delivered, then show the impact figures.")

# 11 analytics
s = slide("Analytics written in SQL", "Queries")
img(s, "t_queries", 0.7, 1.7, 5.2, 4.9)
img(s, "t_explain", 6.3, 1.9, 6.4, 1.4)
bullets(s, ["Window functions: donor ranking, running totals.",
"CTE: waste percentage per category.",
"Nested window query: two nearest donors per recipient.",
"EXPLAIN: a full scan of 24 rows (type ALL) becomes a range scan on idx_item_status_expiry."], 6.3, 3.6, 6.3, 16, 8)
notes(s, "Nine views and 14 queries in total. The index gain is small on 24 rows, but the plan shows what happens at scale.")

# 12 testing
s = slide("36 automated tests, all passing", "Testing")
tb(s, 0.7, 1.9, 3.8, 1.2, "36 / 36", 60, False, GREEN, HEAD)
bullets(s, ["25 against the database: constraints, triggers, matching, deliveries, expiry, race test.",
"11 against the app: login, CSRF, hashed passwords, role blocks, registration rollback.",
"Defects we found and fixed:",
"A NOT NULL column with no default broke the insert trigger.",
"Demo script used fixed ids that broke after reseeding.",
"One test passed for the wrong reason, so we rewrote it."], 0.7, 3.1, 5.3, 16, 8)
img(s, "t_tests", 6.4, 1.9, 6.3, 4.6)
notes(s, "Be honest about the defects; it shows the tests are real.")

# 13 results
s = slide("Results, limits and what next", "Wrap-up")
tb(s, 0.7, 1.9, 5.6, 0.4, "What it achieves", 20, False, GREEN, HEAD)
bullets(s, ["No expired, oversold or double-booked food.",
"Match plus reserve in about 1 ms on demo data.",
"After the scripted demo: 435 kg delivered, 870 meals, 1087.5 kg CO2e avoided, 65.4% rescue rate."], 0.7, 2.5, 5.6, 16, 8)
tb(s, 6.9, 1.9, 5.6, 0.4, "Limits", 20, False, GREEN, HEAD)
bullets(s, ["Straight-line distance, assumed 20 km/h travel.",
"Meals per kg and CO2e per kg are estimates.",
"Single MySQL server; development-mode Flask."], 6.9, 2.5, 5.6, 16, 8)
tb(s, 6.9, 4.5, 5.6, 0.4, "Next", 20, False, GREEN, HEAD)
bullets(s, ["Road routing, a mobile app for volunteers, temperature tracking, demand prediction."], 6.9, 5.1, 5.6, 16)
notes(s, "End on the impact numbers, then invite questions.")

# 14 end
s = prs.slides.add_slide(blank); n[0] += 1
s.background.fill.solid(); s.background.fill.fore_color.rgb = RGBColor(0x1F, 0x3D, 0x30)
tb(s, 0.9, 2.8, 11, 1.2, "Questions?", 54, False, RGBColor(0xFA, 0xF8, 0xF3), HEAD)
tb(s, 0.9, 4.2, 11, 0.6, "Code, schema and tests are in the project folder; the report has the full details.", 18, False, RGBColor(0xC9, 0xD8, 0xCE))

os.makedirs("report/output", exist_ok=True)
prs.save("report/output/FoodLoop_Presentation.pptx"); print("ok")
