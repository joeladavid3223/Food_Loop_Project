import subprocess, os
CH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
D="report/build"; F="report/fig"
def save(name,svg,w,h):
    p=os.path.abspath(f"{D}/{name}.html")
    open(p,"w").write(f'<html><body style="margin:0;background:#fff">{svg}</body></html>')
    subprocess.run([CH,"--headless=new","--disable-gpu","--hide-scrollbars",f"--window-size={w},{h}",f"--screenshot={os.path.abspath(F)}/{name}.png","file://"+p],capture_output=True)
FONT="font-family:Helvetica,Arial,sans-serif"
G="#1f7a4d"; GL="#e6f4ec"; DK="#1b2a22"
def box(x,y,w,h,title,sub=None,fill=GL,stroke=G,tc=DK):
    s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
    s+=f'<text x="{x+w/2}" y="{y+(24 if sub else h/2+5)}" text-anchor="middle" font-size="16" font-weight="700" fill="{tc}">{title}</text>'
    if sub:
        for i,l in enumerate(sub): s+=f'<text x="{x+w/2}" y="{y+46+i*18}" text-anchor="middle" font-size="13" fill="#3b4a42">{l}</text>'
    return s
def arrow(x1,y1,x2,y2,label=None,dash=False,lx=0,ly=0):
    s=f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#445" stroke-width="2" marker-end="url(#a)" {"stroke-dasharray=\"6 4\"" if dash else ""}/>'
    if label: s+=f'<text x="{(x1+x2)/2+lx}" y="{(y1+y2)/2+ly}" font-size="12.5" fill="#223" text-anchor="middle">{label}</text>'
    return s
DEFS='<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#445"/></marker></defs>'

# 1 architecture
W,H=1100,760
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" style="{FONT}">{DEFS}'
layers=[("Client layer",["Admin","Donor","Recipient","Volunteer"],"Web browser: HTML, CSS, vanilla JavaScript, inline SVG charts, notification bell"),
("Interface layer",["Flask routes","Session login","Role guard","CSRF token"],"app.py: pages, JSON APIs (/api/preview, /api/notifications), werkzeug password hashing"),
("Data access layer",["PyMySQL","Parameterised SQL","CALL procedures","Transactions"],"Matching and lifecycle changes call stored procedures; business rules live in the database"),
("Database logic layer (MySQL)",["Procedures","Triggers","Functions","Events","Views"],"match_request, confirm_reservation, assign_delivery, haversine_km, ev_expire_items ..."),
("Storage layer",["12 InnoDB tables","3NF schema","CHECK, UNIQUE, FK","Generated live_key"],"donor, recipient, food_category, food_item, food_request, reservation, volunteer, delivery, waste_record, audit_log, notification, app_user")]
y=20
for i,(t,items,desc) in enumerate(layers):
    s+=f'<rect x="30" y="{y}" width="1040" height="120" rx="10" fill="{GL if i%2==0 else "#f1f6f3"}" stroke="{G}" stroke-width="1.5"/>'
    s+=f'<text x="50" y="{y+28}" font-size="17" font-weight="700" fill="{G}">{t}</text>'
    n=len(items); bw=(1000-(n-1)*14)/n
    for j,it in enumerate(items):
        s+=box(50+j*(bw+14),y+40,bw,38,it,fill="#fff")
    s+=f'<text x="50" y="{y+102}" font-size="13" fill="#3b4a42">{desc}</text>'
    if i<4: s+=arrow(550,y+120,550,y+150)
    y+=150
s+="</svg>"; save("fig_arch",s,W,H)

