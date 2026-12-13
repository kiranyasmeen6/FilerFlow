# CLAUDE.md: FilerFlow

This file gives Claude (and any new team member) the full context of the FilerFlow project: what it is, what has been
decided, how the code is built and run, what is done and what is left. Read it before you change anything.

Last updated: 13 Dec 2026 (M4 Admin tax-rules entry with second-person approval; earlier: after the 30% milestone build, the blue UI update, the bank-detection fix, the
forgot-password and Gmail email setup, and the salaried tax return flow: calculation, reconciliation, Form 114(1)).

---

## 1. Project at a glance

| Item | Value |
|---|---|
| Name | **FilerFlow: AI-Assisted Tax Preparation and Reconciliation Platform for Pakistan** |
| Type | Final Year Project (FYP), web-based, BS Artificial Intelligence, session 2023-2027 |
| University | COMSATS University Islamabad, Wah Campus, Department of Computer Sciences |
| Supervisor | Dr. Muhammad Wasif Nisar |
| Team (2 members) | Student 1: Manahil Mirza (FA23-BAI-011). Student 2: Kiran Yasmeen (FA23-BAI-037) |
| Similar earlier FYP | "Tax Copilot" (departmental) |
| Source documents | `FilerFlow_SRDs.docx` (SRDS, design baseline v2.1), `Revised FYP_Proposal.docx` |
| Current milestone | 30% (7th semester): one major use case with a complete interface, not counting login/logout |
| Next milestone | 90% (8th semester internal viva): all use cases, running per SRDS diagrams, initial FYP report, **deployed online** on a free or paid host |

### What FilerFlow does
A web app that helps Pakistani individual taxpayers prepare their income tax return for the **FBR IRIS** portal:

1. The taxpayer registers, sets up a profile and opens a workspace for a tax year.
2. They upload financial documents (salary slips/certificates, bank statements, receipts, bills, tax certificates).
   Files are **encrypted (AES-256)** and stored in Supabase Storage. A **SHA-256 fingerprint** is recorded on a
   **blockchain ledger** (fingerprint only, never the document).
3. **OCR + extraction** reads the values. The taxpayer reviews and corrects them next to the original document.
4. **AI classification** labels each record Income, Business expense or Personal expense with a confidence score.
   Low-confidence items are flagged, and every record needs human confirmation before it counts.
5. A **deterministic, versioned tax-rules engine** (not AI) calculates tax from verified records only, with a
   step-by-step breakdown, and maps values to IRIS return fields and FBR codes.
6. **Wealth statement reconciliation** finds and explains mismatches (assets, liabilities, income, expenses).
7. Optionally a **verified tax consultant** reviews shared items, comments and records Approve or Changes Required.
   Consultants can never edit taxpayer data.
8. A filing-readiness check blocks on any open issue. The taxpayer gives **final approval** of the exact return version.
9. The taxpayer **pays a service fee** (sandbox). Structured return data unlocks only after approval and payment.
10. The taxpayer (or an authorized consultant) types the data into IRIS **manually**. FilerFlow never files with FBR.

**Problem it solves:** IRIS needs knowledge of forms, FBR codes and wealth reconciliation. One wealth-statement
mistake can get a return rejected, so people hand sensitive documents to consultants who re-key data by hand for
100+ clients a season, with no guarantee the data is safe.

**Three new functionalities vs Tax Copilot:** (1) AI classification of mixed financial documents with
confidence-based human verification; (2) wealth-statement reconciliation across tax years that explains
inconsistencies; (3) deterministic, versioned tax rules and return-mapping engine producing structured return data.

**Revenue model:** taxpayer pays a service fee to the platform; the platform pays the consultant per case.

### Scope
- **In scope:** users and tax years; upload, OCR and extraction; AI classification with confidence and manual
  review; deterministic tax calculation and return-field mapping; wealth statement and reconciliation; consultant
  review; encrypted vault with blockchain verification; payments and revenue (sandbox only).
- **Out of scope:** automatic filing to IRIS, tax/legal advice, filing on the user's behalf, mobile apps, real
  money, non-individual taxpayers (companies/AOPs), taxes other than income tax.

### Users and roles
| Role | Does | Limits |
|---|---|---|
| **Taxpayer** (salaried, freelancer, small business individual) | Owns workspaces, uploads, verifies data, resolves discrepancies, pays, approves, enters data into IRIS | Sees only their own data |
| **Tax Consultant** | Registers, gets verified by Admin, reviews only what a taxpayer shares, comments, records a decision | Cannot edit taxpayer data; access is revocable |
| **Administrator** | Verifies/rejects consultants, manages and suspends accounts, views audit log, marks consultant payouts Paid, **enters each year's tax rules** | Cannot read document contents; cannot self-register on the website |
| External: Payment gateway (sandbox), Blockchain ledger (hashes only), FBR IRIS (manual entry only) | | |

Target audience is **everyone aged 18 and above**, so the UI must stay simple, plain-language and accessible
(there is a text-size control in the header for older users).

---

## 2. The 8 modules (M1 to M8) and who owns them

The proposal text says "six modules" but lists eight. Eight is correct.

| Module | Owner |
|---|---|
| M1 Taxpayer Profile and Tax Year Management | Student 1 (Manahil) |
| M2 Document Ingestion and Financial Data Extraction (OCR) | Student 1 |
| M3 AI-Based Financial Classification | Student 1 |
| M7 Secure Document Vault and Blockchain Audit | Student 1 |
| M4 Deterministic Tax Rules and Return Mapping | Student 2 (Kiran) |
| M5 Wealth Statement and Reconciliation | Student 2 |
| M6 Consultant Collaboration and Filing Readiness | Student 2 |
| M8 Payments and Revenue Management | Student 2 |

The SRDS has 68 use cases (UC-01 to UC-68) grouped under these modules, and 8 algorithms (6.1 to 6.8).

---

## 3. Decisions made with the user (these override the SRDS where they differ)

