# Update: M4 tax rules (Admin enters each year's rules, a second person approves)

## What is new
- Admin > **Tax rules** tab: start rules for a tax year (copied from the newest rules), type slabs and rates,
  **Check my rules** (data checks + sample results from the real engine), **Send for checking**.
- A different Admin or a **verified tax consultant** (menu "Check Tax Rules") approves or sends back.
- Approved rules are never edited; a correction is a new version and the old one is retired. Old returns keep
  their version; Form 114(1) tells the taxpayer to calculate again when newer rules exist.
- 10 new tests (34 in total). Full explanation: `docs/M4_TAX_ENGINE_GUIDE.md`.

## Files in this update
New: `backend/app/routers/tax_rules.py`, `backend/app/tax/rules_check.py`, `backend/app/db_upgrade.py`,
`backend/tests/test_tax_rules.py`, `frontend/src/pages/TaxRules.jsx`, `docs/M4_TAX_ENGINE_GUIDE.md`,
`docs/screenshots/22-24`, `UPDATE_M4_TAX_RULES.md`.
Changed: `backend/app/main.py`, `backend/app/models.py`, `backend/app/config.py`, `backend/app/routers/tax_return.py`,
`frontend/src/App.jsx`, `frontend/src/pages/AdminHome.jsx`, `frontend/src/pages/ConsultantHome.jsx`,
`frontend/src/pages/Form114.jsx`, `frontend/src/components/Layout.jsx`, `frontend/src/styles.css`, `backend/.env.example`, `CLAUDE.md`.

## How to install (Windows)
1. Stop the backend: in its terminal press **Ctrl + C**.
2. Unzip `update-m4-tax-rules.zip`. Copy the **FilerFlow** folder inside it onto your existing FilerFlow folder
   and choose **Replace the files in the destination**. (Your `.env`, uploads and `node_modules` are not touched.)
3. Start the backend again (Terminal 1):
   ```
   cd backend
   venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload
   ```
   Wait for "Application startup complete". On this first start FilerFlow adds the new columns to the
   `tax_rule_sets` table by itself; nothing to do in Supabase.
4. Run the tests (same terminal, optional; press Ctrl + C first, then start uvicorn again afterwards):
   ```
   python -m pytest tests -q
   ```
   It should say **34 passed**.
5. The frontend reloads by itself. If not, press **Ctrl + F5** in the browser.

## To try it alone (one admin)
A different person must approve. Either make a second admin (backend terminal, venv active):
```
python scripts/create_admin.py admin2@filerflow.local "Second Admin" "Admin12345"
```
or, for a demo only, add `RULES_NEED_SECOND_PERSON=false` to `backend/.env` and restart the backend.
