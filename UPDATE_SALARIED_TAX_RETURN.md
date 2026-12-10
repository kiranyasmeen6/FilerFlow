# Update: salaried tax return flow (8 Dec 2026)

Adds: tax calculation for a salaried person (Tax Year 2026 and 2027), IRIS-style wealth reconciliation
(unreconciled amount), and a printable Form 114(1) laid out like IRIS with field codes.

## Files in this update
backend/app/models.py, backend/app/main.py, backend/app/schemas.py, backend/app/routers/workspaces.py,
backend/app/routers/tax_return.py (new), backend/app/tax/ (new folder), backend/tests/ (new),
backend/requirements.txt, frontend/src/App.jsx, frontend/src/styles.css, frontend/src/components/ui.jsx,
frontend/src/components/Layout.jsx, frontend/src/pages/Workspace.jsx, Dashboard.jsx, AdminHome.jsx,
TaxReturn.jsx (new), Form114.jsx (new), CLAUDE.md, docs/screenshots/12-15.

## Install (Windows)
1. Stop both terminals (Ctrl+C).
2. Unzip, copy the FilerFlow folder from the zip onto your FilerFlow folder, choose "Replace the files in the destination".
3. Terminal 1:  cd backend   then   venv\Scripts\Activate.ps1   then   pip install -r requirements.txt   then   uvicorn app.main:app --reload
   Wait for "Added 2 tax rule set(s)" (first time only) and "Application startup complete". New tables are created automatically.
4. Terminal 2:  cd frontend   then   npm run dev
5. Open http://localhost:5173, open a tax year, press "Prepare tax return".
Optional test:  in Terminal 1 (backend, venv active):  python -m pytest tests -q   -> 16 passed
