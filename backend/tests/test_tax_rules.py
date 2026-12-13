"""M4 tests for the Admin-entered tax rules. Run from the backend folder:  python -m pytest tests -q

These need no database: they test the checks that every rule set must pass before it can be approved, and that the
engine gives the same answer from rules typed into the form as from the official seeded rules.
"""
from decimal import Decimal

from app.tax.engine import calculate
from app.tax.rules_check import compare, normalise, sample_taxes, validate, work_out_fixed
from app.tax.rules_seed import SEED

RULES = {s["tax_year"]: s["rules"] for s in SEED}


def as_form(rules: dict) -> dict:
    """What the Admin screen sends: only 'to' and 'rate' per slab (from and fixed are worked out)."""
    return {**rules, "slabs": [{"to": s["to"], "rate": s["rate"]} for s in rules["slabs"]]}


def test_seeded_rules_pass_every_check():
    for year, rules in RULES.items():
        errors, _warnings = validate(rules)
        assert errors == [], (year, errors)


def test_fixed_amounts_are_worked_out_like_the_finance_act():
    for rules in RULES.values():
        assert [s["fixed"] for s in work_out_fixed(rules["slabs"])] == [s["fixed"] for s in rules["slabs"]]


def test_rules_typed_in_the_form_give_the_same_tax_as_the_official_rules():
    for year, rules in RULES.items():
        typed, errors = normalise(as_form(rules))
        assert errors == []
        same = lambda sl: [(x["from"], x["to"], Decimal(str(x["fixed"])), Decimal(x["rate"])) for x in sl]
        assert same(typed["slabs"]) == same(rules["slabs"])
        for income in (900_000, 2_500_000, 11_000_000):
            a = calculate({"employer_name": "X", "basic_salary": income}, rules, year)["summary"]
            b = calculate({"employer_name": "X", "basic_salary": income}, typed, year)["summary"]
            assert a == b


def test_same_input_same_rules_same_output():
    i = {"employer_name": "X", "basic_salary": 3_000_000, "bank_profit": 40_000}
    assert calculate(i, RULES[2027], 2027) == calculate(i, RULES[2027], 2027)


def test_typo_in_fixed_amount_is_caught():
    bad = {**RULES[2027], "slabs": [dict(s) for s in RULES[2027]["slabs"]]}
    bad["slabs"][3]["fixed"] = 161000  # official 116,000 typed wrongly
    errors, _ = validate(bad)
    assert any("Slab 4" in e and "fixed" in e for e in errors)


def test_gaps_and_wrong_order_are_rejected():
    _, errors = normalise({"slabs": [{"to": 600000, "rate": "0"}, {"to": 500000, "rate": "0.05"}, {"to": None, "rate": "0.1"}],
                           "medical_allowance_exempt_pct_of_basic": "0.1", "profit_on_debt_final_rate": "0.2"})
    assert any("must be more than the lower limit" in e for e in errors)
    _, errors = normalise({"slabs": [{"to": None, "rate": "0"}, {"to": 900000, "rate": "0.1"}],
                           "medical_allowance_exempt_pct_of_basic": "0.1", "profit_on_debt_final_rate": "0.2"})
    assert any("only the last slab" in e for e in errors)
    _, errors = normalise({"slabs": [{"to": 600000, "rate": "0"}, {"to": 900000, "rate": "0.1"}],
                           "medical_allowance_exempt_pct_of_basic": "0.1", "profit_on_debt_final_rate": "0.2"})
    assert any("last slab must be 'and above'" in e for e in errors)


def test_rate_typed_as_percent_instead_of_fraction_is_rejected():
    form = as_form(RULES[2027])
    form["slabs"][2]["rate"] = "11"  # 11 instead of 0.11
    _, errors = normalise(form)
    assert any("between 0% and 60%" in e for e in errors)


def test_falling_rates_are_rejected():
    form = as_form(RULES[2027])
    form["slabs"][4]["rate"] = "0.10"
    rules, errors = normalise(form)
    assert errors == []
    errors, _ = validate(rules)
    assert any("Rates must go up" in e for e in errors)


def test_sample_results_and_comparison_between_years():
    s = sample_taxes(RULES[2026], 2026)
    assert {x["income"]: x["tax"] for x in s}[4_100_000] == "616000"
    c = {x["income"]: x for x in compare(RULES[2027], RULES[2026], 2027)}
    assert c[4_100_000]["tax"] == "541000" and c[4_100_000]["current_tax"] == "616000"
    assert c[4_100_000]["difference"] == "-75000"
    assert c[600_000]["difference"] == "0"


def test_surcharge_rules():
    form = as_form(RULES[2026])
    rules, errors = normalise(form)
    assert errors == [] and rules["surcharge"] == RULES[2026]["surcharge"]
    form["surcharge"] = {"rate": "0.09", "income_above": 0}
    _, errors = normalise(form)
    assert any("income above" in e for e in errors)
    r = calculate({"employer_name": "X", "basic_salary": 12_000_000}, rules, 2026)
    assert Decimal(r["summary"]["normal_tax"]) == 3_685_290
