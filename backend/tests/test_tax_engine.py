"""Known-answer tests for the salaried tax engine. Run from the backend folder:  python -m pytest tests -q"""
from decimal import Decimal

import pytest

from app.tax.engine import calculate
from app.tax.rules_seed import SEED

RULES = {s["tax_year"]: s["rules"] for s in SEED}


def tax_for(year, basic, **extra):
    inputs = {"employer_name": "ABC Ltd", "basic_salary": basic, **extra}
    return calculate(inputs, RULES[year], year)


@pytest.mark.parametrize("year,income,expected", [
    (2026, 600_000, 0), (2026, 1_000_000, 4_000), (2026, 1_800_000, 72_000), (2026, 3_000_000, 300_000),
    (2026, 4_100_000, 616_000), (2026, 12_000_000, 3_685_290),  # 3,381,000 + 9% surcharge 304,290
    (2027, 600_000, 0), (2027, 1_800_000, 72_000), (2027, 3_000_000, 276_000), (2027, 4_100_000, 541_000),
    (2027, 6_000_000, 1_104_000), (2027, 12_000_000, 3_174_000),  # no surcharge for salaried in 2027
])
def test_slabs(year, income, expected):
    r = tax_for(year, income)
    assert Decimal(r["summary"]["normal_tax"]) == expected


def test_medical_allowance_exemption():
    r = tax_for(2026, 1_000_000, medical_allowance=150_000)
    # exempt = min(150,000, 10% of 1,000,000) = 100,000 -> taxable 1,050,000 -> 1% of 450,000
    assert r["summary"]["taxable_income"] == "1050000"
    assert r["summary"]["normal_tax"] == "4500"
    r2 = tax_for(2026, 1_000_000, medical_allowance=150_000, medical_facility_provided=True)
    assert r2["summary"]["taxable_income"] == "1150000"


def test_refund_and_reconciliation():
    r = tax_for(2027, 1_800_000, tax_salary_149=80_000, exp_other=1_000_000, asset_cash_bank=728_000,
                previous_net_assets=0, auto_reconcile=False)
    assert r["summary"]["balance"] == "-8000"           # 72,000 due - 80,000 paid = 8,000 refundable
    # inflow 1,800,000 - outflow (1,000,000 + 80,000 tax) = 720,000 expected; bank shows 728,000
    assert r["summary"]["unreconciled"] == "-8000"
    assert not r["ready"]
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, exp_other=1_000_000, asset_cash_bank=728_000)
    assert r["summary"]["unreconciled"] == "0" and r["ready"]


def test_bank_profit_final_tax():
    r = tax_for(2026, 1_200_000, bank_profit=50_000, bank_profit_tax_deducted=10_000)
    assert r["summary"]["final_tax"] == "10000"
    assert r["summary"]["tax_chargeable"] == "16000"     # 6,000 salary + 10,000 final


def test_same_input_same_output():
    a = tax_for(2027, 2_500_000, bonus=300_000)
    b = tax_for(2027, 2_500_000, bonus=300_000)
    assert a == b


def test_auto_household_expenses_balance_the_statement():
    # 1,800,000 income, 72,000 tax deducted, 500,000 in the bank -> 1,228,000 counted as household spending
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=500_000)
    assert r["summary"]["unreconciled"] == "0" and r["ready"]
    assert r["summary"]["auto_household_expenses"] == "1228000"
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=500_000, auto_balance_expenses=False, auto_reconcile=False)
    assert r["summary"]["unreconciled"] == "1228000" and not r["ready"]


def test_consultant_style_balancing_surplus_goes_to_household_expenses():
    # the person typed 900,000 household expenses; 328,000 is still unexplained -> added to 7087
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=500_000, auto_balance_expenses=False, exp_other=900_000)
    assert r["summary"]["unreconciled"] == "0" and r["ready"]
    adj = r["reconciliation"]["adjustments"]
    assert len(adj) == 1 and adj[0]["code"] == "7087" and adj[0]["amount"] == "328000"


def test_consultant_style_balancing_surplus_as_cash_in_hand():
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=500_000, auto_balance_expenses=False,
                exp_other=900_000, surplus_to="cash")
    assert r["summary"]["unreconciled"] == "0"
    assert r["reconciliation"]["adjustments"][0]["code"] == "7012"
    assert r["summary"]["net_assets"] == "828000"


def test_consultant_style_balancing_shortfall_is_recorded_as_gift_received():
    # assets of 3,000,000 cannot come from 1,800,000 income -> the difference is shown as a gift (7037) with a warning
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=3_000_000, auto_balance_expenses=False, exp_other=600_000)
    assert r["summary"]["unreconciled"] == "0" and r["ready"]
    adj = r["reconciliation"]["adjustments"]
    assert adj[0]["code"] == "7037" and adj[0]["amount"] == "1872000"
    assert any(x["code"] == "AUTO_RECONCILE" and x["level"] == "warning" for x in r["issues"])


def test_salary_tax_missing_is_taken_as_deducted_by_employer():
    # salaried people are paid after tax: with no deduction in the documents, the tax due is used, so nothing is payable
    r = tax_for(2027, 1_800_000)
    assert r["summary"]["balance"] == "0"
    assert r["summary"]["tax_assumed"][0]["code"] == "64020004" and r["summary"]["tax_assumed"][0]["amount"] == "72000"
    r = tax_for(2027, 1_800_000, assume_tax_deducted=False)
    assert r["summary"]["balance"] == "72000"


def test_small_shortfall_from_slips_is_rounding_but_large_one_is_payable():
    r = tax_for(2027, 1_800_000, tax_salary_149=71_500)     # 500 short: rounding of monthly deductions
    assert r["summary"]["balance"] == "0"
    r = tax_for(2027, 1_800_000, tax_salary_149=40_000)     # 32,000 short: really under-deducted
    assert r["summary"]["balance"] == "32000"
    assert any(x["code"] == "SALARY_UNDER_DEDUCTED" for x in r["issues"])


def test_bank_profit_tax_missing_is_taken_as_deducted_by_bank():
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, bank_profit=24_000)
    assert r["summary"]["balance"] == "0"


def test_unrealistic_gap_is_not_balanced_but_flagged():
    # a misread bank balance of trillions must not be "explained" as a gift
    r = tax_for(2027, 1_800_000, tax_salary_149=72_000, asset_cash_bank=11_147_901_580_603)
    assert r["reconciliation"]["adjustments"] == []
    assert any(x["code"] == "UNREALISTIC_GAP" for x in r["issues"]) and not r["ready"]