| # | Decision | Notes |
|---|---|---|
| 1 | **Tax years:** support **2026 and 2027 first, then every later year**. | `MIN_TAX_YEAR=2026`. Pakistani tax year N runs 1 Jul (N-1) to 30 Jun N. Workspaces are offered from 2026 up to next year. |
| 2 | **Tax rules are entered by the Admin each year**, manually. The Admin is not a tax expert; they just type in the new slabs/rates from the official source (Finance Act / FBR). | SRDS contradicts itself here (FR-9.2 vs Actors table). Follow this decision. Rules are data (versioned `TaxRuleSet` by tax year with effective dates and approval status), never code changes. Recommended: someone (e.g. a verified consultant) checks entered values before they go live, since a typo affects every taxpayer. |
| 3 | **Encryption follows the SRDS requirements (FR-7.1):** the app itself encrypts every document with **AES-256** before storing it in Supabase, TLS in transit, SHA-256 fingerprint on the blockchain. | The note under SRDS Algorithm 6.1 (and 6.8) says "relies on storage-provider encryption, no application-level encryption". That note is wrong and must be updated in the SRDS. |
| 4 | **AI training data: synthetic data is allowed.** Generate realistic Pakistani bank statements, salary slips, utility bills with labels; test on a small set of real, anonymized team documents. | Document in the SRDS how the data was generated and its limits. |
| 5 | **Reconciliation should work like IRIS**: opening net assets + income and inflows - personal expenses and outflows = closing net assets; the "unreconciled amount" must be zero before filing. | The user asked to "check every type of mistake". For the SRDS, list specific checks: unreconciled amount is zero; tax calculated matches the year's rules; withholding tax credits match documents; assets and liabilities match last year's closing figures; mandatory fields filled. |
| 6 | **30% milestone scope**: M1 accounts/roles + tax-year workspace + M2/M7 document upload and secure vault + basic OCR extraction. Major use case shown = **UC-12 Upload Financial Document** with its included use cases. | Tax calculation, AI classification, reconciliation, consultant review, payments and real blockchain writes are later milestones. |
| 7 | **Frontend looks like the official IRIS portal** (layout, header, left menu, label-left forms, blue colours) but uses **FilerFlow's own name and logo**, never the FBR emblem. | First built in IRIS green, then switched to **IRIS-style navy/blue with a gold accent** at the user's request. |
| 8 | **Remove the footer disclaimer line.** Footer now: "© 2026 FilerFlow \| Income Tax Return Preparation Assistant". | Note: SRDS security NFR still asks for a "preparation tool, not tax advice" disclaimer somewhere in the system. Keep that in mind (e.g. Help page or terms), but not in the footer. |
| 9 | **Accept all document types** and extract data from any of them (salary slip, any bank statement, etc.). | Implemented with type-specific parsers plus a generic "label + amount" reader so no document is rejected. |
| 10 | **Development in VS Code on Windows**, with a step-by-step setup guide. | See `SETUP_GUIDE.md`. |
| 11 | **Forgot password**: one-time reset link, 30-minute expiry, emailed via **Gmail SMTP with an App Password**; demo mode shows the link on screen when email is not configured. | Only the project owner sets this up once in `backend/.env`; taxpayers do nothing. Reset emails go from that Gmail to whatever address the user registered with. Gmail limit is about 500 emails/day. |
| 13 | **30% demo extended to a complete salaried flow** (8 Dec 2026): the committee wants to see the basic end-to-end flow, so for a **salaried person only**: documents → checked values → tax calculation → IRIS-style wealth reconciliation (unreconciled amount) → **Form 114(1)** view laid out like IRIS with field codes, printable, so values can be typed into the real IRIS. | No payments, consultant review, AI classification or blockchain in this step. Rules TY2026 + TY2027 are seeded as APPROVED data; Admin can view them (editing UI is later). |
| 14 | **Automatic mode** (9 Dec 2026): the taxpayer only uploads; FilerFlow uses every value it read (no value-by-value "Correct" clicks) and one button **Prepare my Form 114(1)** gives the form. | Values with confidence ≥ `AUTO_ACCEPT_CONFIDENCE` (0.6) are marked VERIFIED with `auto_verified`; documents whose own sums pass become REVIEWED ("Read and checked"), others AWAITING_REVIEW ("worth a look") but are **still used**. Only REJECTED ("Not needed") values are left out. Documents outside the workspace's tax year are skipped with a note. Monthly slips are made yearly (×12/months) when no annual certificate exists; a certificate wins over slips. One closing balance per bank account (latest statement). Household expenses are worked out automatically to make the unreconciled amount 0 (`auto_balance_expenses`, default on, shown as a note). Values the taxpayer types are kept (`_manual` list in the draft). **SRDS change:** "every record needs human confirmation" becomes "the taxpayer confirms once, on the final form" — update the SRDS (FR-2.5 / Algorithm 6.1 / M4 rule "only verified records"). |
| 15 | **IRIS-style tax lookup by CNIC = simulated** (9 Dec 2026). IRIS fills withholding tax from FBR's own data (agents' statements against the CNIC); FilerFlow has no access, so a demo table `fbr_withholding_demo` (seeded in `app/tax/fbr_demo.py` for test CNIC 61101-2345678-9 and 35202-1234567-1) stands in for it. "Fetch tax deducted on my CNIC" copies rows into `fetched_withholdings`; also done automatically by "Prepare my Form 114(1)". Fetched taxes win over certificates for the same section (no double counting). Always labelled **demo**. | Endpoints `GET /workspaces/{id}/withholding`, `POST /workspaces/{id}/withholding/fetch`; audit `WITHHOLDING_FETCHED`. Uploading certificates still works. |
| 16 | **Demo FBR lookup removed from the app** (9 Dec 2026, owner's decision). The owner does not want sample tax data. The "Tax deducted on your CNIC" panel is replaced by a panel listing the certificates to upload: the mobile tax certificate (u/s 236) for every SIM registered on the CNIC (check SIMs by SMS-ing the CNIC to 668, PTA), the employer 149 certificate, the bank 151 certificate and electricity bills. "Prepare my Form 114(1)" no longer fetches demo rows and clears any rows fetched earlier. If no 236 tax is found, a note asks for the SIM certificates. | The demo table, endpoints and seed are still in the backend but unused by the UI. Never add invented rows for a real person's CNIC. |
| 17 | **IRIS layout + questions first** (10 Dec 2026, owner sent screenshots of a real IRIS salaried return). The return page and Form 114(1) use the IRIS left menu: Employment (Salary, Tax Deductions), Tax Chargeable / Payments (Allowances, Reductions and Credits; Withholding Tax; Computations), 116 - Wealth Statement (Personal Assets / Liabilities; Reconciliation of Net Assets), with IRIS columns and codes (1000/1009/1049/1010/1008/1059/1089/1099; 640000, 64020004 salary u/s 149, 64000101 final, 64000102, 64000103; 9009/9309/9329; 9000/9100/920000/9231822/923184/9200/923198/92101/9201/9210 or 9203; 7012 cash in hand, 7030 bank accounts, 7009, 7013, 7014, 7019, 7021, 7029, 703001; 703002/703003, inflows 7049 = 7031-7037 + 7088 family contribution, outflows 7099 = 7089 (7087 household) + 7098 + 7091, 703000). Engine `build_form` returns pages → blocks → rows with `values` per column; `components/IrisForm.jsx` renders them (old saved returns still show via `normaliseForm`). Personal expenses are one IRIS line (7087); the old detail fields are an optional break-down. Mobile / SIM tax (236) removed for now: 236 certificates are skipped with a note. Before preparing, the taxpayer answers yes/no questions (`components/Questions.jsx`, `GET/PUT /workspaces/{id}/return/questions`, stored as `_q` in the draft; a fresh answer beats an earlier manual edit) about last year's net assets, loans taken / owed / repaid, gifts in / out, inheritance, foreign remittance, family contribution, known household spending (else auto-balance), sale of assets, Zakat and other assets. | New input keys: salary_arrears, inflow_loan_received, inflow_asset_sale, inflow_inheritance, outflow_loan_repaid, asset_others_name. Audit `RETURN_QUESTIONS_ANSWERED`. |
| 18 | **One session per browser + idle logout, bilingual questions** (10 Dec 2026). The login token moved from sessionStorage to localStorage so all tabs share one login (like IRIS); a `storage` listener in `auth.jsx` makes every tab follow a login (reload as the new person) or logout (go to Login with a note). After 15 minutes with no activity in any tab (`IDLE_MINUTES`, last activity in localStorage) the user is logged out; a warning with "Stay logged in" appears 2 minutes before; a stale session found on opening the site is ended at once. Logout reasons show on the Login page (sessionStorage). The questions before the form show English and Urdu together. | Frontend only: api.js, auth.jsx, Login.jsx, Questions.jsx, Workspace.jsx, styles.css. |
| 19 | **English / Urdu switch, Next / Back on every step, consultant checks** (10 Dec 2026). Like IRIS, the person chooses English or اردو at the top of every page (`i18n.jsx`: `LangProvider`, `useLang().t(en, ur)`, `tr()` outside React; choice in localStorage `filerflow_lang`, all tabs follow). Only the chosen language is shown (replaces decision 18's side-by-side text). Layout stays left-to-right; Urdu text uses an Urdu font and `unicode-bidi: plaintext`. IRIS field names and codes stay in English, as in IRIS. Every step has a Next / Back bar at the bottom (`StepNav`): the questions are one per screen (Next needs Yes/No, and an amount for Yes), the 7 IRIS pages of the tax return (last page: Calculate and prepare), Form 114(1) pages, and the 4 consultant verification steps. Consultant verification: Next and the step buttons are blocked until the step is complete; each empty field gets a red "Please fill this first" message (`FormRow error`); office address, languages and About you are now required; CNIC must have 13 digits and mobile 10 to 13; step 3 needs every required document uploaded. | Frontend only: i18n.jsx (new), main.jsx, auth.jsx, Layout.jsx, ui.jsx, Questions.jsx, IrisForm.jsx, AuthShell.jsx, Login.jsx, Register.jsx, Dashboard.jsx, Workspace.jsx, TaxReturn.jsx, Form114.jsx, ConsultantVerification.jsx, Help.jsx, styles.css. |
| 20 | **Consultant-style automatic balancing of the wealth statement** (10 Dec 2026). New inputs `auto_reconcile` (default on) and `surplus_to` (`expenses` or `cash`). After the person's own values, if the unreconciled amount is still not 0 the engine balances it on the correct side, like a tax consultant: income more than spending + asset growth (positive) goes to household expenses 7087 (or cash in hand 7012 if the person chooses "I saved this money"); assets more than income explains (negative) is recorded as a gift received 7037 with a warning to keep it only if a family member really gave it and to keep proof. Every change is listed in `reconciliation.adjustments` (field, code, amount, reason), shown in a purple "FilerFlow balanced your wealth statement" box on the tax return and Form 114(1), and noted on the IRIS rows. The person can switch expenses/cash or turn it off. The older `auto_balance_expenses` (person does not know their spending) still runs first. | engine.py, tests/test_tax_engine.py (3 new tests, 20 pass), TaxReturn.jsx, Form114.jsx, styles.css. |
| 21 | **Salaried tax treated like a consultant + minimal screens** (10 Dec 2026). New input `assume_tax_deducted` (default on). A salaried person is paid after tax, so when the documents show no salary tax deducted the engine uses the tax due on the salary as deducted u/s 149 (64020004); a shortfall of at most Rs 1,000 or 5% (rounding / missing months on slips) is closed the same way; bank profit tax missing is taken as deducted u/s 151 at the final rate. Each is listed in `summary.tax_assumed` with the reason and shown as an info note. A bigger real under-deduction stays payable with a SALARY_UNDER_DEDUCTED warning explaining it. Screens simplified: a blue "What to do now" box with one button on Dashboard and Tax Year page (upload → questions → prepare → open form); Tax Year page is 3 numbered steps (upload, questions, form) with the document list folded; Form 114(1) opens with a big result card (Nothing to pay / Refund / Tax to pay) and "What FilerFlow worked out for you"; "Good to know" is folded; the "Coming in next release" menu was removed. | engine.py, tests (23 pass), Workspace.jsx, Dashboard.jsx, Form114.jsx, Layout.jsx, styles.css. |
| 22 | **M4 tax rules entered by Admin with a second-person check** (13 Dec 2026). Admin > Tax rules: start a DRAFT for a tax year (copy of the newest rules), type only "to" and "rate %" per slab ("from" and fixed tax worked out), surcharge, medical exemption %, bank final rate %, official source, change note; **Check my rules** validates and shows sample results from the real engine vs the version in use (or last year). Lifecycle DRAFT → SUBMITTED → APPROVED → RETIRED; checker (a different Admin or a verified consultant, menu "Check Tax Rules") approves with a confirm tick or sends back with a note. Approved rules are never edited; approving retires the previous version; old returns keep their rule_set_id and Form 114(1) shows "rules updated, calculate again". `RULES_NEED_SECOND_PERSON` (default true; false only for a one-person demo). Module map: tax side (rules, calculation, `assume_tax_deducted`, IRIS mapping) = M4; wealth side (reconciliation, `auto_balance_expenses`, `auto_reconcile`, questions) = M5; both Student 2. | routers/tax_rules.py, tax/rules_check.py, db_upgrade.py (ALTER TYPE/ADD COLUMN IF NOT EXISTS at start-up), models.py, config.py, main.py, tax_return.py (old GET /tax-rules moved), tests/test_tax_rules.py (34 tests pass), pages/TaxRules.jsx, AdminHome, ConsultantHome, Layout, App, Form114, styles.css, docs/M4_TAX_ENGINE_GUIDE.md. Audit TAX_RULES_*. |
| 12 | Admin has **no separate login page**: created by script, logs in on the normal login page and lands on the Admin dashboard. | `python scripts/create_admin.py <email> "<name>" "<password>"` |

### Still open (not yet answered by the team)
- Exactly which taxpayer categories the tax engine will support (the profile already offers: Salaried individual,
  Business individual, Salaried and business, Other individual).
- Which classification model (Hugging Face transformer vs scikit-learn) and how the 85% accuracy targets are measured.
- Format of the "structured return data" export (JSON, CSV, PDF laid out like IRIS, or a copy screen).
- Payment sandbox choice (Stripe, Safepay, JazzCash/Easypaisa test mode), the service fee, and the consultant's share.
- Blockchain network: local Hardhat only, or a public testnet (Sepolia / Polygon Amoy). The final deployment must be
  online, so a local chain will not be reachable there.
- Whether Supabase Auth is used (SRDS Sequence 1 and ERD `auth_provider_id` suggest it; the build uses local
  bcrypt + JWT and keeps `auth_provider_id` as a UUID column).
- Hosting for the 8th-semester deployment (Render / Railway suggested for backend, they provide HTTPS).
- Exact reconciliation formula, tolerance and business rules (SRDS says "not approved yet").

---

## 4. SRDS issues to fix in the document (from the document review)

Full review: "FilerFlow FYP document review" (Claude Doc, https://claude.ai/artifact/7muanrNfPWTdjLw4gX9ae6).

- **Missing pseudocode:** Algorithm 6.1 jumps from step 8 to the end of step 14 (steps 9 to 14 screenshot never
  pasted). Algorithm 6.7 stops mid-sentence at step 10.3 ("Permit read access only to the").
- **Blurry images:** Class diagram (5.4), ERD (5.5), Flowchart 6.7 are unreadable in detail; Sequences 9 and 15
  barely readable. The user later shared a clear ERD (26 entities) and a clear class diagram (11 packages) as
  separate images: put high-resolution / .drawio versions into the SRDS.
- **Contradictions:** encryption (see decision 3); who manages tax rules (decision 2); consultant review mandatory
  in proposal vs optional in SRDS (SRDS is right: optional); proposal says six modules but lists eight; payment
  statuses (FR-8.3 pending/paid/failed/refund vs State Machine 6 PENDING/PROCESSING/SUCCESSFUL/FAILED); payout
  statuses (UC-60 pending/paid/failed vs State Machine 7 PENDING/PAID); Admin primary vs secondary actor;
  classification sub-categories (FR-3.1) not in the design; FR-7.4 tamper "notification" vs manual-only check;
  FR-3.4 "feedback" never used in the design.
- **Slips:** cover says "FIREFLOW" instead of FilerFlow; mixed baselines v1.1 / v2.1; algorithm cross-references
  numbered 5.6.x while sections are 6.x; inconsistent sequence titles; List of Figures does not match body
  (5.18, 5.19/5.20, flowcharts missing); two "4.3.2" headings; module sections ordered M6, M8, M7; Table 6.1
  columns misaligned; typos "FBRinteracton", "verificsation", FR-8.2 "payment made by the consultant" (should be
  to); proposal says platform "Windows" while SRDS says Windows/Linux; Context diagram says "mobile-first"
  (use "responsive").
- Also add to the SRDS: tax-year scope (2026, 2027 and later), how the Admin adds a new year's rules and who checks
  them, the reconciliation checks list, synthetic training-data approach, and password reset (FR-1.5) via email.

---

## 5. Key rules from the SRDS (follow these in all future code)

- **AI never decides tax.** Tax uses only deterministic, approved, versioned rules. Same input + same rule version =
  same output. Record the rule version used for every calculation. Never invent slabs, rates or formulas.
- **Only verified records** are used for tax calculation. High AI confidence does not auto-verify a record.
  AI predictions (`ClassificationResult`) and human decisions (`ClassificationReview`: CONFIRMED / CORRECTED) are
  stored separately. The confidence threshold is configurable.
- **Nothing is changed silently.** Reconciliation never alters financial facts; missing info is requested, not
  treated as zero. Every unresolved reconciliation or readiness issue blocks filing readiness.
- **Return lifecycle:** DRAFT → PROCESSING → VALIDATED → READY_FOR_APPROVAL → APPROVED. Each calculation creates a
  new `PreparedTaxReturn` version; never overwrite. Calculation and mapping use the same `TaxRuleSet` version.
  Missing mappings are reported, not invented. Final approval references the exact return version.
- **Structured return data** is released only when final taxpayer approval **and** successful payment both exist.
- **Consultant access** needs all three: consultant verified, case accepted, and active taxpayer authorization of
  the shared scope. Enforced in the backend on every request. Revocation must stop access immediately.
  Case states: REQUESTED, ACCEPTED, UNDER_REVIEW, APPROVED / CHANGES_REQUIRED (or DECLINED, CANCELLED, REVOKED, CLOSED).
- **Payouts:** at most one `ConsultantPayout` per case, created PENDING on the first persisted decision (APPROVE or
  CHANGES_REQUIRED). Re-reviews never create another. Admin marks it PAID manually. Consultant APPROVE is not the
  taxpayer's final approval.
- **Integrity verification** is started manually (no background job). Results: MATCH, MISMATCH,
  LEDGER_ENTRY_MISSING, ERROR. Hash is computed on the original uploaded bytes. Never overwrite the ledger record.
- **Ledger failure** must not stop OCR/extraction; the ledger entry stays PENDING and is retried.
- **Security NFRs:** hashed and salted passwords, expiring tokens, role-based access (taxpayer: own data;
  consultant: shared items only; admin: no document contents), AES-256 at rest + TLS in transit, only hashes on
  chain, audit log of document access and reviews, upload validation, input validation, secrets in environment
  variables, automatic DB backups, "preparation not tax advice" disclaimer, Pakistan data-protection compliance.
- **Performance NFRs:** pages < 3 s; upload + encrypt of ≤10 MB < 10 s; OCR + classification of ≤10 pages < 60 s
  with status updates; tax calc + mapping < 5 s; reconciliation < 10 s; blockchain record/verify < 30 s (testnet);
  50 concurrent users; ≥85% field extraction accuracy and ≥85% classification accuracy.
- **Quality:** 99% availability in filing season; rules unit-tested with known cases; AI isolated in a service layer;
  every module's API testable with Postman; OCR/AI run as background jobs; every value traceable to its document.

---

## 6. Tech stack

**Planned (proposal/SRDS):** Python, JavaScript, HTML, CSS, FastAPI, React.js, PostgreSQL, Supabase Storage,
Tesseract OCR, OpenCV, PyTorch, scikit-learn, Hugging Face Transformers, Solidity, Hardhat, ethers.js, web3.py,
Python `cryptography` (AES-256, SHA-256), payment gateway sandbox, Postman, Git, GitHub. Server: Windows/Linux,
Python 3.10+, Node 18+.

**Actually used in the 30% build:**

| Part | Tech (pinned versions in `requirements.txt` / `package.json`) |
|---|---|
| Backend | Python 3.12/3.13, FastAPI 0.165, Uvicorn, SQLAlchemy 2.1, psycopg2, Pydantic 2 + pydantic-settings, PyJWT, bcrypt, python-multipart, cryptography, httpx |
| OCR / reading | pytesseract + Tesseract 5, opencv-python-headless, numpy, pillow, pdfplumber, pypdfium2, python-docx, openpyxl |
| Database | PostgreSQL on Supabase (Session pooler, `sslmode=require`), or local PostgreSQL 16/17 |
| File storage | Supabase Storage private bucket `filerflow-documents` (via HTTPS REST with the secret key), or local folder |
| Frontend | React 19, React Router 7, Vite 7 (`@vitejs/plugin-react`), plain CSS (no UI library) |
| Email | SMTP with STARTTLS (Gmail App Password) |

---

## 7. Repository layout

The shared project folder holds:
```
/mnt/project-files/
├── FilerFlow_SRDs.docx, Revised FYP_Proposal.docx    FYP documents
└── FilerFlow-30pct/
    ├── CLAUDE.md                     this file
    ├── FilerFlow.zip                 full project (latest, includes all updates below)
    ├── SETUP_GUIDE.md                copy of the setup guide
    ├── source/                       unzipped full source (same as the zip)
    ├── ui-update-blue.zip (+ folder) blue theme update: 4 frontend files
    └── update-bank-fix-and-forgot-password.zip   bank detection fix + forgot password (14 files)
```

Project source (`FilerFlow/`):
```
FilerFlow/
├── README.md, SETUP_GUIDE.md
├── .gitignore                       excludes backend/venv, backend/.env, storage_local, certs, sample_docs, node_modules, dist, frontend/.env
├── .vscode/                         launch.json ("FilerFlow API (debug)" via debugpy + uvicorn), recommended extensions
├── docs/screenshots/                01_login, 03_dashboard, 05_workspace, 06_review_salary, 08_review_bank, 09_profile, 11_mobile_login
├── backend/
│   ├── app/
│   │   ├── main.py        start-up (checks key, create_all tables, marks interrupted jobs FAILED, storage + Tesseract check), CORS, security headers, /api/health
│   │   ├── config.py      Settings from .env (pydantic-settings)
│   │   ├── database.py    SQLAlchemy engine/session, get_db
│   │   ├── models.py      tables (see section 9)
│   │   ├── schemas.py     request/response models, TAXPAYER_CATEGORIES, password strength rule
│   │   ├── security.py    bcrypt, JWT (HS256), get_current_user, require_roles
│   │   ├── crypto.py      AES-256-GCM encrypt/decrypt, SHA-256
│   │   ├── storage.py     SupabaseStorage / LocalStorage (only ciphertext stored)
│   │   ├── filetypes.py   detect real file type from bytes (magic numbers)
│   │   ├── taxyear.py     tax year helpers (1 Jul - 30 Jun), allowed years
│   │   ├── audit.py       log_event()
│   │   ├── emailer.py     SMTP send_email(), email_configured()
│   │   ├── routers/       auth, profile, workspaces, documents, admin
│   │   └── ocr/
│   │       ├── reader.py    PDF/image/Word/Excel/CSV → text (OpenCV clean-up, deskew, orientation, Tesseract; lock + 180 s timeout)
│   │       ├── parsers.py   document type detection + field extraction (rule-based regex + layout cues)
│   │       └── pipeline.py  background extraction job and status changes, DOCUMENT_TYPES
│   ├── scripts/           generate_keys, check_setup, create_admin, make_sample_docs, generate_dev_cert
│   ├── sql/schema.sql     reference pg_dump (NOT run manually; does not yet include password_reset_tokens)
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── vite.config.js     dev server on 5173, proxies /api → VITE_API_PROXY (default http://localhost:8000)
    ├── .env.example       VITE_API_PROXY, VITE_API_BASE (full backend URL when deployed separately)
    ├── public/favicon.svg FilerFlow seal logo (gold + blue)
    └── src/
        ├── main.jsx, App.jsx (routes), auth.jsx (auth context), api.js (fetch wrapper, JWT in sessionStorage 'filerflow_token')
        ├── components/    Layout.jsx (header, left menu, text-size control, footer), ui.jsx
        ├── pages/         AuthShell, Login, Register, ForgotPassword, ResetPassword, Dashboard, Workspace,
        │                  DocumentReview, Profile, ConsultantHome, AdminHome, Help
        └── styles.css     IRIS-style blue theme (CSS variables in :root)
```

---

## 8. Architecture

React SPA → `/api/...` (Vite proxy in dev) → single FastAPI backend (modules are logical components, not
microservices) → PostgreSQL + Supabase Storage. OCR runs as a FastAPI `BackgroundTasks` job in the API process,
one document at a time. Future: blockchain via Hardhat/Solidity + web3.py, payment sandbox, job queue (Celery/RQ).

### Upload pipeline (UC-12, implements Algorithm 6.1)
1. Taxpayer-only; workspace must be owned and OPEN; `document_type` in DOCUMENT_TYPES
   (AUTO, SALARY_SLIP, BANK_STATEMENT, TAX_CERTIFICATE, RECEIPT_BILL, OTHER).
2. Validate (UC-13): not empty, ≤ `MAX_UPLOAD_MB` (10), real type by magic bytes: PDF, PNG, JPG, TIFF, BMP, WEBP,
   DOCX, XLSX, CSV/TXT. Errors 413 / 415.
3. SHA-256 of the **original bytes** (UC-65). Same file twice in a workspace → 409.
4. AES-256-GCM encrypt (UC-64) and upload to `<taxpayer_id>/<tax_year>/<document_id>.enc` (UC-63).
   Stored format: `b"FFE1" | 12-byte nonce | ciphertext + 16-byte tag`; document_id bytes are the associated data,
   so a file copied onto another record fails to decrypt.
5. Create `FinancialDocument` (UPLOADED) + `DocumentLedgerEntry` (status PENDING, network "not-configured") +
   audit event `DOCUMENT_UPLOADED` (UC-66 placeholder until the blockchain milestone).
6. Background extraction (UC-14): `UPLOADED → PROCESSING → AWAITING_REVIEW → REVIEWED` (all values confirmed) or
   `FAILED` with a reason and a **Read again** button. Values the user added by hand are kept on re-read.
   On server restart, documents stuck in UPLOADED/PROCESSING are marked FAILED ("press Retry").
   Note: SRDS also has an EXTRACTED state and REVIEW_COMPLETED; the build uses AWAITING_REVIEW / REVIEWED.

### Extraction (rule-based for now; ML classification is M3, later)
- Salary slips/certificates: employer, employee, period, earnings, deductions, tax, net pay.
- Bank statements (any Pakistani bank or wallet): bank, account, IBAN, period, opening/closing balance, every
  transaction row with direction (credit/debit) and tags (salary, profit, WHT 236P/231A/151 etc.). A balance check
  warns if opening + credits - debits ≠ closing.
- Withholding tax certificates: tax deducted, section, amount. Receipts/invoices/utility bills: total, taxes, dates.
- Anything else: every "label ... amount" line.
- **Bank detection order (fixed 3 Dec 2026):** (1) 4-letter bank code inside the account holder's IBAN
  (e.g. `PK15FAYS...` = Faysal), (2) bank website domain in header/footer (e.g. faysalbank.com), (3) bank name,
  with statement-header mentions weighted 5x over transaction descriptions; short tokens like "UBL" use word
  boundaries. Bug before: a Faysal statement showed UBL because a transaction description mentioned UBL.
- **Balance fix:** "Closing balance as on: Jun 30, 2025" used to read "30" from the date as the amount. Dates are
  now blanked before amount matching, and the next line is checked (where 43,172.04 was).

---

## 9. Data model (built so far)

From ERD v2.1 (26 entities in total), **9 implemented** plus one support table:
`users`, `taxpayer_profiles`, `consultant_profiles`, `tax_year_workspaces`, `financial_documents`,
`extracted_financial_records`, `document_ledger_entries`, `integrity_checks`, `audit_events`, and
`password_reset_tokens` (support table, stores only SHA-256 of the token, `expires_at`, `used_at`).

Not in the ERD but added: `users.password_hash` (local login) and `financial_documents.extraction_summary`
(JSONB: detected type, key fields, warnings, OCR text for the review page).

Enums: `UserRole` TAXPAYER/CONSULTANT/ADMIN; `AccountStatus` ACTIVE/SUSPENDED; `VerificationStatus`
PENDING/VERIFIED/REJECTED; `WorkspaceStatus` OPEN/ARCHIVED; `ProcessingStatus` UPLOADED/PROCESSING/AWAITING_REVIEW/
REVIEWED/FAILED; `RecordVerification` UNVERIFIED/VERIFIED/REJECTED; `LedgerStatus` PENDING/RECORDED/FAILED;
`IntegrityStatus` MATCH/MISMATCH/ERROR (SRDS also wants LEDGER_ENTRY_MISSING; add with the blockchain).

Amounts: `Numeric(18,2)`, currency default PKR. All IDs are UUIDs. Tables are created automatically by
`Base.metadata.create_all` on startup (no migrations tool yet; adding Alembic is sensible before schema changes
to existing tables).

Still to add for later modules (from ERD/class diagram): TaxRuleSet (versioned, with approval status and effective
dates), ClassificationResult, ClassificationReview, PreparedTaxReturn (versions), return-field mappings,
WealthStatement, ReconciliationIssue, ReadinessCheck, ReturnApproval, ConsultantCase, sharing scope/access,
comments, ConsultantDecision, ConsultantPayout, Payment, blockchain ledger fields filled in.

---

## 10. API (prefix `/api`, Swagger at http://localhost:8000/docs)

- **Auth** `/api/auth`: `POST /register` (role TAXPAYER or CONSULTANT only; username made from email),
  `POST /login` (email or username), `POST /logout`, `POST /change-password`, `POST /forgot-password`
  (same answer whether or not the email exists; only newest link works), `POST /reset-password`.
- **Profile** `/api/me`: `GET`, `PUT /taxpayer-profile` (CNIC/NTN, category, contact, address),
  `PUT /consultant-profile`.
- **Workspaces** `/api/workspaces`: `GET /tax-years`, `GET`, `POST`, `GET /{id}`.
- **Documents**: `GET /document-types`, `GET|POST /workspaces/{id}/documents`, `GET /documents/{id}`,
  `GET /documents/{id}/file` (decrypted preview), `POST /documents/{id}/reprocess`,
  `POST /documents/{id}/verify-integrity`, `DELETE /documents/{id}`, `PATCH /records/{id}`,
  `POST /documents/{id}/records`, `POST /documents/{id}/confirm-all`.
- **Admin** `/api/admin`: `GET /stats`, `GET /users`, `PUT /users/{id}/status` (suspend/reactivate),
  `PUT /consultants/{id}/verification` (verify/reject), `GET /audit-events`.
- **Health**: `GET /api/health` (database, storage backend, Tesseract version).

JWT: HS256, `sub` = user_id, `role`, expiry `ACCESS_TOKEN_MINUTES` (60). Suspended accounts get 403.
Security headers: nosniff, X-Frame-Options SAMEORIGIN, no-referrer, HSTS on HTTPS.

Frontend routes: `/login`, `/register`, `/forgot-password`, `/reset-password`, `/` (Dashboard for taxpayer,
ConsultantHome, or AdminHome by role), `/tax-year/:workspaceId` and `/document/:documentId` (taxpayer only),
`/profile`, `/help`.

---

## 11. Setup and run (Windows, VS Code)

Full guide: `SETUP_GUIDE.md`. Short version:

**Install once:** VS Code; Python 3.12 (tick "Add python.exe to PATH"; not 3.10 or older); Node.js 22 LTS;
Tesseract OCR 64-bit from UB-Mannheim to `C:\Program Files\Tesseract-OCR`; Git (for GitHub).
Supabase free project (the user's is in region Singapore, `ap-southeast-1`).

**Backend first time** (from the `FilerFlow` folder):
```
cd backend
python -m venv venv
venv\Scripts\Activate.ps1          (if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)
pip install -r requirements.txt
copy .env.example .env
python scripts/generate_keys.py    (paste JWT_SECRET and FILE_ENCRYPTION_KEY into .env)
python scripts/check_setup.py      (every line must say [OK])
uvicorn app.main:app --reload
```

**`backend/.env` essentials:**
```
DATABASE_URL=postgresql+psycopg2://postgres.<project-ref>:<db-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
JWT_SECRET=<from generate_keys>
FILE_ENCRYPTION_KEY=<from generate_keys>      (back it up: if lost, uploaded files can never be decrypted)
STORAGE_BACKEND=supabase                       (or local, files go to backend/storage_local/)
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_KEY=sb_secret_...             (secret or legacy service_role key; NEVER the publishable/anon key)
SUPABASE_BUCKET=filerflow-documents
# optional: ACCESS_TOKEN_MINUTES=60, MAX_UPLOAD_MB=10, MIN_TAX_YEAR=2026, TESSERACT_CMD=..., CORS_ORIGINS=...
FRONTEND_URL=http://localhost:5173
PASSWORD_RESET_MINUTES=30
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=<portal gmail>
SMTP_PASSWORD=<16-letter app password, no spaces>
SMTP_FROM=FilerFlow <portal gmail>
SHOW_RESET_LINK_IN_APP=false                   (true = demo mode shows the link on screen)
```
`DATABASE_URL` = the **Session pooler** string from Supabase **Connect**, with three changes:
`postgresql://` → `postgresql+psycopg2://`, `[YOUR-PASSWORD]` → real password (no brackets; letters and numbers
only), add `?sslmode=require`. The username contains a dot: `postgres.<project-ref>`. `SUPABASE_URL` is the
separate https Project URL (Project Settings > API Keys / Data API).

**Frontend first time** (second terminal):
```
cd frontend
npm install
npm run dev          → http://localhost:5173
```

**Every day after:** Terminal 1: `cd backend`, `venv\Scripts\Activate.ps1`, `uvicorn app.main:app --reload`.
Terminal 2: `cd frontend`, `npm run dev`. No need to re-run pip install, npm install or check_setup.

**Other commands:**
- Admin account: `python scripts/create_admin.py admin@filerflow.local "FilerFlow Admin" "Admin12345"` (venv active, in backend).
- Sample (fake) documents: `python scripts/make_sample_docs.py` → `backend/sample_docs/` (salary slip photo, scanned
  bank statement PDF, Excel and CSV statements, Word salary certificate, electricity bill photo).
- Local HTTPS: `python scripts/generate_dev_cert.py`, then
  `uvicorn app.main:app --reload --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem` and set
  `VITE_API_PROXY=https://localhost:8000` in `frontend/.env`.
- Test email directly (in backend with venv):
  `python -c "from app.emailer import email_configured, send_email; print('Email set up:', email_configured()); send_email('<to-address>','FilerFlow test','It works'); print('SENT OK')"`
- Debug: F5 in VS Code → "FilerFlow API (debug)".
- Option B (offline): `STORAGE_BACKEND=local` + local PostgreSQL with user/db `filerflow`.

### Problems the user actually hit (and the fixes)
| Symptom | Cause / fix |
|---|---|
| `node` not recognized | VS Code was open during install. Restart VS Code (or PC); reinstall Node with PATH. |
| check_setup: `could not translate host name "db.<ref>.supabase.co"` | Used the Direct connection. Use the **Session pooler** string. |
| check_setup storage: `getaddrinfo failed` | `SUPABASE_URL` still a placeholder or typo. Must be exactly `https://<ref>.supabase.co`. |
| storage: `new row violates row-level security policy` (403) | Used publishable/anon key. Use the **secret** (`sb_secret_`) or legacy service_role key. |
| Forgot DB password | Supabase: Database icon > Configuration > Settings > Reset database password. |
| `ModuleNotFoundError: No module named 'app'` | Ran uvicorn/python from `FilerFlow`, not `FilerFlow\backend`. `cd backend` + activate venv first. |
| `cd frontend` fails / npm ENOENT package.json | Terminal was inside `backend` (use `cd ..` first) or one folder too high. |
| `GET / 404` at port 8000 | Normal: backend has no home page. Website is http://localhost:5173; API docs at /docs. |
| npm warn about esbuild install scripts | Safe to ignore. |
| Forgot password still shows "Demo mode" after adding SMTP | (1) App password had spaces; (2) an old backend process was still running. Fix: `taskkill /F /IM python.exe`, then restart uvicorn and wait for "Application startup complete". Backend reads `.env` only at start. |
| Lost Gmail App Password | Google shows it once. Delete it at myaccount.google.com/apppasswords and create a new one (needs 2-Step Verification). |
| Project inside OneDrive with spaces in path (`...\OneDrive\Desktop\fyp docs\FilerFlow`) | Works, but may cause odd npm/upload issues. Recommended: move to `C:\Projects\FilerFlow`. |
| Free Supabase project paused after a week idle | Open dashboard → Restore project. |

**Installing updates:** updates are shipped as zips containing a `FilerFlow` (or `frontend`) folder; paste it onto
the existing folder and choose "Replace the files in the destination" (merges; `.env`, `node_modules`, uploads are
untouched). Frontend changes hot-reload (Ctrl+F5 if not). Backend changes need a restart; new tables are created
automatically. Re-read old documents with **↻ Read again** after parser fixes.

**GitHub:** install Git, VS Code Source Control (branch icon, third on the left) → Initialize / **Publish to GitHub**
→ choose **private**. `.env` is git-ignored. Daily: commit with a message, then Sync Changes. The user's GitHub
login is `kiranyasmeen6`. (At last check the repo had not been confirmed as published.)

---

## 12. UI and style conventions

- IRIS-like layout: dark navy header with logo, left menu, label-left forms, breadcrumb-style page titles.
- Colours (`styles.css :root`): `--brand-900 #0a2a52`, `--brand-800 #0d3b73`, `--brand-700 #13529c`,
  `--brand-600 #1f6fc4`, `--brand-100 #e2edf9`, `--brand-50 #f1f6fc`, `--gold #f2b632`. Green (`--ok-*`) is kept
  only for "Correct" and "Money in". Red/amber/blue for errors, warnings, info. `--radius: 4px`.
- Logo: round seal like IRIS's but in gold and blue with a document and a tick; "Flow" in gold. Never the FBR emblem
  or anything that could pass for the real FBR portal.
- Login/register page (`AuthShell.jsx`): blue banner with headline and login box on the right, four feature cards,
  a 3-step "How it works" section, a row of supported banks.
- Footer: "© 2026 FilerFlow | Income Tax Return Preparation Assistant" (no disclaimer line).
- Plain, friendly wording for all ages ("Check values", "Please check values", "Reading document...",
  "Check file is unchanged", "Read again", "Add a value"). Error messages from the backend are human-readable
  sentences in `detail`. Text-size button in the header.
- Responsive: tested on desktop and phone-size screens.

## 13. Coding conventions

- Backend: one router per area under `app/routers/`, Pydantic schemas in `schemas.py`, SQLAlchemy 2 typed
  `Mapped[...]` models, enums as `str, enum.Enum` stored as PostgreSQL enums, settings only via `config.py` /
  `.env` (never hard-code secrets or keys), `log_event()` for every security-relevant action (caller commits),
  `require_roles(...)` for role checks, ownership checks on every taxpayer resource.
- Only ciphertext ever goes to storage. Hash the original bytes, never the ciphertext.
- Keep tax rules as versioned data, AI behind a service layer, and business logic out of the UI.
- Frontend: function components, `api()` wrapper in `api.js` for every call (adds JWT, readable errors, logs out on
  401), role-protected routes in `App.jsx`.
- When shipping changes to the user, give the list of changed files, a zip in the project files, and simple
  Windows steps (they are a beginner: give exact commands, one at a time, and say which folder/terminal).
- Never put real passwords, keys or the app password in code, chat or this file.

---

## 14. Status

### Done: automatic mode (9 Dec 2026, `update-automatic-form.zip`)
- `ocr/pipeline.py` auto-check after extraction; `tax/prefill.py` rewritten (all non-rejected values, tax-year
  filter, annualising, one balance per account, unsure-documents list); `POST /workspaces/{id}/return/auto`;
  drafts keep `_manual` fields; engine `auto_balance_expenses`; Workspace page "Prepare my Form 114(1)" button;
  steps now 4: Open a tax year, Upload documents, FilerFlow reads/calculates/reconciles, Form 114(1) for IRIS.
  17 tests.

### Done: salaried tax return flow (8 Dec 2026, `update-salaried-tax-return.zip`)
- New tables: `tax_rule_sets` (versioned rules JSON per tax year + category, status DRAFT/APPROVED/RETIRED, effective
  dates, source reference), `return_drafts` (values being edited, one per workspace), `prepared_tax_returns`
  (immutable numbered versions with inputs, full computation JSON, rule_set_id, status DRAFT/VALIDATED, key totals).
- `app/tax/rules_seed.py`: TY2026 (Finance Act 2025: 0/1/11/23/30/35%, 9% surcharge u/s 4AB above Rs 10m) and TY2027
  (Finance Act 2026: 0/1/11/20/25/29/32/35%, no surcharge for salaried). Also medical allowance exemption 10% of basic
  (clause 139) and bank profit final tax 20% (s.7B/151). Seeded at start-up if missing.
- `app/tax/engine.py`: deterministic calculation (Decimal, whole rupees): gross salary → exempt medical → 1000 →
  9000 → Zakat 9009 → 9100 → slab tax + surcharge → 920000 → final tax on bank profit 920100 → 9200 → minus adjustable
  tax (640000, salary u/s 149 640200, mobile 236, electricity 235, vehicle 234) and bank 151 → payable 9203 /
  refundable 921000. Reconciliation: previous net assets 703002 + inflows 7049 − outflows 7099 (personal expenses 7089
  incl. tax deducted from salary/bank and Zakat, added into 7052) vs net assets 703001 → unreconciled 703000 must be 0.
  Checks list (errors block VALIDATED): unreconciled ≠ 0, no salary, no employer, no CNIC; warnings: category not
  salaried, unchecked documents, no salary tax, bank tax ≠ 20%. `build_form()` returns IRIS sections with codes.
  Codes not confidently known are shown as "—" (choose by description in IRIS).
- `app/tax/prefill.py`: suggests values from **VERIFIED records only** (salary slip/certificate fields, tax
  certificates by section, bank statement profit/tax/zakat tags, bank closing balance from REVIEWED statements,
  electricity bills), with sources per field; previous net assets from last year's latest return.
- API (`routers/tax_return.py`): `GET /workspaces/{id}/return`, `PUT .../return/draft`, `POST .../return/preview`
  (live, nothing saved), `POST .../return/calculate` (new version + audit `RETURN_CALCULATED`), `GET /returns/{id}`,
  `GET /tax-rules`. Workspace output now has `latest_return`.
- Frontend: `TaxReturn.jsx` (`/tax-year/:id/return`, IRIS-like tabs, live summary bar, "From your documents" links,
  "Make salary yearly", reconciliation table, add difference to household expenses, versions list), `Form114.jsx`
  (`/return/:id`, IRIS-like printable form with codes, Total/Exempt/Taxable split for salary, copy buttons, print/PDF,
  how-to-enter-in-IRIS steps), Workspace "Tax return" panel, Dashboard "Tax return" column, Admin "Tax rules" tab,
  Steps now 5 (… Calculate tax and reconcile, Form 114(1) for IRIS).
- Tests: `backend/tests/test_tax_engine.py` (16 known-answer tests, `python -m pytest tests -q`).

### Done (30% milestone, demo-ready)
- Register/login with JWT; roles Taxpayer, Consultant, Admin; taxpayer profile (CNIC/NTN, category); consultant profile.
- Admin dashboard: user counts, user table, verify/reject consultants (PENDING → VERIFIED/REJECTED), suspend/reactivate
  accounts, audit log. Admin created by script.
- Tax-year workspaces (2026, 2027, later).
- Secure vault: validation, AES-256-GCM in app, Supabase Storage over TLS, SHA-256 fingerprint, ledger entry
  (PENDING), duplicate detection, integrity check (MATCH / MISMATCH on tampered file).
- OCR and extraction for photos, scans, text PDFs, Word, Excel, CSV; review page with original beside values;
  confirm / edit / reject / add; confirm all; read again.
- Blue IRIS-style UI, new logo, fuller login page, footer change (2 Dec 2026).
- Bank detection and balance fixes for Faysal-style statements (3 Dec 2026).
- Forgot password with 30-minute one-time links; Gmail SMTP working on the user's machine (3 Dec 2026).
- Tested: fresh install by the guide, browser click-through, all 6 sample docs read correctly (tilted salary slip
  photo, scanned bank statement with balances adding up), other users' documents blocked, fake/oversized files
  rejected. The user has it running locally with Supabase (all check_setup lines OK).

### 30% evaluation demo map
| Use case | Show |
|---|---|
| UC-01/02 Register, Log in, roles | Register/Login pages; taxpayer opening admin pages is blocked |
| UC-04/05 Tax-year workspace | My Tax Years page |
| UC-12 Upload | Workspace page, drag and drop, several files |
| UC-13 Validate | Renamed .exe or file over 10 MB rejected; duplicate rejected |
| UC-63/64 Encrypt + store | Supabase Storage shows unreadable `.enc` files |
| UC-65 SHA-256 | Review page; `financial_documents`, `document_ledger_entries` |
| UC-66 Ledger record | Entry with status PENDING |
| UC-14 Extract (OCR) | Status changes to "Please check values" |
| FR-2.5 Verify beside document | Review page |
| Integrity verification | "Check file is unchanged" |
| FR-1.5 Password reset | Login > Forgot password? |
| Audit trail | Admin > Audit log |
| UC Calculate tax (M4) | Tax year > Prepare tax return > Tax computation tab (step-by-step, rules version) |
| Reconciliation (M5) | Wealth statement tab: unreconciled amount turns 0 |
| Return mapping / Form 114(1) | Calculate and prepare Form 114(1) > IRIS-style form, print |
| Versioned rules | Admin > Tax rules |

### Known limits (be honest in the viva)
- Extraction is rule-based (regex + layout). Handwritten, very blurry or unusual layouts need manual fixes.
- Password-protected PDFs must be re-saved without the password.
- English OCR only (no Urdu; add Tesseract `urd` later if needed).
- OCR runs in the API process, one at a time (move to Celery/RQ for scale).
- Tax return covers salaried individuals only (one employer, bank profit, common withholding taxes). No business
  income, property income, capital gains, tax credits (donations, pension), or admin editing of rules yet.
- No blockchain write, classification, consultant cases or payments yet.

### Remaining work (towards 90%)
1. **M3 AI classification**: synthetic labelled dataset, model (scikit-learn or Hugging Face), confidence score,
   configurable threshold, ambiguity flag, review page, ClassificationResult/Review tables, feedback storage,
   measure ≥85% accuracy.
2. **M7 blockchain**: Solidity contract + Hardhat (local or testnet), web3.py write of hash + timestamp + owner ID,
   fill ledger fields, retry PENDING entries, integrity check against the ledger (LEDGER_ENTRY_MISSING), tamper alert.
3. **M4 tax rules engine**: (Admin enter/check/approve UI DONE 13 Dec 2026, decision 22; still open: other
   taxpayer categories, tax credits, readiness/final approval/export in M6/M8.) Original item: Admin UI to enter versioned TaxRuleSet per tax year and category (slabs, rates,
   exemptions, deductions, credits) with approval step; deterministic calculation with breakdown; PreparedTaxReturn
   versions; FBR field/code mapping and validation; unit tests with known cases for 2026 and 2027.
4. **M5 wealth statement and reconciliation**: assets/liabilities entry, wealth statement, IRIS-style unreconciled
   amount and the checks in decision 5, ReconciliationIssue with causes, resolve and rerun.
5. **M6 consultant collaboration and readiness**: browse/invite consultants, request with sharing scope, accept/decline,
   scoped access enforcement, comments, decisions, revoke, corrections and resubmit, readiness check, final approval,
   structured return export.
6. **M8 payments**: sandbox gateway, payment records and history, payout tracking (one per case), admin revenue report.
7. Deployment online (e.g. Render/Railway + Supabase), set `SHOW_RESET_LINK_IN_APP=false`, `VITE_API_BASE`, CORS.
8. Background job queue, DB backups, Alembic migrations, tests (Postman collection + unit tests), disclaimer page.
9. Fix the SRDS document issues in section 4 and write the initial FYP report.

---

## 15. History of this project's conversations (summary)

- **2 Dec 2026:** user shared SRDS and proposal; full review done (74 images checked; gaps listed). User shared clear
  ERD and class diagram images. Decisions 1-5 made. 30% scope agreed (decision 6). User gave specs (IRIS look, all
  ages, all document types, VS Code). 30% build delivered as `FilerFlow.zip` + `SETUP_GUIDE.md`. User installed
  everything step by step, fixed Supabase connection issues, got backend + frontend running. Asked for blue IRIS
  theme, no footer line, IRIS-like logo in a different colour, fuller login page → `ui-update-blue.zip`. Guided
  saving to GitHub with VS Code.
- **3 Dec 2026:** Faysal statement detected as UBL and wrong balances → fixed; "Forgot password?" added →
  `update-bank-fix-and-forgot-password.zip`. Explained admin login and consultant verification. Set up Gmail SMTP
  with an App Password; fixed spaces in the password and a stale backend process; test email sent OK.
- **8 Dec 2026:** this CLAUDE.md written. Then the salaried tax return flow was built (decision 13).
