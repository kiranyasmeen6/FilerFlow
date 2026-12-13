# M4 Deterministic Tax Rules and Return Mapping: how it works

Module owner: **Student 2 (Kiran Yasmeen)**. This guide explains the tax engine in plain words, so you can
explain it in the viva and in the FYP report.

---

## 1. Which module does each part belong to?

The "intelligent" behaviour that makes a salaried person's tax and wealth statement come out right is split
over two modules. **Both are Kiran's** (M4 and M5 belong to Student 2).

| What FilerFlow does | Module | Where in the code |
|---|---|---|
| Tax rules stored as versioned data per tax year (slabs, rates, surcharge, exemptions) | **M4** | `tax_rule_sets` table, `app/tax/rules_seed.py` |
| Admin enters a year's rules, a second person checks and approves them (**new in this update**) | **M4** | `app/routers/tax_rules.py`, `app/tax/rules_check.py`, `frontend/src/pages/TaxRules.jsx` |
| Salary → exempt medical allowance → taxable income → slab tax → surcharge → final tax on bank profit | **M4** | `app/tax/engine.py`, steps 1 to 4 |
| "Taxable amount 0": tax deducted by employer / bank is filled in when documents do not show it (`assume_tax_deducted`), so a salaried person is not wrongly shown "tax payable" | **M4** | `engine.py`, step 5 |
| Tax payable / refundable, step-by-step breakdown with the rule version used | **M4** | `engine.py`, step 5 |
| Return versions that are never overwritten (v1, v2, …) | **M4** | `prepared_tax_returns` table, `routers/tax_return.py` |
| Mapping every value to its IRIS field code and Form 114(1) layout | **M4** | `engine.py` `build_form`, `components/IrisForm.jsx`, `pages/Form114.jsx` |
| Wealth statement: assets, liabilities, net assets | **M5** | `engine.py`, step 6 |
| Reconciliation: last year's net assets + inflows − outflows = this year's net assets; unreconciled amount must be 0 | **M5** | `engine.py`, step 6 |
| "Reconcile amount 0": household expenses worked out automatically (`auto_balance_expenses`), consultant-style balancing to expenses 7087, cash 7012 or gift 7037 (`auto_reconcile`) | **M5** | `engine.py`, step 6 |
| The yes/no questions before the form (loans, gifts, inheritance, family contribution, …) | **M5** | `components/Questions.jsx`, `GET/PUT /return/questions` |
| Checks that block "Ready" (no salary, no employer, unreconciled ≠ 0, under-deducted tax) | **M4 + M5** (readiness is finished in M6) | `engine.py`, step 7 |

Short answer for the viva: *the tax side (rules, calculation, tax deducted, IRIS mapping) is M4; the wealth
statement side (reconciliation, household expenses, unreconciled amount 0) is M5. Both are Student 2's.*
Documents and OCR that feed these values are M2 (Student 1).

---

## 2. How the tax engine works (step by step)

The engine is **deterministic**: no AI. The same inputs and the same rule version always give the same answer,
and every number has a line in the breakdown.

1. **Inputs** come from the documents (salary certificate/slips, bank statement, tax certificates, bills) plus
   the answers to the questions. Values are cleaned: whole rupees, no negatives.
2. **Rules** are loaded from the database: the newest **APPROVED** rule set for the tax year
   (`active_rules()` in `routers/tax_return.py`). The engine never has slabs written in its code.
3. **Salary income (1000):** basic + bonus + allowances + arrears + perquisites, minus the exempt medical
   allowance (up to 10% of basic, from the rule set).
4. **Taxable income (9100):** salary income minus Zakat (9009).
5. **Tax (920000):** find the slab, tax = fixed tax of the slab + rate × income above the slab's start; add
   surcharge if the rule set has one and income is above its limit.
6. **Final tax on bank profit (920100):** profit × the final rate from the rule set.
7. **Tax already paid (640000, 64020004, 64000101):** salary tax u/s 149, bank tax u/s 151, electricity,
   vehicle and others. If the documents miss these, the engine fills what the law makes the employer and bank
   deduct and says so in a note.
8. **Payable (9203) or refundable (9210)** = tax chargeable − tax paid.
9. **Wealth statement and reconciliation (M5)**, then **checks**, then **IRIS mapping** to Form 114(1).
10. Each calculation is saved as a new **PreparedTaxReturn** version with the exact inputs, the full breakdown
    and the `rule_set_id` that was used.

Example (Tax Year 2027, salary Rs 3,000,000): slab 2,200,001 to 3,200,000 → 116,000 + 20% × 800,000 =
**276,000**. This is one of the unit tests.

---

## 3. How the Admin sets the rules each year (new)

Decision 2 of the project: the Admin types the new slabs from the Finance Act every year, and someone checks them
before they go live, because one typo would change every taxpayer's tax.

**Lifecycle of a rule set:** `DRAFT` → `SUBMITTED` (waiting for check) → `APPROVED` (in use) → `RETIRED`
(replaced by a newer version). A checker can send a SUBMITTED set back to DRAFT with a note.

**Steps for the Admin**

1. Log in as Admin → **Tax rules** tab.
2. Choose the tax year (e.g. 2028) → **Enter rules for this year** (or **Start new version** to correct a year).
   The draft starts as a copy of the newest rules, so only the changes are typed.
