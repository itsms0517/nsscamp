#!/usr/bin/env bash
set -o errexit

# Build React PWA
cd frontend
npm ci
npm run build
cd ..

# Install Python deps, collect static & run migrations
pip install -r backend/requirements.txt
python backend/manage.py collectstatic --no-input
python backend/manage.py migrate
