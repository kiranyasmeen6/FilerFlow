FilerFlow test documents - one salaried person (all names and numbers are made up)

Person: Usman Tariq, CNIC 61101-2345678-9
Employer: Margalla Software House (Pvt) Ltd   Bank: Meezan Bank
Tax Year 2026 (1 July 2025 to 30 June 2026)  ->  open TAX YEAR 2026 in FilerFlow and upload these files.

01_salary_certificate_TY2026.docx      yearly salary certificate (Rs 250,000 a month, tax u/s 149 Rs 258,600)
02_salary_slip_may_2026.pdf, ..june..  two monthly slips (used only if you do NOT upload the certificate)
03_bank_statement_TY2026.pdf           whole-year bank statement (96 transactions)
04_bank_tax_certificate_151.pdf        bank profit Rs 24,000, tax deducted Rs 4,800
05_mobile_tax_certificate_236.pdf      tax on mobile use Rs 3,600
06_electricity_bill_june_2026.jpg      phone photo of an electricity bill
07_wrong_year_bank_statement_TY2025.pdf  from the previous year: FilerFlow should SKIP it and say so

Expected Form 114(1) after "Prepare my Form 114(1)":
  Income from salary (1000)    3,000,000   exempt medical 180,000
  Taxable income (9100)        2,820,000
  Normal income tax (920000)     258,600   (116,000 + 23% of 620,000)
  Final tax on bank profit         4,800
  Tax chargeable (9200)          263,400
  Tax already paid               267,000   (258,600 salary + 3,600 mobile + 4,800 bank)
  Refundable (921000)              3,600
  Cash at bank (7012)          1,337,694
  Unreconciled amount (703000)         0   (household expenses worked out automatically)

Test 2: upload everything except 01 and 04. FilerFlow makes the 2 monthly slips yearly and gives the same result.