3. Write the **official source** (e.g. "Finance Act 2027, First Schedule, Part I, Division I").
4. In the slab table type only the **To** amount and the **rate %** of each slab. "From" and "Fixed tax" are
   worked out for you. Compare the fixed tax with the Finance Act table: if they differ, a "to" or a rate was
   typed wrongly.
5. Set the surcharge (if any), medical allowance exemption % and bank profit final tax %.
6. Press **Check my rules**. FilerFlow checks the data and shows **sample results** from the real engine for 11
   incomes, next to the tax under the rules used now (or last year's), with the change in red/green.
7. **Save draft**, then **Send for checking**.

**Steps for the checker** (a *different* Admin, or a **verified tax consultant** from the menu "Check Tax Rules")

1. Open the rule set marked "Waiting for check".
2. Compare every slab, rate and fixed amount with the official source, and two or three sample results with
   FBR's tax calculator.
3. Tick "I compared every slab and rate…" → **Approve**, or write what is wrong → **Send back**.

On approval the old version of that year becomes RETIRED. Returns already calculated keep pointing at the version
they used (so they never change); new calculations use the new version, and an old Form 114(1) shows "The tax
rules for this year were updated… Calculate again".

**Checks done before a rule set can be sent or approved** (`app/tax/rules_check.py`)

- at least one slab; the first starts at 0; each slab starts where the one before ends (no gaps/overlaps)
- only the last slab is "and above"; each "to" is more than its "from"
- every rate between 0% and 60% (catches "11" typed instead of "0.11"); rates never go down
- fixed tax of each slab = fixed tax before + rate × width (catches typos in the table)
- surcharge rate 0–50% with an income limit above 0; medical exemption 0–100%; bank final rate 0–50%
- official source written; effective dates inside the tax year (1 Jul to 30 Jun)
- warnings: first slab not 0%, very few slabs, tax at some income changes by more than half, or the rules are
  exactly the same as the version in use

**One-person demo:** a rule set must be approved by someone other than the person who entered it. To show the whole
flow alone, either create a second admin (`python scripts/create_admin.py admin2@filerflow.local "Second Admin"
"Admin12345"`) or put `RULES_NEED_SECOND_PERSON=false` in `backend/.env` and restart the backend.

---

## 4. Tools used for M4

| Tool | Used for |
|---|---|
| **Python 3.12/3.13** | the engine and rule checks |
| **`decimal.Decimal`** (Python standard library) | exact money maths (no float rounding errors); whole rupees with ROUND_HALF_UP like IRIS |
| **FastAPI** | the API: `/api/tax-rules…` (rules), `/api/workspaces/{id}/return…` (calculation), `/api/returns/{id}` |
| **Pydantic** | validating what the screens send |
| **SQLAlchemy 2 + PostgreSQL (Supabase)** | tables `tax_rule_sets`, `return_drafts`, `prepared_tax_returns`; rules stored as **JSONB** |
| **pytest** | known-answer tests (34 tests: slabs for 2026 and 2027, surcharge, medical exemption, refunds, reconciliation, rule checks) |
| **React 19 + Vite** | Tax rules screens, tax return pages, Form 114(1) |
| Official sources | Finance Act 2025 (TY2026) and Finance Act 2026 (TY2027) First Schedule, Second Schedule clause (139), FBR withholding tax card (s.151) |

No AI or machine-learning library is used in M4 on purpose: the SRDS says tax must come only from approved,
versioned rules.

---

## 5. API added in this update (try it in Swagger at http://localhost:8000/docs)

| Method and path | Who | What |
|---|---|---|
| `GET /api/tax-rules` | everyone logged in | Taxpayers see approved rules; checkers also see submitted/retired; Admin sees drafts too |
| `GET /api/tax-rules/options` | everyone logged in | years, categories, whether you can edit/check, number waiting |
| `GET /api/tax-rules/{id}` | as above | one rule set with its check report |
| `POST /api/tax-rules` | Admin | start a DRAFT for a tax year (copy of newest rules) |
| `PUT /api/tax-rules/{id}` | Admin | save a DRAFT |
| `POST /api/tax-rules/{id}/check` | Admin / verified consultant | check values on screen (not saved) and get sample results |
| `POST /api/tax-rules/{id}/submit` | Admin | send for checking (only if all checks pass) |
| `POST /api/tax-rules/{id}/approve` | a different Admin or verified consultant | approve; the old version is retired |
| `POST /api/tax-rules/{id}/send-back` | same | back to DRAFT with a note |
| `DELETE /api/tax-rules/{id}` | Admin | delete a DRAFT |

Audit events: `TAX_RULES_DRAFT_CREATED`, `TAX_RULES_EDITED`, `TAX_RULES_SUBMITTED`, `TAX_RULES_SENT_BACK`,
`TAX_RULES_APPROVED`, `TAX_RULES_DRAFT_DELETED` (Admin → Audit log).

---

## 6. What M4 still does not do (say this honestly in the viva)

- Only the **salaried** category has an engine. Business, property and capital-gains income need new rule fields
  and engine steps (the rule set already has a `category` column for them).
- Tax credits (donations, pension, u/s 61–63) and other adjustable taxes beyond the common ones are not calculated yet.
- Readiness check, the taxpayer's final approval of an exact return version, and the structured return export are
  M6/M8 work.
