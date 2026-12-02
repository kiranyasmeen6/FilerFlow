"""Create fake sample documents for testing and demos (all names and numbers are made up).

    python scripts/make_sample_docs.py      -> creates backend/sample_docs/
"""
import csv
import random
from pathlib import Path

import docx
import openpyxl
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path("sample_docs")
OUT.mkdir(exist_ok=True)


def font(size, bold=False):
    names = (["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else []) + ["arial.ttf", "DejaVuSans.ttf",
                                                                         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                                                                         "/Library/Fonts/Arial.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def page(w=1700, h=2200):
    img = Image.new("RGB", (w, h), "white")
    return img, ImageDraw.Draw(img)


def scanned(img, angle=1.2):
    """Make a clean image look like a phone photo / scan: slight tilt, blur and noise."""
    img = img.rotate(angle, expand=True, fillcolor="white", resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    px = img.load()
    for _ in range(25000):
        x, y = random.randrange(img.width), random.randrange(img.height)
        v = random.randint(170, 235)
        px[x, y] = (v, v, v)
    return img


# ---------------------------------------------------------------- salary slip (photo-like PNG)
img, d = page()
f, fb, fs = font(34), font(44, True), font(30)
d.text((120, 100), "Indus Valley Technologies (Pvt) Ltd", font=fb, fill="black")
d.text((120, 165), "Plot 12, Blue Area, Islamabad", font=fs, fill="black")
d.text((120, 240), "SALARY SLIP - For the month of March 2026", font=font(38, True), fill="black")
y = 330
for a, b in [("Employee Name:", "Ayesha Khan"), ("Employee ID:", "IVT-0457"), ("Designation:", "Software Engineer"),
             ("CNIC:", "35202-1234567-8"), ("Bank Account:", "0123-4567890-01")]:
    d.text((120, y), a, font=f, fill="black"); d.text((520, y), b, font=f, fill="black"); y += 55
y += 30
d.text((120, y), "EARNINGS", font=font(36, True), fill="black"); d.text((900, y), "DEDUCTIONS", font=font(36, True), fill="black")
y += 70
rows = [("Basic Salary", "120,000", "Income Tax", "9,583"), ("House Rent Allowance", "54,000", "Provident Fund", "10,000"),
        ("Medical Allowance", "12,000", "EOBI", "370"), ("Utility Allowance", "14,000", "", "")]
for a, b, c, e in rows:
    d.text((120, y), a, font=f, fill="black"); d.text((620, y), b, font=f, fill="black")
    if c:
        d.text((900, y), c, font=f, fill="black"); d.text((1350, y), e, font=f, fill="black")
    y += 60
y += 20
d.line((120, y, 1580, y), fill="black", width=3); y += 25
d.text((120, y), "Gross Salary", font=font(34, True), fill="black"); d.text((620, y), "200,000", font=font(34, True), fill="black")
d.text((900, y), "Total Deductions", font=font(34, True), fill="black"); d.text((1350, y), "19,953", font=font(34, True), fill="black")
y += 90
d.text((120, y), "Net Salary Payable:  Rs. 180,047", font=font(40, True), fill="black")
d.text((120, y + 120), "This is a computer generated slip and does not require a signature.", font=fs, fill="black")
scanned(img).save(OUT / "salary_slip_march_2026.png")

# ---------------------------------------------------------------- bank statement (scanned PDF, no text layer)
txns = [
    ("01/03/2026", "Opening Balance", None, None, 245000.00),
    ("02/03/2026", "Salary IVT Pvt Ltd", None, 180047.00, None),
    ("05/03/2026", "ATM Cash Withdrawal F-7 Markaz", 25000.00, None, None),
    ("09/03/2026", "IBFT to Ali Raza", 15000.00, None, None),
    ("15/03/2026", "K-Electric Bill Payment", 8450.00, None, None),
    ("22/03/2026", "Online Shopping Daraz", 6299.00, None, None),
    ("31/03/2026", "Profit on Savings Account", None, 3120.50, None),
    ("31/03/2026", "WHT u/s 151 on Profit", 468.08, None, None),
]
bal = 245000.00
lines = []
for dt, desc, dr, cr, ob in txns:
    if ob:
        continue
    bal += (cr or 0) - (dr or 0)
    lines.append((dt, desc, dr, cr, bal))

img, d = page()
d.text((120, 100), "Meezan Bank Limited", font=fb, fill="black")
d.text((120, 170), "STATEMENT OF ACCOUNT", font=font(38, True), fill="black")
d.text((120, 240), "Account Title: AYESHA KHAN", font=f, fill="black")
d.text((120, 290), "Account No: 0102-0105678901", font=f, fill="black")
d.text((120, 340), "IBAN: PK36MEZN0001020105678901", font=f, fill="black")
d.text((120, 390), "Statement Period: 01/03/2026 to 31/03/2026", font=f, fill="black")
d.text((120, 450), "Opening Balance: 245,000.00", font=f, fill="black")
y = 540
cols = [120, 380, 980, 1200, 1430]
for x, h in zip(cols, ["Date", "Description", "Debit", "Credit", "Balance"]):
    d.text((x, y), h, font=font(32, True), fill="black")
y += 60
for dt, desc, dr, cr, b in lines:
    d.text((cols[0], y), dt, font=fs, fill="black")
    d.text((cols[1], y), desc, font=fs, fill="black")
    if dr:
        d.text((cols[2], y), f"{dr:,.2f}", font=fs, fill="black")
    if cr:
        d.text((cols[3], y), f"{cr:,.2f}", font=fs, fill="black")
    d.text((cols[4], y), f"{b:,.2f}", font=fs, fill="black")
    y += 55
d.text((120, y + 40), f"Closing Balance: {bal:,.2f}", font=font(34, True), fill="black")
scanned(img, angle=-0.8).save(OUT / "bank_statement_march_2026_scanned.pdf", "PDF", resolution=200)

# ---------------------------------------------------------------- same statement as Excel and CSV (bank app downloads)
wb = openpyxl.Workbook()
ws = wb.active
ws.append(["HBL - Habib Bank Limited"]); ws.append(["Account Statement"]); ws.append(["Account Title", "AYESHA KHAN"])
ws.append(["IBAN", "PK12HABB0000111122223333"]); ws.append([])
ws.append(["Transaction Date", "Narration", "Withdrawal", "Deposit", "Balance"])
ws.append(["01/03/2026", "Opening Balance", None, None, 245000.00])
for dt, desc, dr, cr, b in lines:
    ws.append([dt, desc, dr, cr, round(b, 2)])
wb.save(OUT / "bank_statement_hbl.xlsx")
with open(OUT / "bank_statement_ubl.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["Date", "Description", "Amount", "Balance"])
    for dt, desc, dr, cr, b in lines:
        w.writerow([dt, desc, f"{cr:.2f}" if cr else f"-{dr:.2f}", f"{b:.2f}"])

# ---------------------------------------------------------------- salary certificate (Word)
doc = docx.Document()
doc.add_heading("Salary Certificate", 1)
doc.add_paragraph("Company Name: Indus Valley Technologies (Pvt) Ltd")
doc.add_paragraph("This is to certify that Ms. Ayesha Khan, CNIC 35202-1234567-8, was employed with us for the "
                  "tax year 2026 (July 2025 to June 2026).")
t = doc.add_table(rows=0, cols=2)
for a, b in [("Basic Salary", "1,440,000"), ("House Rent Allowance", "648,000"), ("Medical Allowance", "144,000"),
             ("Gross Salary", "2,232,000"), ("Income Tax Deducted", "115,000"), ("Net Salary", "2,117,000")]:
    r = t.add_row().cells
    r[0].text, r[1].text = a, b
doc.save(OUT / "salary_certificate_2026.docx")

# ---------------------------------------------------------------- electricity bill (photo)
img, d = page(1400, 1500)
d.text((100, 80), "LESCO - Electricity Bill", font=fb, fill="black")
y = 180
for a, b in [("Consumer ID:", "0412345678"), ("Bill Month:", "Feb 2026"), ("Due Date:", "18-Mar-2026"),
             ("Units Consumed:", "412"), ("Energy Charges", "16,480.00"), ("Sales Tax", "2,966.40"),
             ("Income Tax", "1,200.00"), ("Payable Within Due Date", "20,646.40")]:
    d.text((100, y), a, font=f, fill="black"); d.text((750, y), b, font=f, fill="black"); y += 70
scanned(img, angle=0.5).save(OUT / "electricity_bill_feb_2026.jpg", quality=85)

print(f"Created sample documents in {OUT.resolve()}")
for p in sorted(OUT.iterdir()):
    print("  ", p.name)
