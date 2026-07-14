# Leave Sync Dashboard (Frontend Prototype)

Python-based frontend prototype for the Leave Sync Dashboard using Flask + Jinja2, styled to closely match the provided reference layout.

## Features

- Pixel-focused enterprise dashboard layout
- Leave matrix with day headers and employee rows
- Row selection and bulk actions (Sync All, Sync Selected)
- Auto-sync schedule controls (time + active state)
- KPI cards and sync history updates
- CSV export endpoint
- Discrepancy notifications as toasts
- 30s polling for refreshed summary/history

## Project Structure

- app/__init__.py: Flask app factory
- app/routes/dashboard.py: page and API routes
- app/data/mock_data.py: in-memory dashboard dataset and state store
- app/services/reconciliation.py: mismatch detection rules
- app/services/sync_service.py: sync operations and discrepancy payloads
- app/templates/dashboard.html: main UI template
- app/static/css/dashboard.css: layout and visual tokens
- app/static/js/dashboard.js: interactivity and polling
- run.py: local dev entrypoint

## Setup

1. Create virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Run app:

```powershell
python run.py
```

4. Open:

- http://127.0.0.1:5000/dashboard

## Execute Quality Checks

Run these from the project root after activating the virtual environment:

```powershell
pytest -q
ruff check .
black --check .
```

If black reports formatting differences, apply formatting once:

```powershell
black .
```

## Notes

- Current data is deterministic mock data for prototype behavior.
- Real ITAS and E-Leave integration should replace the mock store and sync service.
- For Windows production serving, use waitress:

```powershell
waitress-serve --listen=127.0.0.1:8080 run:app
```

## Git Troubleshooting (Windows SSL Certificate)

If `git push` fails with an error like below:

```text
SSL certificate OpenSSL verify result: unable to get local issuer certificate (20)
```

set Git to use the Windows certificate store:

```powershell
git config --global http.sslBackend schannel
```

Then verify connectivity and push again:

```powershell
git ls-remote origin
git push origin main
```

Notes:
- This is safer than disabling SSL verification.
- If your network uses a corporate TLS proxy, ensure the corporate root CA is trusted in Windows.
