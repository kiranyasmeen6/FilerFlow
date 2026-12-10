# Update: automatic Form 114(1) (9 Dec 2026)

The taxpayer only uploads documents and presses "Prepare my Form 114(1)". No need to press "Correct" on every value.

## Install (Windows)
1. Close both PowerShell windows (or press Ctrl+C in them).
2. Unzip. Copy the FilerFlow folder from the zip onto C:\Users\Bilal\FilerFlow and choose "Replace the files in the destination".
3. Window 1:  cd C:\Users\Bilal\FilerFlow\backend; .\venv\Scripts\python.exe -m uvicorn app.main:app --reload
4. Window 2:  cd C:\Users\Bilal\FilerFlow\frontend; npm run dev
5. Open http://localhost:5173, open your tax year, press "Prepare my Form 114(1)".
No new packages and no database steps are needed.
