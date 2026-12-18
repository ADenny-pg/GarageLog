#!/usr/bin/env bash
# Runs on every deploy: install packages, collect static files, update the database.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py seed_service_types
