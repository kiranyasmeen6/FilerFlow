"""Deterministic tax calculation and wealth reconciliation for a salaried individual (Return 114(1)).

No AI here. The same inputs and the same rule set always give the same result. Every number in the result
has a step in the breakdown and, where IRIS has one, the IRIS field code it goes into.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

ZERO = Decimal("0")

# ------------------------------------------------------------------ input fields (shown on the Tax Return page)
# key, label, help text, IRIS code (where the value is typed in IRIS)
SECTIONS = [
    # ---------------- IRIS: Employment
    {
        "id": "salary", "group": "Employment", "title": "Salary",
        "intro": "Annual amounts for the whole tax year, from your salary certificate or salary slips.",
        "fields": [
            ("employer_name", "Employer name", "As written on your salary certificate.", None, "text"),
            ("employer_ntn", "Employer NTN / Reg No (optional)", "Shown on the salary certificate / tax deduction certificate.", None, "text"),
            ("months_covered", "Months of salary in this year", "12 if you worked the full year (July to June).", None, "int"),
            ("basic_salary", "Basic pay", "Part of Pay, Wages or Other Remuneration.", "1009", "money"),
            ("bonus", "Bonus, overtime, commission", "Part of Pay, Wages or Other Remuneration.", "1009", "money"),
            ("house_rent_allowance", "House rent allowance", "", "1049", "money"),
            ("medical_allowance", "Medical allowance", "Up to 10% of basic pay is exempt if your employer does not give free medical treatment.", "1049", "money"),
            ("conveyance_allowance", "Conveyance allowance", "", "1049", "money"),
            ("other_allowances", "Utility, special and other allowances", "", "1049", "money"),
            ("salary_arrears", "Arrears of salary", "Salary of earlier years paid to you this year.", "1010", "money"),
            ("perquisites", "Value of perquisites (incl. transport monetization)", "Company car, free house etc. Only if your certificate shows them.", "1089", "money"),
            ("medical_facility_provided", "My employer gives free medical treatment or pays my medical bills", "If ticked, the medical allowance is fully taxable.", None, "bool"),
        ],
    },
    {
        "id": "taxdeductions", "group": "Employment", "title": "Tax Deductions",
        "intro": "Tax your employer deducted from your salary during the year (shown on your salary certificate).",
        "fields": [
            ("tax_salary_149", "Salary of Employees u/s 149: tax deducted", "Total for the year from the salary certificate.", "64020004", "money"),
        ],
    },
    # ---------------- IRIS: Tax Chargeable / Payments
    {
        "id": "allowances", "group": "Tax Chargeable / Payments", "title": "Allowances, Reductions and Credits",
        "intro": "Deductible allowances reduce your taxable income. Most salaried people only have Zakat here.",
        "fields": [
            ("zakat_paid", "Zakat deducted / paid (u/s 60)", "Zakat deducted by your bank or paid to an approved fund.", "9009", "money"),
        ],
    },
    {
        "id": "withholding", "group": "Tax Chargeable / Payments", "title": "Withholding Tax",
        "intro": "Other tax deducted from you during the year, and bank profit (taxed separately as final tax).",
        "fields": [
            ("tax_electricity_235", "Electricity bill u/s 235: tax deducted", "Total of the income tax line on your bills.", None, "money"),
            ("tax_vehicle_234", "Motor vehicle tax u/s 234", "Paid with the vehicle token tax.", None, "money"),
            ("tax_other_adjustable", "Other adjustable tax deducted", "Any other advance tax certificate.", None, "money"),
            ("bank_profit", "Profit on bank savings / deposits (u/s 151)", "From your bank statement or bank tax certificate.", None, "money"),
            ("bank_profit_tax_deducted", "Tax deducted by the bank on that profit", "", None, "money"),
        ],
    },
    # ---------------- IRIS: 116 - Wealth Statement
    {
        "id": "assets", "group": "116 - Wealth Statement", "title": "Personal Assets / Liabilities",
        "intro": "What you own and owe on 30 June (end of this tax year).",
        "fields": [
            ("asset_property", "Immovable property: house, flat, plot (cost)", "", "7002", "money"),
            ("asset_cash_hand", "Cash in hand", "Cash you held at home on 30 June.", "7012", "money"),
            ("asset_cash_bank", "Bank account(s): balance on 30 June", "From your bank statement.", "7030", "money"),
            ("asset_investment", "Investments (shares, savings certificates, funds)", "", "7006", "money"),
            ("asset_vehicle", "Motor vehicle (cost)", "", "7008", "money"),
            ("asset_precious", "Precious possession: gold and jewellery", "", "7009", "money"),
            ("asset_household", "Household effects (furniture, appliances)", "", "7010", "money"),
            ("asset_personal", "Personal items (mobile, laptop, watches)", "", "7011", "money"),
            ("asset_other", "Any other asset(s)", "", "7013", "money"),
            ("asset_others_name", "Assets held in others' name (incl. non-filer spouse / dependents)", "", "7014", "money"),
            ("liability_loans", "Payables (borrowing / loan / credits) on 30 June", "Loans you still owe at the end of the year.", "7021", "money"),
        ],
    },
    {
        "id": "reconciliation", "group": "116 - Wealth Statement", "title": "Reconciliation of Net Assets",
        "intro": "Money that came in and went out during the year, apart from your income. Net assets last year + inflows - outflows must equal net assets this year.",
        "fields": [
            ("previous_net_assets", "Net assets previous year", "From last year's wealth statement (0 if this is your first return).", "703002", "money"),
            ("inflow_loan_received", "Loan / borrowing received this year", "Adjustments in inflows.", "7034", "money"),
            ("inflow_asset_sale", "Money from selling an asset", "Adjustments in inflows.", "7034", "money"),
            ("inflow_other", "Other money received", "Adjustments in inflows.", "7034", "money"),
            ("inflow_foreign_remittance", "Foreign remittance", "", "7035", "money"),
            ("inflow_inheritance", "Inheritance", "", "7036", "money"),
            ("inflow_gifts", "Gift received", "", "7037", "money"),
            ("exp_family_contribution", "Contribution in expenses by family members", "Money family members put towards household expenses.", "7088", "money"),
            ("outflow_loan_repaid", "Loan repaid this year", "Adjustments in outflows.", "7098", "money"),
            ("outflow_gifts", "Gift given", "", "7091", "money"),
            ("exp_other", "Other personal / household expenses", "Food, groceries, clothes, bills, school fees, house help etc. for the whole year.", "7087", "money"),
            ("exp_rent", "of which: rent", "Optional break-down, added to household expenses.", "7087", "money"),
            ("exp_electricity", "of which: electricity", "Optional break-down, added to household expenses.", "7087", "money"),
            ("exp_gas", "of which: gas", "", "7087", "money"),
            ("exp_water", "of which: water", "", "7087", "money"),
            ("exp_telephone", "of which: telephone / internet", "", "7087", "money"),
            ("exp_vehicle", "of which: vehicle running", "", "7087", "money"),
            ("exp_travelling", "of which: travelling", "", "7087", "money"),
            ("exp_medical", "of which: medical", "", "7087", "money"),
            ("exp_educational", "of which: education", "", "7087", "money"),
            ("exp_functions", "of which: functions and gatherings", "", "7087", "money"),
            ("exp_donations", "of which: donations, insurance, profit on loans", "", "7087", "money"),
            ("exp_rates_taxes", "of which: rates, taxes, charges", "Income tax deducted is added for you.", "7087", "money"),
            ("auto_balance_expenses", "Let FilerFlow work out the rest of my household expenses",
             "Most people do not track every rupee spent. If ticked, money that is not in your assets is counted as household spending, so the unreconciled amount is 0.", None, "bool"),
            ("assume_tax_deducted", "My employer and bank deduct tax before paying me (FilerFlow fills missing tax deducted)",
             "If your documents do not show the tax deducted, FilerFlow uses the tax that the law makes your employer and bank deduct, like a consultant would.", None, "bool"),
            ("auto_reconcile", "Let FilerFlow balance the wealth statement for me (like a tax consultant)",
             "If the unreconciled amount is not 0, FilerFlow adds the difference to the right line and tells you what it did. You can change it.", None, "bool"),
            ("surplus_to", "Extra money that is not in your assets goes to",
             "expenses = household expenses (7087), cash = cash in hand on 30 June (7012).", None, "choice"),
        ],
    },
]

FIELD_TYPES = {f[0]: f[4] for s in SECTIONS for f in s["fields"]}
MONEY_FIELDS = [k for k, t in FIELD_TYPES.items() if t == "money"]
EXPENSE_FIELDS = [f for s in SECTIONS for f in s["fields"] if f[0].startswith("exp_") and f[0] != "exp_family_contribution"]
ASSET_FIELDS = [f for s in SECTIONS for f in s["fields"] if f[0].startswith("asset_")]


def empty_inputs() -> dict:
    out = {}
    for k, t in FIELD_TYPES.items():
        out[k] = False if t == "bool" else 12 if t == "int" else "" if t in ("text", "choice") else "0"
    out["auto_balance_expenses"] = True
    out["auto_reconcile"] = True
    out["assume_tax_deducted"] = True
    out["surplus_to"] = "expenses"
    return out


def money(v) -> Decimal:
    if v in (None, "", False):
        return ZERO
    try:
        d = Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        return ZERO
    return d if d.is_finite() else ZERO


def rupees(d: Decimal) -> Decimal:
    """IRIS works in whole rupees."""
    return d.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def clean_inputs(raw: dict) -> dict:
    """Keep only known fields with the right types. Negative amounts are not allowed."""
    base = empty_inputs()
    for k, t in FIELD_TYPES.items():
        if k not in raw:
            continue
        v = raw[k]
        if t == "money":
            base[k] = str(rupees(max(ZERO, money(v))))  # IRIS takes whole rupees
        elif t == "bool":
            base[k] = bool(v)
        elif t == "int":
            try:
                base[k] = min(12, max(1, int(v)))
            except (TypeError, ValueError):
                base[k] = 12
        elif t == "choice":
            base[k] = "cash" if str(v).strip().lower() == "cash" else "expenses"
        else:
            base[k] = str(v or "").strip()[:150]
    return base


def slab_tax(income: Decimal, slabs: list[dict]) -> tuple[Decimal, dict]:
    """Slabs are sorted from lowest. Tax = fixed amount + rate x (income above the slab's lower limit)."""
    for s in slabs:
        if s["to"] is None or income <= Decimal(str(s["to"])):
            lo = Decimal(str(s["from"]))
            tax = Decimal(str(s["fixed"])) + max(ZERO, income - lo) * Decimal(str(s["rate"]))
            return tax, s
    return ZERO, slabs[-1]


def fmt(d: Decimal) -> str:
    return f"{d:,.0f}"


def pct(r) -> str:
    return f"{(Decimal(str(r)) * 100).normalize():f}%"


def calculate(raw_inputs: dict, rules: dict, tax_year: int, extra_checks: list[dict] | None = None) -> dict:
    i = clean_inputs(raw_inputs)
    m = {k: money(i[k]) for k in MONEY_FIELDS}
    steps: list[dict] = []
    issues: list[dict] = list(extra_checks or [])

    def step(label, amount, detail="", code=None):
        steps.append({"label": label, "amount": str(rupees(amount)), "detail": detail, "code": code})

    # ---------- 1. salary
    basic = m["basic_salary"]
    allowances = m["house_rent_allowance"] + m["medical_allowance"] + m["conveyance_allowance"] + m["other_allowances"]
    pay = basic + m["bonus"]
    gross_salary = pay + allowances + m["salary_arrears"] + m["perquisites"]
    exempt_pct = Decimal(str(rules.get("medical_allowance_exempt_pct_of_basic", "0")))
    medical_exempt = ZERO if i["medical_facility_provided"] else min(m["medical_allowance"], basic * exempt_pct)
    medical_exempt = rupees(medical_exempt)
    taxable_salary = gross_salary - medical_exempt
    step("Gross salary (pay + allowances + arrears + perquisites)", gross_salary,
         f"{fmt(pay)} + {fmt(allowances)} + {fmt(m['salary_arrears'])} + {fmt(m['perquisites'])}")
    step("Less: exempt medical allowance", -medical_exempt,
         "Employer provides medical facility, so no exemption." if i["medical_facility_provided"] else
         f"Lower of medical allowance {fmt(m['medical_allowance'])} and {pct(exempt_pct)} of basic salary {fmt(basic * exempt_pct)}")
    step("Income from salary", taxable_salary, "", "1000")

    # ---------- 2. taxable income
    total_income = taxable_salary
    zakat = min(m["zakat_paid"], total_income)
    taxable_income = rupees(total_income - zakat)
    step("Total income", total_income, "Salary only (bank profit is taxed separately as final tax).", "9000")
    step("Less: Zakat (deductible allowance u/s 60)", -zakat, "", "9009")
    step("Taxable income", taxable_income, "", "9100")

    # ---------- 3. tax on taxable income (salaried slabs)
    tax, slab = slab_tax(taxable_income, rules["slabs"])
    tax = rupees(tax)
    lo = Decimal(str(slab["from"]))
    slab_text = (f"Slab {fmt(lo)} to {fmt(Decimal(str(slab['to']))) if slab['to'] is not None else 'above'}: "
                 f"{fmt(Decimal(str(slab['fixed'])))} + {pct(slab['rate'])} of the amount above {fmt(lo)}")
    if taxable_income > lo:
        slab_text += f" = {fmt(Decimal(str(slab['fixed'])))} + {fmt(rupees((taxable_income - lo) * Decimal(str(slab['rate']))))}"
    step("Tax on taxable income (salaried rates)", tax, slab_text)
    surcharge = ZERO
    sc = rules.get("surcharge")
    if sc and taxable_income > Decimal(str(sc["income_above"])):
        surcharge = rupees(tax * Decimal(str(sc["rate"])))
        step(f"Surcharge u/s {sc.get('section', '4AB')} ({pct(sc['rate'])} of tax)", surcharge,
             f"Taxable income is above {fmt(Decimal(str(sc['income_above'])))}")
    normal_tax = tax + surcharge
    step("Normal income tax", normal_tax, "", "920000")

    # ---------- 4. final tax on bank profit
    pod_rate = Decimal(str(rules.get("profit_on_debt_final_rate", "0")))
    final_tax = rupees(m["bank_profit"] * pod_rate)
    if m["bank_profit"] > 0:
        step(f"Final tax on bank profit ({pct(pod_rate)} of {fmt(m['bank_profit'])})", final_tax, "Section 7B", "920100")
    tax_chargeable = normal_tax + final_tax
    step("Tax chargeable", tax_chargeable, "", "9200")

    # ---------- 5. taxes already paid
    # A salaried person is paid after tax: the employer deducts salary tax every month (u/s 149) and the bank deducts
    # final tax on profit (u/s 151) before the money reaches the account. When the documents do not show those
    # deductions, a consultant uses what the law makes them deduct, so nothing is wrongly shown as payable.
    tax_assumed = []
    if i["assume_tax_deducted"]:
        salary_due = normal_tax
        got = m["tax_salary_149"]
        if gross_salary > 0 and salary_due > 0:
            if got == 0:
                m["tax_salary_149"] = salary_due
                tax_assumed.append(("tax_salary_149", "64020004", salary_due,
                    f"Your documents do not show the tax your employer deducted, so FilerFlow used the tax due on your "
                    f"salary ({fmt(salary_due)}). Employers must deduct this every month u/s 149 before paying salary. "
                    f"Check it against your employer's yearly tax deduction certificate."))
            elif got < salary_due and (salary_due - got) <= max(Decimal(1000), salary_due * Decimal("0.05")):
                m["tax_salary_149"] = salary_due
                tax_assumed.append(("tax_salary_149", "64020004", salary_due - got,
                    f"The tax on your slips ({fmt(got)}) is a little less than the tax due on the yearly salary "
                    f"({fmt(salary_due)}). This small difference comes from rounding and missing months, so FilerFlow "
                    f"used {fmt(salary_due)}. Check it against your employer's certificate."))
        if m["bank_profit"] > 0 and m["bank_profit_tax_deducted"] == 0 and final_tax > 0:
            m["bank_profit_tax_deducted"] = final_tax
            tax_assumed.append(("bank_profit_tax_deducted", "64000101", final_tax,
                f"Your bank statement does not show the tax on profit, so FilerFlow used {fmt(final_tax)} "
                f"({pct(pod_rate)} of {fmt(m['bank_profit'])}), which banks deduct u/s 151 before crediting profit."))
    for key, code, amt, why in tax_assumed:
        issues.append({"level": "info", "code": "TAX_ASSUMED", "message": why})
    adjustable = {
        "tax_salary_149": m["tax_salary_149"], "tax_electricity_235": m["tax_electricity_235"],
        "tax_vehicle_234": m["tax_vehicle_234"], "tax_other_adjustable": m["tax_other_adjustable"],
    }
    adjustable_total = sum(adjustable.values(), ZERO)
    final_deducted = m["bank_profit_tax_deducted"]
    step("Adjustable tax already deducted", -adjustable_total, "Salary u/s 149, electricity, vehicle and others", "640000")
    if final_deducted > 0 or final_tax > 0:
        step("Tax deducted by the bank on profit (u/s 151)", -final_deducted, "", "64000101")
    tax_paid = adjustable_total + final_deducted
    balance = tax_chargeable - tax_paid
    step("Tax payable" if balance > 0 else "Tax refundable" if balance < 0 else "Nothing to pay",
         abs(balance), "Tax chargeable minus tax already paid", "9203" if balance > 0 else "9210")

    # ---------- 6. personal expenses and wealth reconciliation (IRIS Wealth Statement 116)
    expense_lines = []
    tax_outflow = m["tax_salary_149"] + final_deducted + zakat
    for key, label, _h, code, _t in EXPENSE_FIELDS:
        amt = m[key]
        note = ""
        if key == "exp_rates_taxes" and tax_outflow > 0:
            amt += tax_outflow
            note = f"includes income tax and Zakat deducted {fmt(tax_outflow)}"
        expense_lines.append({"key": key, "code": code, "label": label, "amount": str(rupees(amt)), "note": note})
    personal_expenses = sum((Decimal(x["amount"]) for x in expense_lines), ZERO)

    asset_lines = [(k, l, c) for k, l, _h, c, _t in ASSET_FIELDS]
    total_assets = sum((m[k] for k, _l, _c in asset_lines), ZERO)
    total_liabilities = m["liability_loans"]
    net_assets = total_assets - total_liabilities
    previous = m["previous_net_assets"]
    increase = net_assets - previous

    adjustments_in = m["inflow_loan_received"] + m["inflow_asset_sale"] + m["inflow_other"]
    inflow_lines = [
        ("7031", "Income declared as per return subject to normal tax", taxable_salary),
        ("7032", "Income declared as per return exempt from tax", medical_exempt),
        ("7033", "Income subject to final / fixed tax (bank profit)", m["bank_profit"]),
        ("7034", "Adjustments in inflows (loan received, asset sold, other)", adjustments_in),
        ("7035", "Foreign remittance", m["inflow_foreign_remittance"]),
        ("7036", "Inheritance", m["inflow_inheritance"]),
        ("7037", "Gift", m["inflow_gifts"]),
        ("7088", "Contribution in expenses by family members", m["exp_family_contribution"]),
    ]
    inflows = sum((a for _c, _l, a in inflow_lines), ZERO)

    def outflow_list():
        return [
            ("7089", "Personal expenses", personal_expenses),
            ("7098", "Adjustments in outflows (loan repaid)", m["outflow_loan_repaid"]),
            ("7091", "Gift", m["outflow_gifts"]),
        ]
    outflows = sum((a for _c, _l, a in outflow_list()), ZERO)
    expected_net_assets = previous + inflows - outflows
    unreconciled = rupees(expected_net_assets - net_assets)
    auto_household = ZERO
    adjustments = []  # what FilerFlow changed to balance the statement, shown to the person

    def add_to_household(amount, why):
        nonlocal personal_expenses, outflows, expected_net_assets
        for x in expense_lines:
            if x["key"] == "exp_other":
                x["amount"] = str(Decimal(x["amount"]) + amount)
                x["note"] = (x["note"] + "; " if x["note"] else "") + f"includes {fmt(amount)} added by FilerFlow to balance the wealth statement"
        personal_expenses += amount
        outflows += amount
        expected_net_assets -= amount
        adjustments.append({"field": "exp_other", "code": "7087", "label": "Other personal / household expenses",
                            "amount": str(rupees(amount)), "reason": why})

    if i["auto_balance_expenses"] and unreconciled > 0:
        # the person does not know their spending: money received but not saved in an asset = household spending
        auto_household = unreconciled
        add_to_household(unreconciled, "You said you do not know your household spending, so money that is not in "
                                        "your assets is counted as household spending.")
        unreconciled = rupees(expected_net_assets - net_assets)

    # A consultant never "balances" a gap that is far bigger than the person's whole income: that means a value is wrong.
    income_in = inflows
    limit = max(Decimal(5_000_000), income_in * 3)
    unrealistic = i["auto_reconcile"] and abs(unreconciled) > limit
    if unrealistic:
        biggest = max(((m[k], l, c) for k, l, c in asset_lines), default=(ZERO, "", ""))
        issues.append({"level": "error", "code": "UNREALISTIC_GAP",
                       "message": f"The unreconciled amount ({fmt(unreconciled)}) is far more than your income, so FilerFlow did "
                                  f"not balance it automatically: a value is probably wrong. Check your biggest asset, "
                                  f"{biggest[1]} ({biggest[2]}) = {fmt(biggest[0])}, and the bank balances read from your "
                                  f"statements."})
    if unrealistic:
        pass
    elif i["auto_reconcile"] and unreconciled > 0:
        # Income was more than spending + growth in assets. A consultant puts this on the outflow side
        # (spending the person did not count) or, if the person says they saved it, as cash in hand.
        gap = unreconciled
        if i["surplus_to"] == "cash":
            m["asset_cash_hand"] += gap
            total_assets += gap
            net_assets += gap
            increase += gap
            adjustments.append({"field": "asset_cash_hand", "code": "7012", "label": "Cash in hand",
                                "amount": str(rupees(gap)),
                                "reason": "Income that was not spent and is not in another asset is shown as cash you "
                                          "held on 30 June. Make sure you really had this cash, because it becomes "
                                          "part of next year's opening wealth."})
        else:
            add_to_household(gap, "Your income was more than the expenses you entered plus the increase in your "
                                  "assets. Most people under-count small daily spending, so a consultant adds the "
                                  "difference to household expenses. If you saved this money in cash, choose "
                                  "'cash in hand' instead.")
        unreconciled = rupees(expected_net_assets - net_assets)
    elif i["auto_reconcile"] and unreconciled < 0:
        # Assets grew more than income explains: money came from somewhere. A consultant records it as a gift
        # from family (inflow), which the person must be able to show.
        gap = -unreconciled
        m["inflow_gifts"] += gap
        inflow_lines = [(c, l, a + gap) if c == "7037" else (c, l, a) for c, l, a in inflow_lines]
        inflows += gap
        expected_net_assets += gap
        adjustments.append({"field": "inflow_gifts", "code": "7037", "label": "Gift received",
                            "amount": str(rupees(gap)),
                            "reason": "Your assets are more than your income and other money received can explain. "
                                      "A consultant records the difference as a gift from family (parents, spouse, "
                                      "children). Keep it only if someone really gave you this, and keep proof "
                                      "(bank transfer or gift deed). Otherwise correct your asset values, or add the "
                                      "real source: last year's net assets, a loan, or money from selling something."})
        unreconciled = rupees(expected_net_assets - net_assets)

    for adj in adjustments:
        level = "warning" if adj["field"] == "inflow_gifts" else "info"
        issues.append({"level": level, "code": "AUTO_RECONCILE",
                       "message": f"FilerFlow added {fmt(Decimal(adj['amount']))} to {adj['label']} ({adj['code']}) "
                                  f"so the unreconciled amount is 0. {adj['reason']}"})
    outflow_lines = outflow_list()

    reconciliation = {
        "previous_net_assets": str(rupees(previous)),
        "inflows": str(rupees(inflows)),
        "inflow_lines": [{"code": c, "label": l, "amount": str(rupees(a))} for c, l, a in inflow_lines],
        "outflows": str(rupees(outflows)),
        "outflow_lines": [{"code": c, "label": l, "amount": str(rupees(a))} for c, l, a in outflow_lines],
        "expected_net_assets": str(rupees(expected_net_assets)),
        "net_assets": str(rupees(net_assets)),
        "increase_in_net_assets": str(rupees(increase)),
        "unreconciled": str(unreconciled),
        "adjustments": adjustments,
        "formula": "Net assets last year + inflows - outflows = net assets this year",
    }
    if unreconciled > 0:
        issues.append({"level": "error", "code": "UNRECONCILED",
                       "message": f"Unreconciled amount is {fmt(unreconciled)}. Your income was more than your spending "
                                  f"plus the increase in your assets. Add the missing household expenses, or an asset you "
                                  f"bought or cash you still hold."})
    elif unreconciled < 0:
        issues.append({"level": "error", "code": "UNRECONCILED",
                       "message": f"Unreconciled amount is {fmt(unreconciled)}. Your assets grew by {fmt(-unreconciled)} "
                                  f"more than your income allows. Check asset values, or add money you received "
                                  f"(gift, loan, sale of an asset, family contribution), or reduce expenses entered twice."})

    # ---------- 7. checks
    if gross_salary <= 0:
        issues.append({"level": "error", "code": "NO_SALARY", "message": "Salary income is empty. Add your annual salary."})
    if not i["employer_name"]:
        issues.append({"level": "error", "code": "NO_EMPLOYER", "message": "Employer name is missing."})
    if gross_salary > 0 and m["tax_salary_149"] == 0 and tax > 0:
        issues.append({"level": "warning", "code": "NO_SALARY_TAX",
                       "message": "No tax deducted from salary is entered, but tax is due on this salary. Check your salary certificate."})
    elif gross_salary > 0 and m["tax_salary_149"] < normal_tax:
        issues.append({"level": "warning", "code": "SALARY_UNDER_DEDUCTED",
                       "message": f"Your employer deducted {fmt(m['tax_salary_149'])}, but the tax due on your salary is "
                                  f"{fmt(normal_tax)}. The difference of {fmt(normal_tax - m['tax_salary_149'])} is payable "
                                  f"by you. Before paying, check that all your salary slips or the yearly tax certificate "
                                  f"are uploaded, because a missing month is the usual reason."})
    if m["bank_profit"] > 0 and final_deducted != final_tax:
        diff = final_tax - final_deducted
        issues.append({"level": "warning", "code": "BANK_TAX_DIFF",
                       "message": f"The bank deducted {fmt(final_deducted)} but final tax at {pct(pod_rate)} is {fmt(final_tax)} "
                                  f"({'you pay' if diff > 0 else 'you get back'} {fmt(abs(diff))}). Check the bank's tax certificate."})
    if i["months_covered"] < 12:
        issues.append({"level": "info", "code": "PART_YEAR",
                       "message": f"Salary covers {i['months_covered']} month(s) of the year. Make sure amounts are for those months only."})

    # ---------- 8. IRIS Form 114(1) mapping
    form = build_form(i, m, {
        "gross_salary": gross_salary, "medical_exempt": medical_exempt, "taxable_salary": taxable_salary,
        "allowances": allowances, "pay": pay, "total_income": total_income, "zakat": zakat,
        "taxable_income": taxable_income, "normal_tax": normal_tax, "final_tax": final_tax,
        "tax_chargeable": tax_chargeable, "adjustable": adjustable, "adjustable_total": adjustable_total,
        "final_deducted": final_deducted, "balance": balance, "expense_lines": expense_lines,
        "personal_expenses": personal_expenses, "asset_lines": asset_lines, "total_assets": total_assets,
        "total_liabilities": total_liabilities, "net_assets": net_assets, "previous": previous,
        "inflows": inflows, "outflows": outflows, "unreconciled": unreconciled, "inflow_lines": inflow_lines,
        "outflow_lines": outflow_lines, "surcharge": surcharge, "increase": increase, "adjustments": adjustments,
    })

    blocking = [x for x in issues if x["level"] == "error"]
    return {
        "inputs": i,
        "tax_year": tax_year,
        "summary": {
            "gross_salary": str(rupees(gross_salary)), "taxable_income": str(taxable_income),
            "normal_tax": str(normal_tax), "surcharge": str(surcharge), "final_tax": str(final_tax),
            "tax_chargeable": str(tax_chargeable), "tax_paid": str(rupees(tax_paid)),
            "balance": str(rupees(balance)),
            "balance_text": "Tax payable" if balance > 0 else "Tax refundable" if balance < 0 else "Nothing to pay",
            "personal_expenses": str(rupees(personal_expenses)), "net_assets": str(rupees(net_assets)),
            "unreconciled": str(unreconciled), "auto_household_expenses": str(auto_household),
            "tax_assumed": [{"field": k, "code": c, "amount": str(rupees(a)), "reason": w} for k, c, a, w in tax_assumed],
            "average_rate": f"{(tax_chargeable / gross_salary * 100):.2f}%" if gross_salary > 0 else "0.00%",
        },
        "steps": steps,
        "reconciliation": reconciliation,
        "issues": issues,
        "ready": not blocking,
        "form": form,
    }


def build_form(i: dict, m: dict, c: dict) -> list[dict]:
    """Return 114(1) and Wealth Statement 116 laid out like IRIS: the same left-menu groups, pages, blocks,
    column headings and field codes, so each value can be copied into the same place in IRIS.
    A row's "values" line up with its block's "columns". None = cell left empty in IRIS."""
    R = lambda d: None if d is None else str(rupees(d))  # noqa: E731

    def row(code, label, values, level=1, bold=False, note=""):
        vals = [R(v) for v in values]
        return {"code": code, "label": label, "values": vals, "amount": next((v for v in vals if v is not None), "0"),
                "level": level, "bold": bold, "note": note}

    def page(pid, group, title, blocks):
        return {"id": pid, "group": group, "title": title, "blocks": blocks}

    def block(title, columns, rows):
        return {"title": title, "columns": columns, "rows": rows}

    a = c["adjustable"]
    gross, exempt, taxable = c["gross_salary"], c["medical_exempt"], c["taxable_salary"]
    SAL_COLS = ["Total Income", "Subject to Final Tax", "Subject to Exemption", "Subject to Normal Income"]
    salary = page("salary", "Employment", "Salary", [block(i.get("employer_name") or "Employer", SAL_COLS, [
        row("1000", "Total Income from Salary", [gross, ZERO, exempt, taxable], 0, True),
        row("1009", "Pay, Wages or Other Remuneration", [c["pay"], None, None, c["pay"]], note="Basic pay + bonus / overtime"),
        row("1049", "Allowances", [c["allowances"], None, exempt or None, c["allowances"] - exempt],
            note="House rent, medical, conveyance, utility and other allowances" + (f"; medical allowance {fmt(exempt)} exempt" if exempt else "")),
        row("1010", "Arrears of Salary", [m["salary_arrears"], None, None, m["salary_arrears"]]),
        row("1008", "Pension / Annuity u/s 12(2)(f)", [None, None, None, None]),
        row("1059", "Expenditure Reimbursement", [None, None, None, None]),
        row("1089", "Value of Perquisites (including Transport Monetization for Government Servants)",
            [m["perquisites"], None, None, m["perquisites"]]),
        row("1099", "Profits in Lieu of or in Addition to Pay, Wages or Other Remuneration", [None, None, None, None]),
    ])])
    tax_deductions = page("taxdeductions", "Employment", "Tax Deductions", [
        block("Adjustable Tax", ["Taxable Amount", "Tax Deducted"], [
            row("640000", "Adjustable Tax", [gross, a["tax_salary_149"]], 0, True),
            row("64020004", "Salary of Employees u/s 149", [gross, a["tax_salary_149"]]),
            row("64020005", "Directorship Fee u/s 149(3)", [None, None]),
        ]),
    ])
    allowances = page("allowances", "Tax Chargeable / Payments", "Allowances, Reductions and Credits", [
        block("Deductible Allowances", ["Total", "Inadmissible", "Admissible"], [
            row("9009", "Deductible Allowances (Zakat u/s 60)", [c["zakat"], ZERO if c["zakat"] else None, c["zakat"]], 0, True)]),
        block("Tax Reductions", ["Total Amount", "Tax Chargeable", "Tax Reduced"], [row("9309", "Tax Reductions", [None, None, None], 0, True)]),
        block("Tax Credits", ["Eligible Amount", "Ineligible Amount", "Tax Credit"], [row("9329", "Tax Credits", [None, None, None], 0, True)]),
    ])
    other_adj = [
        ("—", "Electricity Bill of Domestic Consumer u/s 235", a["tax_electricity_235"]),
        ("—", "Motor Vehicle Tax u/s 234", a["tax_vehicle_234"]),
        ("—", "Other adjustable tax", a["tax_other_adjustable"]),
    ]
    withholding = page("withholding", "Tax Chargeable / Payments", "Withholding Tax", [
        block("Adjustable Tax", ["Taxable Amount", "Tax Deducted"], [
            row("640000", "Adjustable Tax", [None, c["adjustable_total"]], 0, True),
            row("64020004", "Salary of Employees u/s 149", [gross, a["tax_salary_149"]]),
        ] + [row(code, label, [None, amt]) for code, label, amt in other_adj if amt]),
        block("Final Tax", ["Taxable Amount", "Tax Deducted", "Tax Chargeable"], [
            row("64000101", "Final Tax", [m["bank_profit"], c["final_deducted"], c["final_tax"]], 0, True),
            row("—", "Profit on Debt u/s 151 (bank profit)", [m["bank_profit"], c["final_deducted"], c["final_tax"]]),
        ]),
        block("Minimum Tax", ["Taxable Amount", "Tax Collected / Deducted", "Tax Chargeable"], [
            row("64000102", "Minimum Tax", [None, None, None], 0, True)]),
        block("Average Tax", ["Taxable Values", "Tax Deducted", "Tax Chargeable"], [
            row("64000103", "Average Tax", [None, None, None], 0, True)]),
    ])
    bal = c["balance"]
    COMP_COLS = ["Total Income", "Subject to Final Tax", "Subject to Exemption", "Subject to Normal Tax"]
    computations = page("computations", "Tax Chargeable / Payments", "Computations", [block("Computations", COMP_COLS, [
        row("1000", "Income from Salary", [gross, ZERO, exempt, taxable], 0, True),
        row("9000", "Total Income", [gross + m["bank_profit"], m["bank_profit"], exempt, taxable], 0, True),
        row("9100", "Taxable Income", [None, None, None, c["taxable_income"]], 0, True),
        row("920000", "Normal Tax", [None, None, None, c["normal_tax"] - c["surcharge"]], 0, True),
        row("9231822", "Tax on High Earning Persons u/s 4C", [None, None, None, None], 0, True),
        row("923184", "Surcharge on high earning person u/s 4AB", [None, None, None, c["surcharge"] or None], 0, True),
        row("9200", "Tax Chargeable", [None, c["final_tax"] or None, None, c["normal_tax"]], 0, True),
        row("923198", "Adjustment of Minimum Tax Paid u/s 113 in earlier Year(s)", [None, None, None, None], 0, True),
        row("92101", "Refund Adjustment of Other Year(s) against Demand of this Year", [ZERO, None, None, ZERO], 0, True),
        row("9201", "Withholding Income Tax", [None, c["adjustable_total"] + c["final_deducted"], None, None], 0, True),
        row("9203" if bal > 0 else "9210", "Income Tax Payable" if bal > 0 else "Refundable Income Tax",
            [None, None, None, abs(bal)], 0, True),
    ])])
    assets_rows = [
        row("", "Immovable Properties (Non-Business)", [None], 0, True),
        row("7002", "House, flat, plot", [m["asset_property"]]),
        row("", "Financial Assets & Investments (Non-Business)", [None], 0, True),
        row("7012", "Cash in hand", [m["asset_cash_hand"]]),
        row("7030", "Bank Account(s)", [m["asset_cash_bank"]]),
        row("7006", "Investments (shares, certificates, funds)", [m["asset_investment"]]),
        row("", "Moveable Assets (Non-Business)", [None], 0, True),
        row("7008", "Motor vehicle", [m["asset_vehicle"]]),
        row("7009", "Precious Possession (gold, jewellery)", [m["asset_precious"]]),
        row("7010", "Household effects", [m["asset_household"]]),
        row("7011", "Personal items", [m["asset_personal"]]),
        row("7013", "Any Other Asset(s)", [m["asset_other"]], 0, True),
        row("7014", "Assets held on others name (including non-filer Spouse/Dependents)", [m["asset_others_name"]], 0, True),
        row("7003", "Business Capital", [None], 0, True),
        row("7019", "Total Assets", [c["total_assets"]], 0, True),
        row("7021", "Payables (Borrowing / Loan / Credits, etc.)", [c["total_liabilities"]]),
        row("7029", "Total Liabilities", [c["total_liabilities"]], 0, True),
        row("703001", "Net Assets Current Year", [c["net_assets"]], 0, True),
    ]
    assets = page("assets", "116 - Wealth Statement", "Personal Assets / Liabilities",
                  [block("Personal Assets / Liabilities", ["Amount"], assets_rows)])
    household = sum((Decimal(x["amount"]) for x in c["expense_lines"]), ZERO)
    recon_rows = [
        row("703001", "Net Assets Current Year", [c["net_assets"]], 0, True),
        row("703002", "Net Assets Previous Year", [c["previous"]], 0, True),
        row("703003", "Increase / Decrease in Assets", [c["increase"]], 0, True),
        row("7049", "Inflows", [c["inflows"]], 0, True),
    ] + [row(code, label, [amt]) for code, label, amt in c["inflow_lines"]] + [
        row("7099", "Outflows", [c["outflows"]], 0, True),
        row("7089", "Personal Expenses", [c["personal_expenses"]]),
        row("7087", "Other Personal / Household Expenses", [household], 2,
            note="; ".join(f"{x['label'].replace('of which: ', '')} {fmt(Decimal(x['amount']))}"
                           for x in c["expense_lines"] if Decimal(x["amount"]) and x["key"] != "exp_other")),
        row("7098", "Adjustments in Outflows (loan repaid)", [m["outflow_loan_repaid"]]),
        row("7091", "Gift", [m["outflow_gifts"]]),
        row("703000", "Unreconciled Amount", [c["unreconciled"]], 0, True, note="Must be 0 before you submit in IRIS"),
    ]
    recon = page("reconciliation", "116 - Wealth Statement", "Reconciliation of Net Assets",
                 [block("Reconciliation of Net Assets", ["Amount"], recon_rows)])
    # mark the lines FilerFlow changed to balance the statement
    added = {a["code"]: a["amount"] for a in c.get("adjustments", [])}
    for pg in (assets, recon):
        for blk in pg["blocks"]:
            for r in blk["rows"]:
                if r["code"] in added and r["code"] != "7087" and r["level"] != 0:
                    r["note"] = (r["note"] + "; " if r["note"] else "") + f"includes {fmt(Decimal(added[r['code']]))} added by FilerFlow to balance"
    return [salary, tax_deductions, allowances, withholding, computations, assets, recon]