# 2 matching flow
W,H=1100,860
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" style="{FONT}">{DEFS}'
steps=[("Recipient files a food request","category, quantity, needed-by, urgency"),
("Trigger validates the request","capacity limit, needed-by in the future"),
("match_request(request_id) starts","transaction begins; request row locked FOR UPDATE"),
("build_match_candidates","same category, not expired, arrival freshness at 20 km/h + 30 min, within 30 km"),
("Score every candidate","haversine_km distance, hours to expiry, quantity fit, urgency-weighted"),
("Lock candidate rows FOR UPDATE","competing sessions wait here, so stock cannot be oversold"),
("Allocate best-first until the need is met","INSERT reservation rows (hold 2 h); AFTER INSERT trigger deducts stock"),
("Sync request status","OPEN, or MATCHED when fully covered; notifications raised; COMMIT")]
y=20
for i,(a,b) in enumerate(steps):
    s+=box(250,y,600,66,a,[b],fill=GL if i%2==0 else "#fff")
    if i<len(steps)-1: s+=arrow(550,y+66,550,y+98)
    y+=98
s+='<rect x="900" y="330" width="180" height="170" rx="8" fill="#fff7e6" stroke="#d9a21b" stroke-width="1.5"/>'
s+='<text x="990" y="356" text-anchor="middle" font-size="14" font-weight="700" fill="#7a5a00">Score formula</text>'
for i,l in enumerate(["w_dist = 0.30 + 0.10 x","(urgency_rank - 1)","w_qty = 0.20","w_exp = 1 - w_dist - w_qty","score = sum of weight x","component score (0..1)"]): s+=f'<text x="990" y="{380+i*20}" text-anchor="middle" font-size="12" fill="#5a4400">{l}</text>'
s+=arrow(900,415,850,445,dash=True)
s+="</svg>"; save("fig_match",s,W,H)

# 3 state machines
W,H=1100,640
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" style="{FONT}">{DEFS}'
s+='<text x="30" y="30" font-size="16" font-weight="700" fill="#1f7a4d">Delivery status</text>'
st={"ASSIGNED":(60,80),"PICKED_UP":(330,80),"DELIVERED":(600,80),"FAILED":(330,230)}
for k,(x,y) in st.items(): s+=box(x,y,170,50,k,fill="#fde8e4" if k=="FAILED" else GL,stroke="#c0392b" if k=="FAILED" else G)
s+=arrow(230,105,330,105,"pickup",ly=-8)+arrow(500,105,600,105,"handover",ly=-8)+arrow(145,130,350,230,"fails",lx=-20)+arrow(415,130,415,230,"fails",lx=18)
s+='<text x="780" y="95" font-size="13" fill="#3b4a42">DELIVERED: request FULFILLED when all</text><text x="780" y="113" font-size="13" fill="#3b4a42">reservations delivered; volunteer freed</text>'
s+='<text x="520" y="252" font-size="13" fill="#3b4a42">FAILED: reservation RELEASED, stock restored,</text><text x="520" y="270" font-size="13" fill="#3b4a42">request back to OPEN, volunteer freed</text>'
s+='<text x="30" y="360" font-size="16" font-weight="700" fill="#1f7a4d">Reservation status</text>'
for k,(x,y) in {"ACTIVE":(60,440),"CONFIRMED":(400,440),"RELEASED":(740,440),"EXPIRED":(60,560)}.items(): s+=box(x,y,170,50,k)
s+=arrow(230,465,400,465,"confirm",ly=-8)+arrow(570,465,740,465,"delivery fails",ly=-8)+arrow(145,490,145,560,"hold lapses / item expires",lx=75)
s+='<path d="M145,440 C145,380 825,380 825,440" fill="none" stroke="#445" stroke-width="2" marker-end="url(#a)"/><text x="485" y="402" font-size="12.5" text-anchor="middle" fill="#223">release_reservation / cancel_request</text>'
s+="</svg>"; save("fig_state",s,W,H)

