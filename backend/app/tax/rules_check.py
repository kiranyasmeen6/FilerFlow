"""M4 Deterministic Tax Rules: checks for a tax rule set that the Admin types in.

The Admin is not a tax expert: they copy the new slabs and rates from the Finance Act / FBR into the form. A typo
here would change the tax of every taxpayer, so before a rule set can be sent for checking (and again before it is
approved) it must pass these checks. Nothing here decides tax; it only checks that the data is complete and
consistent, works out the fixed amounts of each slab, and shows sample results so a second person can compare them
with the official table.

Rule set format (stored in tax_rule_sets.rules, read by engine.calculate):
    {
      "category": "SALARIED",
      "slabs": [{"from": 0, "to": 600000, "fixed": 0, "rate": "0"}, ..., {"from": 4100000, "to": null, ...}],
      "surcharge": {"rate": "0.09", "income_above": 10000000, "section": "4AB"} or null,
      "medical_allowance_exempt_pct_of_basic": "0.10",
      "profit_on_debt_final_rate": "0.20",
      "salaried_rates_min_salary_share": "0.75"
    }
Rates are stored as fractions (0.11 = 11%) in strings so they are exact Decimals.
"""
from decimal import Decimal, InvalidOperation

from .engine import calculate, slab_tax

CATEGORIES = {"SALARIED": "Salaried individual"}  # the engine supports salaried individuals in this release

# Incomes used for the "sample results" table: every common slab edge plus a few high incomes.
SAMPLE_INCOMES = [600_000, 1_000_000, 1_200_000, 1_800_000, 2_200_000, 3_200_000, 4_100_000, 5_600_000,
                  7_000_000, 10_000_000, 12_000_000]

REQUIRED_KEYS = ("medical_allowance_exempt_pct_of_basic", "profit_on_debt_final_rate")


def _dec(v, name: str, errors: list[str]) -> Decimal | None:
    if v is None or v == "":
        errors.append(f"{name} is empty.")
        return None
    try:
        d = Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        errors.append(f"{name} is not a number: {v!r}.")
        return None
    if not d.is_finite():
        errors.append(f"{name} is not a number: {v!r}.")
        return None
    return d


def _rate_text(d: Decimal) -> str:
    """0.110000 -> '0.11', 0E-8 -> '0' (same style as the seeded official rules)."""
    t = format(d.normalize(), "f")
    return t if t != "-0" else "0"


def work_out_fixed(slabs: list[dict]) -> list[dict]:
    """Fixed tax of each slab = fixed tax of the slab before + its rate x its width. The first slab's fixed is 0.
    This is how the Finance Act tables are built, so the Admin only has to type 'to' and 'rate'."""
    out = []
    fixed = Decimal(0)
    prev = None
    for s in slabs:
        if prev is not None:
            fixed += (Decimal(str(prev["to"])) - Decimal(str(prev["from"]))) * Decimal(str(prev["rate"]))
        row = dict(s)
        row["fixed"] = int(fixed) if fixed == fixed.to_integral_value() else str(fixed)
        out.append(row)
        prev = s
    return out


def normalise(raw: dict, category: str = "SALARIED") -> tuple[dict, list[str]]:
    """Turn what the form sent into the stored format. Returns (rules, errors). 'from' of each slab is taken from the
    'to' of the slab before, so slabs can never have gaps or overlaps."""
    errors: list[str] = []
    raw = raw or {}
    slabs_in = raw.get("slabs") or []
    if not isinstance(slabs_in, list) or not slabs_in:
        errors.append("Add at least one tax slab.")
        slabs_in = []
    slabs = []
    lo = Decimal(0)
    for n, s in enumerate(slabs_in, start=1):
        last = n == len(slabs_in)
        to_raw = (s or {}).get("to")
        to = None
        if to_raw not in (None, ""):
            to = _dec(to_raw, f"Slab {n}: 'to' amount", errors)
        if to is None and not last and to_raw in (None, ""):
            errors.append(f"Slab {n}: only the last slab can be 'and above'. Type the upper limit.")
        if to is not None and to <= lo:
            errors.append(f"Slab {n}: the upper limit ({to:,.0f}) must be more than the lower limit ({lo:,.0f}).")
        rate = _dec((s or {}).get("rate"), f"Slab {n}: rate", errors)
        if rate is not None and not (Decimal(0) <= rate <= Decimal("0.6")):
            errors.append(f"Slab {n}: rate must be between 0% and 60% (it is {rate * 100:f}%).")
        row = {"from": int(lo), "to": (int(to) if to is not None else None),
               "fixed": (s or {}).get("fixed", 0), "rate": _rate_text(rate) if rate is not None else "0"}
        slabs.append(row)
        if to is not None and to > lo:
            lo = to
    if slabs and slabs[-1]["to"] is not None:
        errors.append("The last slab must be 'and above' (leave its 'to' amount empty).")
    computed = work_out_fixed(slabs) if not errors else slabs
    # keep what the form sent for 'fixed' only to compare in validate(); store the worked-out value
    rules = {"category": category, "slabs": computed}

    sc = raw.get("surcharge")
    if sc:
        r = _dec(sc.get("rate"), "Surcharge rate", errors)
        above = _dec(sc.get("income_above"), "Surcharge 'income above' amount", errors)
        if r is not None and not (Decimal(0) < r <= Decimal("0.5")):
            errors.append("Surcharge rate must be more than 0% and at most 50%.")
        if above is not None and above <= 0:
            errors.append("Surcharge 'income above' amount must be more than 0.")
        rules["surcharge"] = {"rate": _rate_text(r) if r is not None else "0",
                              "income_above": int(above) if above is not None else 0,
                              "section": str(sc.get("section") or "4AB").strip()[:10]}
    else:
        rules["surcharge"] = None

    for key, label, top in (("medical_allowance_exempt_pct_of_basic", "Medical allowance exemption", Decimal(1)),
                            ("profit_on_debt_final_rate", "Final tax rate on bank profit", Decimal("0.5"))):
        d = _dec(raw.get(key), label, errors)
        if d is not None and not (Decimal(0) <= d <= top):
            errors.append(f"{label} must be between 0% and {top * 100:.0f}%.")
        rules[key] = _rate_text(d) if d is not None else "0"
    share = raw.get("salaried_rates_min_salary_share", "0.75")
    d = _dec(share, "Salary share for salaried rates", errors)
    rules["salaried_rates_min_salary_share"] = _rate_text(d) if d is not None else "0.75"
    return rules, errors


