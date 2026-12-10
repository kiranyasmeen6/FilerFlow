# FilerFlow: step-by-step setup and run guide (VS Code)

This guide takes you from an empty computer to FilerFlow running in your browser. It is written for
**Windows 10/11**. Mac notes are given where something is different. Follow the steps in order; each one
ends with a check so you know it worked.

You will end up with two programs running at the same time:

| Part | Technology | Address |
|---|---|---|
| Backend (API) | Python + FastAPI | http://localhost:8000 (API docs at http://localhost:8000/docs) |
| Frontend (website) | React + Vite | http://localhost:5173 |

They use **PostgreSQL** (database) and **Supabase Storage** (encrypted files), both on a free Supabase project,
and **Tesseract** for OCR (reading photos and scans).

---

## Step 1: Install the tools (one time, about 20 minutes)

### 1.1 VS Code
Download from https://code.visualstudio.com and install it with the default options.

### 1.2 Python 3.12
1. Download **Python 3.12** (64-bit) from https://www.python.org/downloads/ (scroll to 3.12.x if a newer version is shown first).
2. On the first installer screen **tick "Add python.exe to PATH"**, then press *Install Now*.

Use 3.12 or 3.13. Do not use 3.10 or older (some libraries no longer support it).

### 1.3 Node.js 22 LTS
Download the **LTS** version from https://nodejs.org and install with default options.

### 1.4 Tesseract OCR (reads photos and scanned PDFs)
1. Go to https://github.com/UB-Mannheim/tesseract/wiki and download the latest **64-bit Windows installer**.
2. Install it to the default folder `C:\Program Files\Tesseract-OCR`. FilerFlow finds it there automatically.
3. (Optional) Add `C:\Program Files\Tesseract-OCR` to your PATH so `tesseract --version` works in a terminal.

