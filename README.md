# FoodLoop

Food redistribution and expiry tracking on MySQL 8+ with a Flask web app.
Donors list surplus food, NGOs request it, and the database matches by distance, expiry and quantity, blocks double reservations, tracks deliveries and records waste.

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt
./sql/load_all.sh            # schema + seed + logic + demo logins (MYSQL_ARGS="-uroot -p" if needed)
.venv/bin/python app/app.py  # http://127.0.0.1:5001
```
Env vars: `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`.

## Logins
`app/seed_users.py` creates demo accounts (password from `DEMO_PASSWORD`, default `foodloop123`):
`admin`, `spicegarden` and `freshmart` (donors), `ashakiran` and `hopefoundation` (recipients), `ravi` (volunteer).
New partners can self-register at `/register`. Passwords are hashed; forms use CSRF tokens; pages are role-restricted.

## Layout
- `sql/schema.sql` 12 tables (3NF), CHECKs, generated-column unique key for duplicate-reservation prevention
- `sql/seed.sql` Bengaluru sample data plus 5 months of history
- `sql/logic.sql` functions, triggers, procedures (`match_request`, `preview_matches`, `cancel_request`, `register_partner`, ...), events, views
- `sql/demo_flow.sql` full lifecycle demo, `sql/queries.sql` analytics, `sql/concurrency_demo.sql` race test
- `app/` Flask app, `templates/`, `static/` (pure SVG charts, no external libraries)
- `docs/ER_and_normalization.md`
# Food_Loop_Project
