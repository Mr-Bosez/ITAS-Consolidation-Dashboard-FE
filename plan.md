## Leave Sync Dashboard Frontend Implementation Plan

### Objective
Build a Python-based frontend dashboard that matches the provided Leave Sync Dashboard image exactly, while supporting full interactive behavior for sync controls, selection workflows, schedule settings, discrepancy notifications, and reporting.

### Chosen Stack
- Flask + Jinja2 + HTML/CSS/JS
- Reason: precise visual control needed for strict screenshot parity while keeping Python as application layer.

### Scope
- In scope:
  - Exact page layout and visual styling from screenshot
  - Fully interactive frontend behavior
  - Mock reconciliation/sync APIs in Python for realistic FE flows
- Out of scope:
  - Live production integration with ITAS and E-Leave
  - Authentication/authorization

### Build Phases
1. Foundation
- Create Flask app factory and dashboard blueprint
- Add deterministic mock data state store
- Define reconciliation rule utility and sync service

2. Static UI Parity
- Build top toolbar, scheduler strip, legend, leave matrix, KPI cards, and sync history table
- Match spacing, colors, rounded corners, and component sizes

3. Data Wiring
- Inject backend state into template for first render
- Generate calendar headers dynamically from selected month
- Bind employee rows and leave cells from payload

4. Interactions
- Select-all + per-row selection state
- Sync All and Sync Selected action handlers
- Export report action
- Scheduler time updates and active/pause toggle
- Auto-refresh polling and KPI/history live updates
- Discrepancy toast notifications for mismatch alerts

5. Quality and Verification
- Responsive behavior for smaller screens
- Keyboard navigation and aria labels
- End-to-end flow checks for each action

### Data Models
- Employee: id, name, code, avatar_color, leave_days[]
- LeaveRecord: employee_id, date, leave_type, duration, source
- Discrepancy: employee_id, date, issue, details
- SyncRun: date_time, status, records_synced, duration
- DashboardSummary: total_leaves, pending_sync, success_rate

### Python Libraries
- flask
- python-dotenv
- pydantic
- requests
- pandas
- waitress
- pytest
- pytest-flask
- ruff
- black

### Deliverables
- app/__init__.py
- app/routes/dashboard.py
- app/data/mock_data.py
- app/services/reconciliation.py
- app/services/sync_service.py
- app/templates/dashboard.html
- app/static/css/dashboard.css
- app/static/js/dashboard.js
- requirements.txt
- README.md

### Validation Checklist
- Dashboard renders with matching block layout and visual hierarchy
- Matrix headers and rows align correctly for selected month
- Sync All updates pending count and history
- Sync Selected only affects selected rows
- Scheduler updates persist and display correctly
- Discrepancy toasts appear after sync actions
- CSV export endpoint returns valid file