# 4 ER
W,H=1500,1010
tables={
"donor":(40,40,["donor_id PK","name","type","phone UK","address, city","latitude, longitude"]),
"food_category":(580,40,["category_id PK","name UK","storage_type","typical_shelf_life_hours"]),
"recipient":(1120,40,["recipient_id PK","name","type","phone UK","city, latitude, longitude","capacity_kg"]),
"food_item":(40,330,["item_id PK","donor_id FK","category_id FK","name, unit","quantity_total","quantity_available","prepared_at, expiry_at","status"]),
"reservation":(580,330,["reservation_id PK","item_id FK","request_id FK","quantity","hold_until","status","live_key UK (generated)"]),
"food_request":(1120,330,["request_id PK","recipient_id FK","category_id FK","qty_needed","needed_by","urgency","status"]),
"waste_record":(40,640,["waste_id PK","item_id FK","quantity","reason","recorded_at"]),
"delivery":(580,640,["delivery_id PK","reservation_id FK UK","volunteer_id FK","pickup_at","delivered_at","status"]),
"volunteer":(1120,640,["volunteer_id PK","name","phone UK","vehicle","city","available"]),
"app_user":(40,850,["user_id PK, username UK","password_hash, role","donor_id FK, recipient_id FK,","volunteer_id FK (exactly one set)"]),
"audit_log":(580,880,["log_id PK","entity, entity_id","action, logged_at"]),
"notification":(1120,880,["notification_id PK","audience, target_id","message, kind, is_read"]),
}
BW=300
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" style="{FONT}">'
boxes={}
for n,(x,y,cols) in tables.items():
    h=36+len(cols)*22+6; boxes[n]=(x,y,BW,h)
def line(a,b,pa,pb,la,lb):
    global s
    x1,y1=pa;x2,y2=pb
    s+=f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#556" stroke-width="1.8"/>'
    s+=f'<text x="{x1+(8 if x2>=x1 else -8)}" y="{y1+(16 if y2>y1 else -6)}" font-size="14" font-weight="700" fill="#b03a2e" text-anchor="{"start" if x2>=x1 else "end"}">{la}</text>'
    s+=f'<text x="{x2+(8 if x1>x2 else -8)}" y="{y2+(16 if y1>y2 else -6)}" font-size="14" font-weight="700" fill="#b03a2e" text-anchor="{"start" if x1>x2 else "end"}">{lb}</text>'
def B(n):return boxes[n]
def bot(n,dx=0):x,y,w,h=B(n);return (x+w/2+dx,y+h)
def top(n,dx=0):x,y,w,h=B(n);return (x+w/2+dx,y)
def left(n,dy=0):x,y,w,h=B(n);return (x,y+h/2+dy)
def right(n,dy=0):x,y,w,h=B(n);return (x+w,y+h/2+dy)
line("donor","food_item",bot("donor"),top("food_item"),"1","N")
line("recipient","food_request",bot("recipient"),top("food_request"),"1","N")
line("cat","item",(580+60,40+36+4*22+6),top("food_item",90),"1","N")
line("cat","req",(580+240,40+36+4*22+6),top("food_request",-90),"1","N")
line("item","res",right("food_item"),left("reservation"),"1","N")
line("req","res",left("food_request"),right("reservation"),"1","N")
line("res","del",bot("reservation"),top("delivery"),"1","0..1")
line("vol","del",left("volunteer"),right("delivery"),"1","N")
line("item","waste",bot("food_item"),top("waste_record"),"1","N")
for n,(x,y,w,h) in boxes.items():
    s+=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fff" stroke="{G}" stroke-width="1.8"/>'
    s+=f'<path d="M{x},{y+30} v-24 a6,6 0 0 1 6,-6 h{w-12} a6,6 0 0 1 6,6 v24 z" fill="{G}"/>'
    s+=f'<text x="{x+w/2}" y="{y+21}" text-anchor="middle" font-size="15" font-weight="700" fill="#fff">{n}</text>'
    for i,c in enumerate(tables[n][2]):
        bold=("PK" in c)
        s+=f'<text x="{x+12}" y="{y+52+i*22}" font-size="13" fill="#1b2a22" {"font-weight=\"700\"" if bold else ""}>{c}</text>'
s+='<text x="1100" y="1000" font-size="12" fill="#667" text-anchor="end">1 = one, N = many.  audit_log and notification are written by triggers and procedures; app_user links each login to one profile.</text>'
s+="</svg>"; save("fig_er",s,W,H)
