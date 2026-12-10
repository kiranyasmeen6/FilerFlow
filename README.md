# FilerFlow: 30% milestone build

AI-assisted income tax return preparation for Pakistani taxpayers (FBR IRIS). This milestone delivers:

1. **Accounts and roles**: register / login with JWT, forgot-password reset link (email or demo mode), roles Taxpayer, Consultant, Admin; taxpayer profile (CNIC/NTN, category).
2. **Tax-year workspaces**: one per tax year (2026, 2027 and later years).
3. **Secure document vault**: upload validation (real file type and size), **AES-256-GCM encryption in the app before storage**
   in Supabase Storage, TLS to Supabase, **SHA-256 fingerprint** with a ledger entry ready for the blockchain milestone,
   on-demand integrity check.
4. **OCR and extraction**: Tesseract + OpenCV for photos and scans, direct reading for text PDFs, Word, Excel and CSV;
   field extraction for salary slips/certificates, bank statements (any Pakistani bank or wallet), withholding tax
   certificates, receipts and utility bills; a generic "label + amount" reader for anything else; review screen to
   confirm, edit, reject or add values.

**Start here: [SETUP_GUIDE.md](SETUP_GUIDE.md)** (step-by-step for VS Code on Windows/Mac).

## Project layout

```
FilerFlow/
├── SETUP_GUIDE.md            step-by-step install and run guide
├── backend/                  FastAPI + PostgreSQL
│   ├── app/
│   │   ├── main.py           app start-up, CORS, security headers, health check
│   │   ├── config.py         settings from .env
│   │   ├── models.py         database tables (ERD v2.1 entities for this milestone)
│   │   ├── schemas.py        request/response validation
│   │   ├── security.py       bcrypt passwords, JWT, role checks
│   │   ├── crypto.py         AES-256-GCM encryption, SHA-256
│   │   ├── storage.py        Supabase Storage (HTTPS) or local folder
│   │   ├── filetypes.py      upload validation by file signature
│   │   ├── routers/          auth, profile, workspaces, documents, admin endpoints
│   │   └── ocr/
│   │       ├── reader.py     PDF/image/Word/Excel/CSV -> text (OpenCV clean-up + Tesseract)
│   │       ├── parsers.py    document type detection and field extraction
│   │       └── pipeline.py   background extraction job and status changes
│   ├── scripts/              generate_keys, check_setup, create_admin, make_sample_docs, generate_dev_cert
│   ├── sql/schema.sql        reference copy of the database schema (created automatically)
│   ├── requirements.txt
│   └── .env.example
└── frontend/                 React 19 + Vite
    └── src/
        ├── pages/            Login, Register, Dashboard, Workspace, DocumentReview, Profile, Consultant, Admin, Help
        ├── components/       Layout (header, menu, text-size control), shared UI pieces
        ├── api.js            calls to the backend with the JWT
        └── styles.css        IRIS-style blue theme
```

## Data model used (from ERD v2.1)

`User`, `TaxpayerProfile`, `ConsultantProfile`, `TaxYearWorkspace`, `FinancialDocument`, `ExtractedFinancialRecord`,
`DocumentLedgerEntry`, `IntegrityCheck`, `AuditEvent` (9 of 26 entities, plus a `password_reset_tokens` support table; the rest arrive with their modules).
Two implementation details not drawn in the ERD: `users.password_hash` (local login) and
`financial_documents.extraction_summary` (JSONB with detected type, key fields, warnings and OCR text for the review page).

**Note on encryption vs. SRDS Algorithm 6.1:** the SRDS note under Algorithm 6.1 says the design relies on storage-provider
encryption at rest, while FR-7.1 and the security requirements ask for AES-256. This build follows FR-7.1 and does
application-level AES-256-GCM before upload (so Supabase only ever holds ciphertext). Update the Algorithm 6.1 note in the SRDS
to match.

## Document processing statuses

`UPLOADED -> PROCESSING -> AWAITING_REVIEW -> REVIEWED` (all values confirmed), or `FAILED` (with the reason shown and a
**Read again** button). Values the user adds by hand are kept when a document is read again.

## Known limits (be honest in the viva)

- Extraction is rule-based (regular expressions + layout cues). It works well on clear, typed documents; handwritten
  documents, very blurry photos and unusual layouts need manual correction. The ML/AI classification module comes next.
- Password-protected PDFs must be re-saved without the password first.
- Urdu text is not read (English OCR model only). Install the `urd` Tesseract language pack in a later milestone if needed.
- OCR runs one document at a time inside the API process. A job queue (Celery/RQ) is the next step for many users.
- Blockchain recording, tax calculation, wealth reconciliation, consultant review, and payments are later milestones.
- The look (blue theme, header, left menu, forms) is inspired by the IRIS portal for familiarity, but it uses
  FilerFlow's own name and logo, not FBR's emblem.
