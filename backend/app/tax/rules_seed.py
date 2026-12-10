"""Official salaried tax rules for the first supported tax years.

These are loaded into the tax_rule_sets table once (at start-up) so the calculation engine reads them as data.
New years are added as new rule-set rows, never by changing the engine.

Sources:
- Tax Year 2026 (1 Jul 2025 - 30 Jun 2026): Finance Act 2025, First Schedule Part I Division I (salaried rates),
  section 4AB surcharge 9% for salaried persons with taxable income above Rs 10 million.
- Tax Year 2027 (1 Jul 2026 - 30 Jun 2027): Finance Act 2026 (KPMG "A Brief of Finance Act 2026"; FBR budget
  documents), new salaried slabs; surcharge no longer applies to salaried persons.
- Medical allowance: Second Schedule Part I clause (139), exempt up to 10% of basic salary when free medical
  treatment or reimbursement is not provided by the employer.
- Profit on debt (bank profit) of individuals: final tax under section 7B, 20% for active taxpayers
  (FBR Withholding Tax Rates Card, section 151).
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import RuleSetStatus, TaxRuleSet, utcnow


def _slabs(rows):
    return [{"from": f, "to": t, "fixed": fx, "rate": r} for f, t, fx, r in rows]


COMMON = {
    "medical_allowance_exempt_pct_of_basic": "0.10",
    "profit_on_debt_final_rate": "0.20",
    "salaried_rates_min_salary_share": "0.75",
}

SEED = [
    {
        "tax_year": 2026,
        "source_reference": "Finance Act 2025 - First Schedule, Part I, Division I (salaried individuals); "
                            "section 4AB surcharge 9% for salaried persons above Rs 10,000,000.",
        "rules": {
            "category": "SALARIED",
            "slabs": _slabs([
                (0, 600000, 0, "0"),
                (600000, 1200000, 0, "0.01"),
                (1200000, 2200000, 6000, "0.11"),
                (2200000, 3200000, 116000, "0.23"),
                (3200000, 4100000, 346000, "0.30"),
                (4100000, None, 616000, "0.35"),
            ]),
            "surcharge": {"rate": "0.09", "income_above": 10000000, "section": "4AB"},
            **COMMON,
        },
    },
    {
        "tax_year": 2027,
        "source_reference": "Finance Act 2026 - First Schedule, Part I, Division I (salaried individuals, revised "
                            "slabs); surcharge under section 4AB no longer applies to salaried persons.",
        "rules": {
            "category": "SALARIED",
            "slabs": _slabs([
                (0, 600000, 0, "0"),
                (600000, 1200000, 0, "0.01"),
                (1200000, 2200000, 6000, "0.11"),
                (2200000, 3200000, 116000, "0.20"),
                (3200000, 4100000, 316000, "0.25"),
                (4100000, 5600000, 541000, "0.29"),
                (5600000, 7000000, 976000, "0.32"),
                (7000000, None, 1424000, "0.35"),
            ]),
            "surcharge": None,
            **COMMON,
        },
    },
]


def seed_tax_rules(db: Session) -> int:
    """Insert the official rule sets that are not in the database yet. Returns how many were added."""
    added = 0
    for s in SEED:
        exists = db.scalar(select(TaxRuleSet).where(TaxRuleSet.tax_year == s["tax_year"],
                                                    TaxRuleSet.taxpayer_category == "SALARIED"))
        if exists:
            continue
        y = s["tax_year"]
        db.add(TaxRuleSet(tax_year=y, taxpayer_category="SALARIED", version=1, status=RuleSetStatus.APPROVED,
                          effective_from=date(y - 1, 7, 1), effective_to=date(y, 6, 30), rules=s["rules"],
                          source_reference=s["source_reference"], approved_at=utcnow()))
        added += 1
    db.commit()
    return added
