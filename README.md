# PG Meal Ops

A staff dashboard and API for managing meal operations at a paying guest (PG) accommodation. The frontend is built with React and Vite; the backend is a Flask API backed by MySQL.

> **Data and deployment:** This project handles personal and payment-related data. Use a private, isolated database with synthetic data when evaluating it. Do not put resident/customer records, database exports, credentials, or logs in this repository. The application is intended for trusted local use; review and harden it before deploying to a shared or public environment.

## Features

- Resident profiles, meal preferences, and subscriptions
- Weekly menu and meal plan management
- Daily meal generation and meal lists
- Kitchen preparation counts and delivery tracking
- Payment records, absence tracking, and operational reports
- JWT-protected API endpoints and an admin account creation utility

## Technology

- Frontend: React, Vite, React Router, Axios, Recharts
- Backend: Python, Flask, MySQL Connector
- Database: MySQL 8.0+

## Requirements

- Python 3.10+
- Node.js 20.19+ or 22.12+
- MySQL 8.0+

## Local setup

### 1. Configure the database

Create a new, empty MySQL database named `pg_meal_ops` and a dedicated MySQL user with only the permissions the application needs. Never use a production database for evaluation.

From the project root, copy the example configuration and edit it locally:

```powershell
Copy-Item backend\.env.example backend\.env
```

Set the database credentials and replace `JWT_SECRET_KEY` with a unique, random secret. For example, generate one with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep `backend\.env` private; it is excluded from Git. Load the schema only into a new, empty database:

```powershell
Get-Content backend\schema.sql -Raw | mysql -h 127.0.0.1 -u root -p pg_meal_ops
```

The schema and migrations define tables only; they do not contain customer or transaction records.

### 2. Install and start the API

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python create_admin.py
python app.py
```

Create an admin account when prompted. Use a strong, unique password. The API listens on `http://127.0.0.1:5001`; the health endpoint is `http://127.0.0.1:5001/api/health`.

### 3. Install and start the frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local address printed by Vite (normally `http://localhost:5173`). The frontend connects to `http://127.0.0.1:5001/api` by default. To change it, set `VITE_API_BASE_URL` in `frontend/.env.local`.

## Development checks

```powershell
cd frontend
npm run build
npm run lint
```

## Security notes

- The API validates JWTs on its protected routes, but does not implement role-based authorization. An authenticated user can access all protected staff operations.
- Keep the API bound to localhost. Do not expose it directly to the internet or use it for real resident/payment data without a security review and appropriate deployment controls.
- Never commit `.env` files, screenshots containing real data, local databases, logs, customer records, or payment information.
- See [SECURITY.md](SECURITY.md) for reporting security issues.

## License

This project is released under the MIT License. See [LICENSE](LICENSE).
