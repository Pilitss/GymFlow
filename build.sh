#!/usr/bin/env bash
# Script de construcción para Render
set -o errexit
pip install -r requirements-prod.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
