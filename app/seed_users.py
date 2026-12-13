"""Creates demo logins (admin + one account per role). Run after sql/load_all.sh."""
import os
from werkzeug.security import generate_password_hash
import pymysql

PASSWORD = os.environ.get("DEMO_PASSWORD", "foodloop123")
ACCOUNTS = [  # username, role, profile column, profile id
    ("admin", "admin", None, None),
    ("spicegarden", "donor", "donor_id", 1),
    ("freshmart", "donor", "donor_id", 2),
    ("ashakiran", "recipient", "recipient_id", 1),
    ("hopefoundation", "recipient", "recipient_id", 2),
    ("ravi", "volunteer", "volunteer_id", 1),
]

c = pymysql.connect(host=os.environ.get("DB_HOST", "127.0.0.1"), user=os.environ.get("DB_USER", "root"),
                    password=os.environ.get("DB_PASSWORD", ""), database="foodloop", autocommit=True)
with c.cursor() as cur:
    for username, role, col, pid in ACCOUNTS:
        cols = "username,password_hash,role" + (f",{col}" if col else "")
        ph = "%s,%s,%s" + (",%s" if col else "")
        args = [username, generate_password_hash(PASSWORD), role] + ([pid] if col else [])
        cur.execute(f"INSERT INTO app_user ({cols}) VALUES ({ph})", args)
print("demo users created")