*Mac:* install Homebrew (https://brew.sh), then run `brew install tesseract`.

### 1.5 Check everything
Open a **new** terminal (Windows: press Start, type `cmd`, press Enter) and run:

```
python --version
node --version
npm --version
```

You should see `Python 3.12.x` (or 3.13), `v22.x` and a version number for npm.
*Mac:* use `python3` instead of `python` everywhere in this guide.

---

## Step 2: Open the project in VS Code

1. Unzip `FilerFlow.zip` somewhere simple, for example `C:\Projects\FilerFlow`.
   Avoid OneDrive folders and paths with spaces.
2. Open VS Code > **File > Open Folder...** > choose the `FilerFlow` folder (the one that contains `backend` and `frontend`).
3. If VS Code asks "Do you trust the authors?", press **Yes, I trust the authors**.
4. VS Code will offer to install the recommended extensions (Python, Pylance...). Press **Install**.

Open a terminal inside VS Code with **Terminal > New Terminal** (or <kbd>Ctrl</kbd>+<kbd>`</kbd>).
You will use two terminals: one for the backend and one for the frontend. The **+** button in the terminal panel opens another one.

---

## Step 3: Create the free Supabase project (database + file storage)

1. Go to https://supabase.com and sign up (GitHub or email).
2. Press **New project**.
   - Name: `filerflow`
   - Database password: press *Generate a password* and **copy it into Notepad**. You need it in step 4.
   - Region: choose the closest, e.g. **Mumbai (ap-south-1)** or **Singapore**.
   - Press **Create new project** and wait about 2 minutes.
3. Get the **database connection string**:
   - Press the **Connect** button at the top of the project page.
   - Choose the **Session pooler** tab (it works on all home internet connections).
   - Copy the URI. It looks like
     `postgresql://postgres.abcdefgh:[YOUR-PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:5432/postgres`
4. Get the **project URL and secret key**:
   - Go to **Project Settings** (gear icon) > **API Keys**.
   - Copy the **Project URL** (`https://abcdefgh.supabase.co`). It is also shown under Project Settings > Data API.
   - Copy the **secret** key (starts with `sb_secret_`). If your project only shows *legacy* keys, copy the **service_role** key.
   - Never put this key in the frontend or on GitHub. It only goes in `backend/.env`.

The storage bucket `filerflow-documents` (private) is created automatically the first time the backend starts.
If you prefer to create it yourself: **Storage > New bucket**, name `filerflow-documents`, leave *Public bucket* **off**.

> **No internet or Supabase problems?** You can still run everything locally. See [Option B](#option-b-run-without-supabase) at the end.

---

## Step 4: Set up and start the backend

In the VS Code terminal:

```
cd backend
python -m venv venv
```

Activate the virtual environment (you must do this every time you open a new terminal for the backend):

| System | Command |
|---|---|
| Windows PowerShell (VS Code default) | `venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `venv\Scripts\activate.bat` |
| Mac / Linux | `source venv/bin/activate` |

If PowerShell says *"running scripts is disabled on this system"*, run this once and try again:
```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

You know it worked when the prompt starts with `(venv)`.

Install the Python libraries (takes 2 to 5 minutes):
```
pip install -r requirements.txt
```

Tell VS Code to use this Python: press <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>P</kbd>, type **Python: Select Interpreter**,
choose the one that shows `.\backend\venv`.

### 4.1 Create your `.env` settings file

```
copy .env.example .env          (Mac: cp .env.example .env)
python scripts/generate_keys.py
```

The second command prints two lines (`JWT_SECRET=...` and `FILE_ENCRYPTION_KEY=...`).
Open `backend/.env` in VS Code and fill it in:

```
DATABASE_URL=postgresql+psycopg2://postgres.abcdefgh:YOUR-DB-PASSWORD@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
JWT_SECRET=...paste from generate_keys...
FILE_ENCRYPTION_KEY=...paste from generate_keys...
STORAGE_BACKEND=supabase
SUPABASE_URL=https://abcdefgh.supabase.co
SUPABASE_SERVICE_KEY=sb_secret_...
SUPABASE_BUCKET=filerflow-documents
```

Notes on `DATABASE_URL`:
- Start from the Session pooler URI you copied and change `postgresql://` to **`postgresql+psycopg2://`**.
- Replace `[YOUR-PASSWORD]` with your database password (no square brackets).
- Add **`?sslmode=require`** at the end so the database connection is encrypted (TLS).
- If your password contains `@`, `#`, `/` or `%`, reset it in Supabase (Project Settings > Database) to one with only letters and numbers.

**Back up `FILE_ENCRYPTION_KEY`.** If it is lost or changed, documents already uploaded can never be decrypted.

### 4.2 Check the setup

```
python scripts/check_setup.py
```

Every line should say `[OK]`:
```
  [OK]   .env file
  [OK]   Encryption key: AES-256-GCM round trip works
  [OK]   PostgreSQL database: PostgreSQL 17...
  [OK]   Document storage: supabase upload/download/delete works
  [OK]   Tesseract OCR: 5.x
```
If something says `[FAIL]`, the message says what to fix. See [Troubleshooting](#troubleshooting).

### 4.3 Start the backend

```
uvicorn app.main:app --reload
```

You should see `Application startup complete.` Open http://localhost:8000/docs in your browser: this is the
interactive API documentation (Swagger). The database tables are created automatically on the first start.

Leave this terminal running. `--reload` restarts the server automatically when you save a Python file.

*Debugging:* instead of the command above you can press <kbd>F5</kbd> in VS Code and choose **FilerFlow API (debug)**.
Then you can set breakpoints in the Python code.

---

## Step 5: Set up and start the frontend

Open a **second** terminal (the **+** button in the terminal panel):

```
cd frontend
npm install
npm run dev
```

You should see `Local: http://localhost:5173/`. Hold <kbd>Ctrl</kbd> and click it, or type it in Chrome/Edge.

The frontend forwards every `/api/...` request to the backend on port 8000, so both must be running.

---

## Step 6: Try it

1. **Make sample documents** (fake data, safe to show in your demo). In the backend terminal press <kbd>Ctrl</kbd>+<kbd>C</kbd>
   to stop the server, then run:
   ```
   python scripts/make_sample_docs.py
   uvicorn app.main:app --reload
   ```
   This creates `backend/sample_docs/` with a salary slip photo, a scanned bank statement PDF, Excel and CSV bank
   statements, a Word salary certificate and an electricity bill photo.
2. In the website press **Create an account**, choose **Taxpayer**, fill in the form.
3. Choose **Tax Year 2026** and press **Open tax year**.
4. Drag all the sample files onto the upload box. Each shows *Reading document...* and then *Please check values*.
5. Press **Check values** on a document. You see the original on the left and the values FilerFlow read on the right.
   Confirm, edit or reject values, then press **Check file is unchanged** to run the SHA-256 integrity check.
6. Also try your own real salary slip or bank statement. (Don't use real documents in a public demo.)

### Create an Admin account
Admins cannot sign up on the website. With the backend venv active:
```
python scripts/create_admin.py admin@filerflow.local "FilerFlow Admin" "Admin12345"
```
Log in with that email. The admin dashboard lists users, verifies consultants, suspends accounts and shows the audit log.
Admins cannot open taxpayer documents (SRDS security requirement).

### See the data in the database
Supabase dashboard > **Table Editor**: `users`, `taxpayer_profiles`, `tax_year_workspaces`, `financial_documents`,
`extracted_financial_records`, `document_ledger_entries`, `integrity_checks`, `audit_events`.
Supabase dashboard > **Storage > filerflow-documents**: the files are stored as `.enc` files. If you download one it is
unreadable, which proves the application-level AES-256 encryption.

### Forgot password
On the login page press **Forgot password?** and enter the email. FilerFlow creates a one-time reset link that
expires after 30 minutes (only a SHA-256 hash of it is stored in the `password_reset_tokens` table).

- **Demo mode (default):** no email server is configured, so the link is shown on screen under *Demo mode* and is
  also printed in the backend terminal. Good for a local demo.
- **Real emails with Gmail:** turn on 2-Step Verification on the Gmail account, create an **App Password**
  (Google Account > Security > App passwords), then add to `backend/.env` and restart the backend:
  ```
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USER=yourname@gmail.com
  SMTP_PASSWORD=your16letterapppassword
  SMTP_FROM=FilerFlow <yourname@gmail.com>
  ```
  When the app is deployed publicly, also set `SHOW_RESET_LINK_IN_APP=false`.

---

## Every day after the first setup

Terminal 1 (backend):
```
cd backend
venv\Scripts\Activate.ps1        (Mac: source venv/bin/activate)
uvicorn app.main:app --reload
```
Terminal 2 (frontend):
```
cd frontend
npm run dev
```
Then open http://localhost:5173. Stop either one with <kbd>Ctrl</kbd>+<kbd>C</kbd>.

Free Supabase projects pause after a week without use. If the backend cannot reach the database, open the
Supabase dashboard and press **Restore project**.

---

## Optional: HTTPS (TLS) on your own computer

Connections to Supabase (database and storage) already use TLS. To also run the API over HTTPS locally:
```
python scripts/generate_dev_cert.py
uvicorn app.main:app --reload --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
```
Then in `frontend/.env` (copy from `.env.example`) set `VITE_API_PROXY=https://localhost:8000` and restart `npm run dev`.
Open https://localhost:8000/docs once and accept the browser warning (the certificate is self-signed).
When you deploy to a host such as Render or Railway, they provide a real HTTPS certificate automatically.

---

## Option B: run without Supabase

You can run FilerFlow completely offline:

1. In `backend/.env` set `STORAGE_BACKEND=local`. Encrypted files go to `backend/storage_local/` instead of Supabase.
2. Install PostgreSQL 16 or 17 from https://www.postgresql.org/download/windows/ (remember the password you set for `postgres`).
3. Open **SQL Shell (psql)** from the Start menu, press Enter for the defaults, type your password, then run:
   ```
   CREATE USER filerflow WITH PASSWORD 'filerflow';
   CREATE DATABASE filerflow OWNER filerflow;
   ```
4. In `backend/.env` set
   `DATABASE_URL=postgresql+psycopg2://filerflow:filerflow@localhost:5432/filerflow`
5. Run `python scripts/check_setup.py` again.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python and tick **Add python.exe to PATH**. Close and reopen VS Code. |
| `running scripts is disabled` in PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pip install` fails building numpy/opencv/psycopg2 | You are on an unsupported Python version. Install Python 3.12, delete the `venv` folder and repeat step 4. |
| check_setup: database `password authentication failed` | Wrong password in `DATABASE_URL`, or you left the `[ ]` brackets in. |
| check_setup: database `could not translate host name` / timeout | Use the **Session pooler** string (not "Direct connection"), and check the project isn't paused. |
| check_setup: storage `400`, `401`, `403` or "row-level security" | You copied the publishable/anon key. Use the **secret** (or legacy **service_role**) key. |
| check_setup: `Tesseract not found` | Install Tesseract (step 1.4). If it is in another folder, set `TESSERACT_CMD=C:\path\to\tesseract.exe` in `.env`. |
| Website says *Cannot reach the FilerFlow server* | The backend terminal is not running or crashed. Look at its error message. |
| `Port 8000 is already in use` | Another backend is still running. Close old terminals, or use `--port 8001` and set `VITE_API_PROXY=http://localhost:8001` in `frontend/.env`. |
| Document stays *Could not read* | Open it to see the reason. Password-protected PDFs must be re-saved without a password. Very blurry photos should be retaken. You can always **Add a value** by hand. |
| `FILE_ENCRYPTION_KEY must be base64 of exactly 32 bytes` | Run `python scripts/generate_keys.py` again and paste the whole key on one line. |

---

## What to show in the 30% evaluation

The SRDS asks for one major use case with a complete interface. This build implements **UC-12 Upload Financial
Document** with its included use cases, plus the supporting account and tax-year use cases:

| Use case | Where to show it |
|---|---|
| UC-01 Register, UC-02 Log in (JWT, roles Taxpayer / Consultant / Admin) | Register and Login pages; try opening Admin pages as a taxpayer (blocked) |
| UC-04/05 Create and manage tax-year workspace | My Tax Years page (2026, 2027, future years) |
| UC-12 Upload financial document | Workspace page: drag and drop, several files at once |
| UC-13 Validate document | Upload a renamed .exe or a file over 10 MB: rejected. Uploading the same file twice: rejected |
| UC-63/64 Encrypt and store (AES-256) | Supabase Storage shows unreadable `.enc` files |
| UC-65 SHA-256 fingerprint | Shown on the review page; stored in `financial_documents` and `document_ledger_entries` |
| UC-66 Ledger record | Ledger entry is created with status PENDING; the blockchain write comes in the next milestone |
| UC-14 Extract financial information (OCR) | Status changes to *Please check values*; extracted fields and values |
| FR-2.5 Show extracted data next to the document for verification | Review page: preview + confirm / edit / reject / add |
| Integrity verification | **Check file is unchanged** gives MATCH; a tampered stored file gives MISMATCH |
| FR-1.5 Password reset | Login > Forgot password? > reset link (expires in 30 minutes, works once) |
| Audit trail | Admin > Audit log |

Out of scope for this milestone (as agreed): tax calculation, AI income/expense classification, wealth
reconciliation, consultant case review, payments, blockchain recording.
