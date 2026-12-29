# PG Meal Ops dashboard

This React and Vite application is the staff interface for PG Meal Ops. It connects to the Flask API and MySQL records; it does not create demo residents.

## Run locally

From this directory:

```powershell
npm install
npm run dev
```

Vite prints the local frontend URL when it starts (normally `http://localhost:5173`). The app expects the API at `http://127.0.0.1:5001/api`. Override the API with `VITE_API_BASE_URL` in `.env.local` when needed. Configure and start the API using the instructions in the repository root `README.md`.

## Commands

```powershell
npm run build
npm run lint
```
