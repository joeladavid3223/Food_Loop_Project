#!/bin/sh
# Rebuild the whole FoodLoop database. Usage: ./sql/load_all.sh   (set MYSQL_ARGS for credentials)
cd "$(dirname "$0")"
for f in schema seed logic; do mysql ${MYSQL_ARGS:--uroot} < $f.sql || exit 1; done
PY="$(pwd)/../.venv/bin/python"; [ -x "$PY" ] || PY=python3
"$PY" ../app/seed_users.py || exit 1
echo "FoodLoop loaded"
