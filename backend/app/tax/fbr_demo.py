"""Seed data for the simulated FBR withholding lookup (demo only, all made up).

IRIS shows a taxpayer the tax that employers, banks and mobile companies deducted against their CNIC, because
those agents file withholding statements with FBR. FilerFlow cannot reach FBR, so this demo table imitates it
for the test persons in test_documents/.
"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import FbrWithholdingDemo

DEMO = [
    # cnic, tax year, section, agent, agent NTN, description, amount paid, tax deducted
    ("61101-2345678-9", 2026, "149", "Margalla Software House (Pvt) Ltd", "4567891-2", "Salary of employees", 3000000, 258600),
    ("61101-2345678-9", 2026, "236(1)(a)", "Pakistan Mobile Communications Ltd (Jazz)", "1234567-1",
     "Mobile phone usage and top-ups (SIM 0300-1234567)", 24000, 3600),
    ("61101-2345678-9", 2026, "151", "Meezan Bank Limited", "1873412-6", "Profit on savings account", 24000, 4800),
    ("61101-2345678-9", 2027, "236(1)(a)", "Pakistan Mobile Communications Ltd (Jazz)", "1234567-1",
     "Mobile phone usage and top-ups (SIM 0300-1234567)", 9000, 1350),
    ("35202-1234567-1", 2026, "236(1)(a)", "Telenor Pakistan (Pvt) Ltd", "2016781-3",
     "Mobile phone usage and top-ups (SIM 0345-7654321)", 18000, 2700),
]


def seed_fbr_demo(db: Session) -> int:
    """Add any demo row that is not in the table yet (same CNIC, year, section and agent), so new rows also
    reach databases that were seeded earlier."""
    have = {(r.cnic, r.tax_year, r.section, r.withholding_agent) for r in db.scalars(select(FbrWithholdingDemo))}
    added = 0
    for cnic, ty, sec, agent, ntn, desc, paid, tax in DEMO:
        if (cnic, ty, sec, agent) in have:
            continue
        added += 1
        db.add(FbrWithholdingDemo(cnic=cnic, tax_year=ty, section=sec, withholding_agent=agent, agent_ntn=ntn,
                                  description=desc, amount_paid=Decimal(paid), tax_deducted=Decimal(tax)))
    db.commit()
    return added
