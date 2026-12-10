# Update: consultant verification and trust (10 Dec 2026)

Consultants now prove who they are before taxpayers can see them.

## What it does
- **Consultant** (menu "My Verification"), 4 steps: identity (CNIC, name on CNIC, date of birth, mobile, city),
  professional details (qualification, ICAP / ICMA / PIPFA / ACCA / FBR income tax practitioner / Bar Council,
  membership or licence number, experience, areas of work, languages, about), document uploads (CNIC front + back,
  selfie holding CNIC, degree, at least one licence; optional experience letter), declaration and submit.
  Files are AES-256-GCM encrypted, with a SHA-256 fingerprint, like taxpayer documents.
- **Automatic checks**: CNIC format, CNIC already used by another consultant, name on CNIC vs account name, age 18+,
  same file uploaded by another consultant, expired licences, licence number on form vs uploaded licence.
- **Admin** (Admin Dashboard > "Consultant verification" tab > Review): opens each file, accepts or rejects it with a
  note, ticks a manual checklist (identity, selfie, licence confirmed on the body's register, qualification), then
  Verify / Ask for changes / Reject, or later Withdraw badge. Cannot verify until every required document is accepted,
  the checklist is ticked and no automatic check fails. The old one-click "Verify" button is gone.
- **Badge expiry**: valid until the earliest licence expiry, or one year. Consultant renews by submitting again.
- **Taxpayers** (menu "Verified Consultants"): list of verified consultants with search and filters, a public profile
  showing the FilerFlow Verified badge, what was checked, licence numbers and a link to the issuing body's site, and
  a "Check a FilerFlow ID" box (IDs look like FF-1A2B3C4D). CNIC, date of birth and files are never shown to taxpayers.
- Emails the consultant the decision if Gmail SMTP is set up.

## Files
New: backend/app/consultant_models.py, backend/app/consultant_verification.py, backend/app/routers/consultants.py,
frontend/src/consultant.css, frontend/src/components/consultant.jsx, frontend/src/pages/ConsultantVerification.jsx,
frontend/src/pages/AdminConsultants.jsx, frontend/src/pages/Consultants.jsx, docs/screenshots/17-21.
Changed: backend/app/main.py, backend/app/routers/admin.py, frontend/src/App.jsx, frontend/src/components/Layout.jsx,
frontend/src/pages/AdminHome.jsx, ConsultantHome.jsx, Register.jsx, Profile.jsx.

## Install (Windows)
1. Stop both terminals (Ctrl+C).
2. Unzip. Copy the FilerFlow folder from the zip onto C:\Users\Bilal\FilerFlow, choose "Replace the files in the destination".
3. Terminal 1:  cd C:\Users\Bilal\FilerFlow\backend; .\venv\Scripts\python.exe -m uvicorn app.main:app --reload
   The two new tables (consultant_verifications, consultant_credentials) are created automatically. No new packages.
4. Terminal 2:  cd C:\Users\Bilal\FilerFlow\frontend; npm run dev
5. Try it: register as a Tax consultant, complete My Verification and submit. Log in as admin, open
   Consultant verification > Review, accept the documents, tick the checklist, Verify. Log in as a taxpayer and open
   Verified Consultants.
Consultants verified before this update keep their badge, but are asked to upload their documents.
