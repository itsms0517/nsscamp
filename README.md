# NSS Camp Trail

Offline-first Progressive Web App (PWA) for college NSS camps: QR attendance with offline sync, activity proof, officer approvals, reports, and verifiable certificates.

## Architecture

- **Frontend (`frontend/`)**: React + TypeScript + Vite PWA with Service Worker and IndexedDB offline queue.
- **Backend (`backend/`)**: Modular Django + Django REST Framework (`accounts`, `camps`, `attendance`, `activities`, `certificates`, `reports`, `audit`).
- **Database & Jobs**: PostgreSQL (SQLite supported for local dev), Redis + Celery for async PDF/image jobs, S3/Cloudflare R2 for object storage.
- **Deployment**: Docker Compose + Nginx + Gunicorn.

## Quick Start (Local Dev)

### Backend
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py runserver
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```