def validate(rules: dict) -> tuple[list[str], list[str]]:
    """Checks on a stored rule set. Errors block 'send for checking' and 'approve'; warnings are for the checker."""
    errors: list[str] = []
    warnings: list[str] = []
    slabs = rules.get("slabs") or []
    if not slabs:
        return ["Add at least one tax slab."], warnings
    if Decimal(str(slabs[0]["from"])) != 0:
        errors.append("The first slab must start at 0.")
    for n, (a, b) in enumerate(zip(slabs, slabs[1:]), start=1):
        if a["to"] is None or Decimal(str(a["to"])) != Decimal(str(b["from"])):
            errors.append(f"Slab {n + 1} must start where slab {n} ends (no gaps or overlaps).")
    if slabs[-1]["to"] is not None:
        errors.append("The last slab must be 'and above'.")
    if errors:
        return errors, warnings
    expected = work_out_fixed(slabs)
    for n, (s, e) in enumerate(zip(slabs, expected), start=1):
        if Decimal(str(s["fixed"])) != Decimal(str(e["fixed"])):
            errors.append(f"Slab {n}: fixed tax {Decimal(str(s['fixed'])):,.0f} does not match the slabs before it "
                          f"({Decimal(str(e['fixed'])):,.0f}). Re-check the 'to' amounts and rates.")
    rates = [Decimal(str(s["rate"])) for s in slabs]
    if any(b < a for a, b in zip(rates, rates[1:])):
        errors.append("Rates must go up (or stay the same) from one slab to the next.")
    if rates[0] != 0:
        warnings.append("The first slab is not 0%. In Pakistan the first slab has always been tax-free; check the Finance Act.")
    if len(slabs) < 3:
        warnings.append("Only a few slabs were entered. The salaried table usually has 6 to 8 slabs.")
    for key in REQUIRED_KEYS:
        if key not in rules:
            errors.append(f"'{key}' is missing.")
    sc = rules.get("surcharge")
    if sc and Decimal(str(sc.get("income_above", 0))) <= 0:
        errors.append("Surcharge 'income above' amount must be more than 0.")
    return errors, warnings


def sample_taxes(rules: dict, tax_year: int, incomes=SAMPLE_INCOMES) -> list[dict]:
    """Tax on a few taxable incomes, using the real engine (so the checker sees exactly what taxpayers will get)."""
    out = []
    for inc in incomes:
        r = calculate({"employer_name": "Sample", "basic_salary": inc, "auto_reconcile": False,
                       "auto_balance_expenses": False, "assume_tax_deducted": False}, rules, tax_year)
        tax, slab = slab_tax(Decimal(inc), rules["slabs"])
        out.append({"income": inc, "tax": r["summary"]["normal_tax"],
                    "slab_from": slab["from"], "slab_rate": slab["rate"]})
    return out


def compare(new: dict, old: dict | None, tax_year: int) -> list[dict]:
    """Sample incomes side by side: these rules vs the rules taxpayers use now."""
    a = sample_taxes(new, tax_year)
    if old is None:
        return [{**x, "current_tax": None, "difference": None} for x in a]
    b = {x["income"]: x["tax"] for x in sample_taxes(old, tax_year)}
    return [{**x, "current_tax": b[x["income"]],
             "difference": str(Decimal(x["tax"]) - Decimal(b[x["income"]]))} for x in a]
