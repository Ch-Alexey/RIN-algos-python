#!/bin/sh
set -e

# Fix ownership of mounted volumes — они могут быть созданы с root-правами
chown -R appuser:appgroup /app/staticfiles /app/uploads /app/results /app/data

gosu appuser python manage.py migrate --no-input
gosu appuser python manage.py collectstatic --no-input --clear

exec gosu appuser gunicorn config.wsgi:application \
    --bind 0.0.0.0:5000 \
    --workers 2 \
    --timeout 120
