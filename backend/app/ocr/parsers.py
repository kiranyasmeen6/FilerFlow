"""Find financial values in extracted text.

Rule-based extraction for the 30% milestone:
- Salary slips / salary certificates: employer, employee, period, earnings, deductions, tax, net pay.
- Bank statements (any bank): bank, account, IBAN, period, balances, every transaction row.
- Receipts, invoices and utility bills: total, taxes, dates.
- Withholding tax certificates: tax deducted, section, amount.
- Anything else: every "label ... amount" line, so no document is rejected.
AI classification (income / expense) is a later milestone.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"

DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]*" + MON + r"[\s\-/.,']*(\d{2,4})\b", re.I), "dMy"),
    (re.compile(r"\b" + MON + r"\s+(\d{1,2}),?\s+(\d{4})\b", re.I), "Mdy"),
]
MONTH_YEAR = re.compile(r"\b" + MON + r"[\s\-/.,']*(\d{4}|\d{2})\b", re.I)

# Amount with thousands separators (lakh style too) or two decimals, optional Rs/PKR and Cr/Dr
AMOUNT_STRICT = re.compile(
    r"(?<![\w.,/-])(?:(?:rs\.?|pkr)\s*)?(\(?-?(?:\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+\.\d{2})\)?)"
    r"(?:\s*(cr|dr)\b)?(?![\d/])", re.I)
# Looser: plain integers allowed (used only right after a matched label)
AMOUNT_LOOSE = re.compile(
    r"(?<![\w.,/-])(?:(?:rs\.?|pkr)\s*)?(\(?-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?\)?)(?![\d/-])", re.I)

CNIC = re.compile(r"\b\d{5}-?\d{7}-?\d\b")
NTN = re.compile(r"\bNTN\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Z]?\d{7}(?:-\d)?)\b", re.I)
IBAN = re.compile(r"\bPK\s?\d{2}\s?[A-Z]{4}\s?(?:\d\s?){16}\b", re.I)

PAKISTAN_BANKS = [
    ("Habib Bank Limited (HBL)", r"\bhbl\b|habib bank limited"),
    ("Bank AL Habib", r"bank al[- ]?habib"),
    ("Habib Metropolitan Bank", r"habib metro"),
    ("United Bank Limited (UBL)", r"\bubl\b|united bank"),
    ("MCB Bank", r"\bmcb\b(?! islamic)|muslim commercial"),
    ("MCB Islamic Bank", r"mcb islamic"),
    ("Allied Bank Limited (ABL)", r"allied bank|\babl\b"),
    ("Bank Alfalah", r"alfalah"),
    ("Meezan Bank", r"meezan"),
    ("National Bank of Pakistan (NBP)", r"national bank of pakistan|\bnbp\b"),
    ("Standard Chartered", r"standard chartered"),
    ("Faysal Bank", r"faysal"),
    ("Askari Bank", r"askari"),
    ("JS Bank", r"\bjs bank\b"),
    ("Soneri Bank", r"soneri"),
    ("Dubai Islamic Bank", r"dubai islamic"),
    ("BankIslami", r"bankislami|bank islami"),
    ("Bank of Punjab (BOP)", r"bank of punjab|\bbop\b"),
    ("Bank of Khyber", r"bank of khyber"),
    ("Sindh Bank", r"sindh bank"),
    ("Silkbank", r"silk ?bank"),
    ("Summit Bank", r"summit bank"),
    ("Al Baraka Bank", r"al ?baraka"),
    ("First Women Bank", r"first women bank"),
    ("Samba Bank", r"samba"),
    ("Zarai Taraqiati Bank", r"zarai|\bztbl\b"),
    ("Citibank", r"citibank"),
    ("JazzCash", r"jazz ?cash"),
    ("Easypaisa", r"easy ?paisa"),
    ("SadaPay", r"sada ?pay"),
    ("NayaPay", r"naya ?pay"),
]


# 4-letter bank code inside a Pakistani IBAN (PKkk BBBB ...): the most reliable way to know the bank
IBAN_BANK_CODES = {
    "HABB": "Habib Bank Limited (HBL)", "UNIL": "United Bank Limited (UBL)", "MUCB": "MCB Bank",
    "ABPA": "Allied Bank Limited (ABL)", "ALFH": "Bank Alfalah", "MEZN": "Meezan Bank",
    "NBPA": "National Bank of Pakistan (NBP)", "SCBL": "Standard Chartered", "FAYS": "Faysal Bank",
    "ASCM": "Askari Bank", "BAHL": "Bank AL Habib", "MPBL": "Habib Metropolitan Bank", "JSBL": "JS Bank",
    "SONE": "Soneri Bank", "DUIB": "Dubai Islamic Bank", "BKIP": "BankIslami", "BPUN": "Bank of Punjab (BOP)",
    "KHYB": "Bank of Khyber", "SIND": "Sindh Bank", "SAUD": "Silkbank", "SUMB": "Summit Bank",
    "AIIN": "Al Baraka Bank", "MCIB": "MCB Islamic Bank", "FWOM": "First Women Bank", "SAMB": "Samba Bank",
    "ZTBL": "Zarai Taraqiati Bank", "CITI": "Citibank", "JCMA": "JazzCash", "TMFB": "Easypaisa",
    "SADA": "SadaPay", "NAYA": "NayaPay",
}
BANK_DOMAINS = {
    "hbl.com": "Habib Bank Limited (HBL)", "ubldigital.com": "United Bank Limited (UBL)", "ubl.com.pk": "United Bank Limited (UBL)",
    "mcb.com.pk": "MCB Bank", "abl.com": "Allied Bank Limited (ABL)", "bankalfalah.com": "Bank Alfalah",
    "meezanbank.com": "Meezan Bank", "nbp.com.pk": "National Bank of Pakistan (NBP)", "sc.com": "Standard Chartered",
    "faysalbank.com": "Faysal Bank", "askaribank.com": "Askari Bank", "bankalhabib.com": "Bank AL Habib",
    "habibmetro.com": "Habib Metropolitan Bank", "jsbl.com": "JS Bank", "soneribank.com": "Soneri Bank",
    "dibpak.com": "Dubai Islamic Bank", "bankislami.com.pk": "BankIslami", "bop.com.pk": "Bank of Punjab (BOP)",
    "jazzcash.com.pk": "JazzCash", "easypaisa.com.pk": "Easypaisa",
}


def detect_bank(lines: list[str]) -> str | None:
    text = "\n".join(lines)
    # 1. the account holder's own IBAN, normally printed near the top
    for chunk in (text[:4000], text):
        m = IBAN.search(chunk)
        if m:
            code = re.sub(r"\s", "", m.group(0)).upper()[4:8]
            if code in IBAN_BANK_CODES:
                return IBAN_BANK_CODES[code]
    low = text.lower()
    # 2. the bank's website in the header/footer
    for domain, name in BANK_DOMAINS.items():
        if re.search(r"(?<![a-z0-9])" + re.escape(domain), low):
            return name
    # 3. bank names: the statement header counts more than mentions inside transaction descriptions
    #    (ties go to the name printed first, which is normally the statement's own bank)
    header = "\n".join(lines[:10]).lower()
    best, best_key = None, None
    for name, rx in PAKISTAN_BANKS:
        first = re.search(rx, low)
        if not first:
            continue
        key = (5 * len(re.findall(rx, header)) + len(re.findall(rx, low)), -first.start())
        if best_key is None or key > best_key:
            best, best_key = name, key
    return best


# ------------------------------------------------------------------ helpers
def parse_amount(s: str) -> Decimal | None:
    s = s.strip()
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    s = re.sub(r"[^\d.]", "", s)
    if not s or s.count(".") > 1:
        return None
    try:
        v = Decimal(s).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None
    return -v if neg else v


def _year(y: str) -> int:
    y = int(y)
    return y + 2000 if y < 100 else y


def _safe_date(y, m, d) -> date | None:
    try:
        dt = date(y, m, d)
    except ValueError:
        return None
    return dt if 1990 <= dt.year <= 2100 else None


def find_date(text: str) -> tuple[date | None, re.Match | None]:
    best = None
    for rx, kind in DATE_PATTERNS:
        for m in rx.finditer(text):
            g = m.groups()
            if kind == "ymd":
                dt = _safe_date(int(g[0]), int(g[1]), int(g[2]))
            elif kind == "dmy":
                dt = _safe_date(_year(g[2]), int(g[1]), int(g[0]))  # Pakistan uses day/month/year
                if dt is None:
                    dt = _safe_date(_year(g[2]), int(g[0]), int(g[1]))
            elif kind == "dMy":
                dt = _safe_date(_year(g[2]), MONTHS[g[1][:3].lower()], int(g[0]))
            else:
                dt = _safe_date(int(g[2]), MONTHS[g[0][:3].lower()], int(g[1]))
            if dt and (best is None or m.start() < best[1].start()):
                best = (dt, m)
    return (best[0], best[1]) if best else (None, None)


def blank_dates(text: str) -> str:
    """Replace every date with spaces (same length) so its digits are not read as amounts."""
    for rx, _ in DATE_PATTERNS:
        text = rx.sub(lambda m: " " * len(m.group(0)), text)
    return text


LAW_REF = re.compile(r"\b(?:section|sec\.?|u/s|clause|rule|sro)\s*\d+[A-Z]{0,3}(?:\s*\(\s*\w+\s*\))*", re.I)


def blank_refs(text: str) -> str:
    """Hide dates and law references ("section 149", "u/s 236(1)") so their numbers are not read as amounts."""
    return LAW_REF.sub(lambda m: " " * len(m.group(0)), blank_dates(text))


def find_month_year(text: str) -> date | None:
    m = MONTH_YEAR.search(text)
    if not m:
        return None
    return _safe_date(_year(m.group(2)), MONTHS[m.group(1)[:3].lower()], 1)


def amounts_in(text: str, loose: bool = False) -> list[tuple[Decimal, re.Match]]:
    out = []
    for m in (AMOUNT_LOOSE if loose else AMOUNT_STRICT).finditer(text):
        v = parse_amount(m.group(1))
        if v is None:
            continue
        if loose and v == v.to_integral() and 1900 <= v <= 2100 and "," not in m.group(1):
            continue  # looks like a year
        out.append((v, m))
    return out


def clean(s: str) -> str:
    return re.sub(r"\s{2,}", " ", re.sub(r"[|:_]+", " ", s)).strip(" -.,")


@dataclass
class Rec:
    description: str
    amount: Decimal
    record_date: date | None = None
    confidence: float = 1.0
    data: dict = field(default_factory=dict)


@dataclass
class ParseResult:
    document_type: str
    fields: dict = field(default_factory=dict)
    records: list[Rec] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def find_text_field(lines: list[str], label_rx: str, max_len: int = 80) -> str | None:
    rx = re.compile(r"(?:^|\b)(?:" + label_rx + r")\s*[:\-]?\s*(?P<value>.+)", re.I)
    for line in lines:
        m = rx.search(line)
        if m:
            value = re.split(r"\s{3,}", m.group("value").strip())[0]
            value = clean(value)
            if value and len(value) <= max_len and re.search(r"[A-Za-z0-9]", value):
                return value
    return None


def find_labeled_amount(lines: list[str], label_rx: str, used: set) -> tuple[Decimal, str, float] | None:
    """First amount after a label on the same line, or on the next line."""
    rx = re.compile(r"(?:^|\b)(?:" + label_rx + r")\b", re.I)
    for i, line in enumerate(lines):
        for m in rx.finditer(line):
            if (i, m.start()) in used:
                continue
            rest = blank_refs(line[m.end():])  # "as on Jun 30, 2025" / "section 149" must not give an amount
            nxt_label = re.search(r"[A-Za-z]{3,}.*?\d", rest)
            found = amounts_in(rest, loose=True)
            if found:
                v, am = found[0]
                # skip if another label sits between this label and the number (two-column slips)
                between = rest[:am.start()]
                # a column gap followed by more words means the number belongs to another label
                if not re.search(r"\s{3,}[A-Za-z]{3,}", between) and len(between) < 40:
                    used.add((i, m.start()))
                    return v, line.strip(), 1.0
            elif not nxt_label and i + 1 < len(lines):
                nxt = blank_refs(lines[i + 1])
                found = amounts_in(nxt, loose=True)
                if found and len(re.sub(r"[\d,.\sRrSsPpKk:]", "", nxt)) < 4:
                    used.add((i, m.start()))
                    return found[0][0], f"{line.strip()} {lines[i + 1].strip()}", 0.85
    return None


# ------------------------------------------------------------------ document type detection
TYPE_KEYWORDS = {
    "SALARY_SLIP": [r"salary slip", r"pay ?slip", r"salary certificate", r"basic (salary|pay)", r"gross (salary|pay)",
                    r"net (salary|pay)", r"allowance", r"employee", r"designation", r"\beobi\b", r"provident",
                    r"earnings", r"deductions"],
    "BANK_STATEMENT": [r"statement of account", r"account statement", r"bank statement", r"opening balance",
                       r"closing balance", r"\biban\b", r"withdrawal", r"deposit", r"\bdebit\b", r"\bcredit\b",
                       r"cheque", r"narration|particulars", r"available balance"],
    "TAX_CERTIFICATE": [r"certificate of (collection|deduction)", r"withholding", r"section \d{3}",
                        r"tax (deducted|collected)", r"withholding agent", r"income tax ordinance"],
    "RECEIPT_BILL": [r"receipt", r"invoice", r"\bbill\b", r"amount payable", r"amount due", r"consumer",
                     r"sales tax|\bgst\b", r"electricity|\bgas\b|\bk-?electric\b|\blesco\b|\biesco\b|\bsngpl\b|\bptcl\b",
                     r"due date", r"grand total", r"\bpaid\b", r"fee"],
}
for b in PAKISTAN_BANKS:
    TYPE_KEYWORDS["BANK_STATEMENT"].append(b[1])


def detect_type(text: str) -> tuple[str, dict]:
    t = text.lower()
    scores = {k: sum(1 for kw in kws if re.search(kw, t)) for k, kws in TYPE_KEYWORDS.items()}
    # strong phrases
    if re.search(r"salary slip|pay ?slip|salary certificate", t):
        scores["SALARY_SLIP"] += 3
    if re.search(r"statement of account|account statement|bank statement", t):
        scores["BANK_STATEMENT"] += 3
    if re.search(r"(^|\n).*\bdate\b.*\b(debit|credit|amount|withdrawal|deposit)\b.*\bbalance\b", t):
        scores["BANK_STATEMENT"] += 3  # a transaction table header
    if re.search(r"certificate of (collection|deduction)", t):
        scores["TAX_CERTIFICATE"] += 3
    best = max(scores, key=scores.get)
    return (best if scores[best] >= 2 else "OTHER"), scores


# ------------------------------------------------------------------ salary slip / certificate
SALARY_FIELDS = [
    # key, label regex, section
    ("basic_salary", r"basic\s*(salary|pay)?", "earning"),
    ("house_rent_allowance", r"house\s*rent(\s*allowance)?|h\.?\s?r\.?\s?a\b|rent\s*allowance", "earning"),
    ("medical_allowance", r"medical(\s*allowance)?", "earning"),
    ("conveyance_allowance", r"conveyance(\s*allowance)?|transport(\s*allowance)?", "earning"),
    ("utility_allowance", r"utilit(y|ies)(\s*allowance)?", "earning"),
    ("special_allowance", r"special\s*allowance|other\s*allowances?|cost of living", "earning"),
    ("bonus", r"bonus|incentive|commission", "earning"),
    ("overtime", r"over\s*time|o\.?t\.?\s*amount", "earning"),
    ("gross_salary", r"gross\s*(salary|pay|total|earnings)?|total\s*(earnings|salary paid|salary)|total\s*gross", "total"),
    ("income_tax", r"income\s*tax|tax\s*deducted|withholding\s*tax|w\.?\s?h\.?\s?t\b|i\.?\s?tax", "deduction"),
    ("provident_fund", r"provident\s*fund|\bg\.?p\.?f\b|\bc\.?p\.?f\b|\bp\.?f\b", "deduction"),
    ("eobi", r"e\.?o\.?b\.?i", "deduction"),
    ("loan_deduction", r"loan|advance\s*recovery", "deduction"),
    ("total_deductions", r"total\s*deductions?", "total"),
    ("net_salary", r"net\s*(salary|pay|payable|amount)|take\s*home|amount\s*credited", "total"),
]
SALARY_LABELS = {
    "basic_salary": "Basic salary", "house_rent_allowance": "House rent allowance",
    "medical_allowance": "Medical allowance", "conveyance_allowance": "Conveyance allowance",
    "utility_allowance": "Utility allowance", "special_allowance": "Other / special allowance",
    "bonus": "Bonus / incentive", "overtime": "Overtime", "gross_salary": "Gross salary",
    "income_tax": "Income tax deducted", "provident_fund": "Provident fund", "eobi": "EOBI",
    "loan_deduction": "Loan / advance recovery", "total_deductions": "Total deductions",
    "net_salary": "Net salary (take home)",
}
ORG_HINT = re.compile(r"\b(pvt|private|ltd|limited|company|corporation|bank|university|group|industries|services|"
                      r"enterprises|traders|technologies|solutions|authority|department|government|hospital|school)\b",
                      re.I)


def parse_salary(lines: list[str]) -> ParseResult:
    res = ParseResult("SALARY_SLIP")
    text = "\n".join(lines)
    f = res.fields
    f["employer"] = find_text_field(lines, r"company(\s*name)?|employer(\s*name)?|organi[sz]ation") or next(
        (clean(l) for l in lines[:8] if ORG_HINT.search(l) and len(l) < 90), None)
    f["employee_name"] = find_text_field(lines, r"employee\s*name|name\s*of\s*employee|emp\.?\s*name") or \
        find_text_field(lines, r"^\s*name")
    f["employee_id"] = find_text_field(lines, r"employee\s*(id|code|no\.?|number)|emp\.?\s*(id|code|no\.?)", 30)
    f["designation"] = find_text_field(lines, r"designation|position|job\s*title")
    m = CNIC.search(text)
    f["cnic"] = m.group(0) if m else None
    m = NTN.search(text)
    f["ntn"] = m.group(1) if m else None
    period_txt = find_text_field(lines, r"for\s*the\s*month\s*of|salary\s*(month|for)|pay\s*period|month|period")
    period = find_month_year(period_txt or "") or find_month_year(text)
    f["pay_period"] = period.strftime("%B %Y") if period else period_txt
    if re.search(r"salary certificate|annual|for the (tax )?year", text, re.I):
        f["covers"] = "Salary certificate (may cover a full year)"
        m = re.search(MON + r"[\s,']*(\d{4})\s*(?:to|-|till|until)\s*" + MON + r"[\s,']*(\d{4})", text, re.I)
        if m:
            f["pay_period"] = f"{m.group(1).title()} {m.group(2)} to {m.group(3).title()} {m.group(4)}"
        m = re.search(r"tax\s*year\s*(20\d{2})", text, re.I)
        if m:
            f["tax_year"] = m.group(1)

    used: set = set()
    for key, label, section in SALARY_FIELDS:
        hit = find_labeled_amount(lines, label, used)
        if hit:
            amount, src, conf = hit
            if amount <= 0:
                continue
            res.records.append(Rec(SALARY_LABELS[key], amount, period, conf,
                                   {"field": key, "section": section, "source_line": src[:200]}))
    keys = {r.data["field"] for r in res.records}
    if "gross_salary" not in keys and "net_salary" not in keys:
        res.warnings.append("Gross or net salary was not found. Please add it with 'Add a value'.")
    if "income_tax" not in keys:
        res.warnings.append("No income tax deduction was found on this slip. If tax was deducted, add it manually.")
    # sanity check: earnings add up to gross?
    by = {r.data["field"]: r.amount for r in res.records}
    earn = sum(r.amount for r in res.records if r.data["section"] == "earning")
    if "gross_salary" in by and earn and abs(earn - by["gross_salary"]) > 1:
        res.warnings.append(f"Earnings add up to {earn:,.2f} but gross salary shows {by['gross_salary']:,.2f}. "
                            "Please check the highlighted values.")
    return res


# ------------------------------------------------------------------ bank statement
CREDIT_HINTS = re.compile(r"\b(deposit|credit|cr\b|salary|profit|interest|markup|mark-up|refund|received|inward|"
                          r"ibft\s*in|transfer\s*from|incoming|reversal|cash\s*dep)", re.I)
DEBIT_HINTS = re.compile(r"\b(withdrawal|debit|dr\b|atm|pos\b|purchase|charges?|fee|tax|zakat|bill|payment|"
                         r"transfer\s*to|outward|ibft\s*out|cheque\s*paid|cash\s*wdl)", re.I)
TAX_HINTS = re.compile(r"\b(wht|w\.h\.t|withholding|236p|231a|231ab|151|income\s*tax|advance\s*tax|tax\s*on)", re.I)


def tags_for(desc: str, direction: str) -> list[str]:
    tags = []
    d = desc.lower()
    if re.search(r"salary|payroll", d):
        tags.append("salary")
    if re.search(r"profit|interest|mark-?up|dividend", d) and direction != "DEBIT":
        tags.append("profit_on_savings")
    if TAX_HINTS.search(d):
        tags.append("tax_withheld")
    if re.search(r"\batm\b|cash\s*(wdl|withdrawal)", d):
        tags.append("cash_withdrawal")
    if re.search(r"ibft|transfer|raast|1link|funds?\s*trf", d):
        tags.append("transfer")
    if re.search(r"zakat", d):
        tags.append("zakat")
    return tags


def _bank_header(lines: list[str], res: ParseResult):
    text = "\n".join(lines[:60])
    f = res.fields
    f["bank_name"] = detect_bank(lines)
    f["account_title"] = find_text_field(lines[:60], r"account\s*title|title\s*of\s*account|account\s*name|customer\s*name")
    acc = find_text_field(lines[:60], r"account\s*(no\.?|number|#)|a/c\s*(no\.?|#)", 40)
    if acc:
        m = re.search(r"[\d][\d\- ]{5,}\d", acc)
        f["account_number"] = m.group(0) if m else acc
    m = IBAN.search(text)
    f["iban"] = re.sub(r"\s", "", m.group(0)).upper() if m else None
    m = re.search(r"(?:from|period)\s*[:\-]?\s*(.{6,20}?)\s+(?:to|till|until|-)\s+(.{6,20})", text, re.I)
    if m:
        d1, _ = find_date(m.group(1))
        d2, _ = find_date(m.group(2))
        if d1 and d2:
            f["statement_period"] = f"{d1:%d %b %Y} to {d2:%d %b %Y}"
    f["currency"] = "USD" if re.search(r"\busd\b|us\s*dollar", text, re.I) else "PKR"
    used: set = set()
    for key, label in (("opening_balance", r"opening\s*balance|balance\s*b/?f|brought\s*forward|previous\s*balance"),
                       ("closing_balance", r"closing\s*balance|balance\s*c/?f|carried\s*forward|ending\s*balance")):
        hit = find_labeled_amount(lines, label, used)
        f[key] = str(hit[0]) if hit else None


def _decide_direction(amount, balance, prev_balance, desc, marker) -> tuple[str, float]:
    if marker:
        return ("CREDIT" if marker.lower() == "cr" else "DEBIT"), 1.0
    if balance is not None and prev_balance is not None:
        delta = balance - prev_balance
        if abs(abs(delta) - amount) <= Decimal("0.01"):
            return ("CREDIT" if delta > 0 else "DEBIT"), 1.0
    if CREDIT_HINTS.search(desc) and not DEBIT_HINTS.search(desc):
        return "CREDIT", 0.8
    if DEBIT_HINTS.search(desc) and not CREDIT_HINTS.search(desc):
        return "DEBIT", 0.8
    return "UNKNOWN", 0.6


def _transactions_from_rows(rows: list[list[str]]) -> list[Rec]:
    """Statements with real columns (CSV, Excel, Word or PDF tables)."""
    def find_col(header, *patterns):
        for p in patterns:
            for i, h in enumerate(header):
                if re.search(p, h, re.I):
                    return i
        return None

    for hi, header in enumerate(rows[:40]):
        header = [h.lower() for h in header]
        c_date = find_col(header, r"^(txn|tran|transaction|posting|value|book)?\.?\s*date", r"date")
        c_debit = find_col(header, r"debit|withdraw|paid\s*out|dr\b")
        c_credit = find_col(header, r"credit|deposit|paid\s*in|cr\b")
        c_amount = find_col(header, r"^amount|transaction\s*amount")
        if c_date is None or (c_debit is None and c_credit is None and c_amount is None):
            continue
        c_desc = find_col(header, r"narration|description|particulars|details|remarks|transaction(?!.*date)")
        c_bal = find_col(header, r"balance")
        recs, prev_bal = [], None
        for row in rows[hi + 1:]:
            get = lambda c: row[c] if c is not None and c < len(row) else ""
            dt, _ = find_date(get(c_date))
            bal = parse_amount(get(c_bal)) if get(c_bal) else None
            if dt is None:
                if re.search(r"opening|brought", " ".join(row), re.I) and bal is not None:
                    prev_bal = bal
                continue
            debit = parse_amount(get(c_debit)) if get(c_debit) else None
            credit = parse_amount(get(c_credit)) if get(c_credit) else None
            desc = clean(get(c_desc)) or "Transaction"
            if debit:
                amount, direction, conf = abs(debit), "DEBIT", 1.0
            elif credit:
                amount, direction, conf = abs(credit), "CREDIT", 1.0
            else:
                amt = parse_amount(get(c_amount)) if get(c_amount) else None
                if not amt:
                    continue
                marker = "dr" if amt < 0 else None
                direction, conf = _decide_direction(abs(amt), bal, prev_bal, desc, marker)
                amount = abs(amt)
            if bal is not None:
                prev_bal = bal
            recs.append(Rec(desc[:300], amount, dt, conf, {
                "direction": direction, "balance": str(bal) if bal is not None else None,
                "tags": tags_for(desc, direction), "source_line": " | ".join(row)[:200]}))
        if recs:
            return recs
    return []


def _transactions_from_lines(lines: list[str], opening: Decimal | None) -> list[Rec]:
    recs: list[Rec] = []
    prev_bal = opening
    for line in lines:
        dt, dm = find_date(line)
        if dt is None or dm.start() > 6:  # a transaction row starts with its date (maybe after a serial no.)
            if recs and not amounts_in(line) and len(line) < 80 and not re.search(r"balance|total|page", line, re.I):
                recs[-1].description = (recs[-1].description + " " + clean(line))[:300]  # wrapped narration
            elif re.search(r"opening\s*balance|brought\s*forward|balance\s*b/?f", line, re.I):
                found = amounts_in(line)
                if found:
                    prev_bal = found[-1][0]
            continue
        rest = line[dm.end():]
        _, dm2 = find_date(rest)  # value date column
        if dm2 and dm2.start() < 4:
            rest = rest[dm2.end():]
        found = amounts_in(rest)
        if not found:
            continue
        if re.search(r"opening\s*balance|brought\s*forward|balance\s*b/?f", rest, re.I):
            prev_bal = found[-1][0]
            continue
        desc = clean(rest[:found[0][1].start()]) or "Transaction"
        marker = found[0][1].group(2)
        balance = found[-1][0] if len(found) >= 2 else None
        if len(found) >= 3:  # debit, credit, balance columns: pick the non-zero one
            first, second = found[0][0], found[1][0]
            if first and not second:
                amount, marker = first, marker or "dr"
            elif second and not first:
                amount, marker = second, "cr"
            else:
                amount = first
        else:
            amount = found[0][0]
        direction, conf = _decide_direction(abs(amount), balance, prev_bal, desc, marker)
        if balance is not None:
            prev_bal = balance
        recs.append(Rec(desc[:300], abs(amount), dt, conf, {
            "direction": direction, "balance": str(balance) if balance is not None else None,
            "source_line": line.strip()[:200]}))
    for r in recs:
        r.data["tags"] = tags_for(r.description, r.data["direction"])
    return recs


def parse_bank(lines: list[str], rows: list[list[str]]) -> ParseResult:
    res = ParseResult("BANK_STATEMENT")
    _bank_header(lines, res)
    opening = Decimal(res.fields["opening_balance"]) if res.fields.get("opening_balance") else None
    txns = _transactions_from_rows(rows) if rows else []
    if not txns:
        txns = _transactions_from_lines(lines, opening)
    res.records = txns
    credits = sum(r.amount for r in txns if r.data["direction"] == "CREDIT")
    debits = sum(r.amount for r in txns if r.data["direction"] == "DEBIT")
    res.fields.update({"transaction_count": len(txns), "total_credits": str(credits), "total_debits": str(debits)})
    if not txns:
        res.warnings.append("No transaction rows were found. If this is a scanned statement, try a clearer scan, "
                            "or download the statement from your bank's app as PDF/Excel.")
    if res.fields.get("opening_balance") and res.fields.get("closing_balance") and txns and \
            all(r.data["direction"] != "UNKNOWN" for r in txns):
        expected = Decimal(res.fields["opening_balance"]) + credits - debits
        if abs(expected - Decimal(res.fields["closing_balance"])) > 1:
            res.warnings.append("Opening balance + credits - debits does not equal the closing balance. "
                                "Some rows may be missing or misread.")
        else:
            res.fields["balance_check"] = "Balances add up"
    unknown = sum(r.data["direction"] == "UNKNOWN" for r in txns)
    if unknown:
        res.warnings.append(f"{unknown} transaction(s) could not be marked as money in or out. Please check them.")
    return res


# ------------------------------------------------------------------ receipts, bills, tax certificates
def parse_receipt(lines: list[str]) -> ParseResult:
    res = ParseResult("RECEIPT_BILL")
    text = "\n".join(lines)
    res.fields["issued_by"] = next((clean(l) for l in lines[:5] if re.search(r"[A-Za-z]{3,}", l)), None)
    bill_date_line = find_text_field(lines, r"bill(ing)?\s*date|invoice\s*date|receipt\s*date|issue\s*date|\bdate\b")
    bill_date = find_date(bill_date_line or "")[0] or find_date(text)[0]
    res.fields["date"] = bill_date.isoformat() if bill_date else None
    res.fields["reference"] = find_text_field(
        lines, r"invoice\s*(no\.?|#|number)|receipt\s*(no\.?|#)|reference\s*(no\.?|#)?|consumer\s*(no\.?|id)", 40)
    used: set = set()
    for key, label, desc in [
        ("total", r"grand\s*total|total\s*amount|amount\s*payable|payable\s*within\s*due\s*date|net\s*amount|"
                  r"amount\s*due|total\s*payable|total\s*bill|amount\s*paid|\btotal\b", "Total amount"),
        ("income_tax", r"income\s*tax|advance\s*(income\s*)?tax|withholding\s*tax|w\.?\s?h\.?\s?t", "Income tax / advance tax"),
        ("sales_tax", r"sales\s*tax|\bgst\b|\bs\.?\s?tax\b|\bfed\b", "Sales tax / GST"),
    ]:
        hit = find_labeled_amount(lines, label, used)
        if hit and hit[0] > 0:
            res.records.append(Rec(desc, hit[0], bill_date, hit[2], {"field": key, "source_line": hit[1][:200]}))
    if not res.records:
        res.warnings.append("The total amount was not found. Please add it with 'Add a value'.")
    return res


def parse_tax_certificate(lines: list[str]) -> ParseResult:
    res = ParseResult("TAX_CERTIFICATE")
    text = "\n".join(lines)
    m = re.search(r"section\s*(\d{3}[A-Z]{0,2}(?:\(\d+\))?)", text, re.I)
    res.fields["section"] = m.group(1) if m else None
    res.fields["withholding_agent"] = find_text_field(
        lines, r"withholding\s*agent|name\s*of\s*(the\s*)?(company|bank|deductor|collector)|deducted\s*by|issued\s*by")
    m = CNIC.search(text)
    res.fields["cnic"] = m.group(0) if m else None
    m = NTN.search(text)
    res.fields["ntn"] = m.group(1) if m else None
    period_line = find_text_field(lines, r"period|tax\s*year|for\s*the\s*(year|period)")
    res.fields["period"] = period_line
    dt = find_date(text)[0]
    used: set = set()
    for key, label, desc in [
        ("tax_deducted", r"(amount\s*of\s*)?tax\s*(deducted|collected)|income\s*tax\s*deducted|total\s*tax", "Tax deducted / collected"),
        ("taxable_amount", r"amount\s*(paid|on\s*which|of\s*payment)|gross\s*amount|total\s*amount|amount\s*of\s*(profit|salary)",
         "Amount on which tax was deducted"),
    ]:
        hit = find_labeled_amount(lines, label, used)
        if hit and hit[0] > 0:
            res.records.append(Rec(desc, hit[0], dt, hit[2], {"field": key, "source_line": hit[1][:200]}))
    if not any(r.data["field"] == "tax_deducted" for r in res.records):
        res.warnings.append("The tax deducted amount was not found. Please add it manually.")
    return res


def parse_generic(lines: list[str]) -> ParseResult:
    """Any other document: keep every 'label ... amount' line so the user can confirm what matters."""
    res = ParseResult("OTHER")
    for line in lines:
        found = amounts_in(line)
        if not found:
            continue
        v, m = found[-1]
        label = clean(line[:m.start()])
        label = re.sub(r"\b(rs|pkr)\.?$", "", label, flags=re.I).strip()
        if not re.search(r"[A-Za-z]{3,}", label) or v <= 0:
            continue
        dt = find_date(line)[0]
        res.records.append(Rec(label[:200], abs(v), dt, 0.6, {"source_line": line.strip()[:200]}))
        if len(res.records) >= 60:
            break
    if not res.records:
        res.warnings.append("No amounts were found in this document. You can add values manually.")
    else:
        res.warnings.append("This document type is not specifically recognised, so every line with an amount was "
                            "listed. Reject the ones that do not matter.")
    return res


def parse(document_type: str, lines: list[str], rows: list[list[str]]) -> ParseResult:
    if document_type == "SALARY_SLIP":
        return parse_salary(lines)
    if document_type == "BANK_STATEMENT":
        return parse_bank(lines, rows)
    if document_type == "RECEIPT_BILL":
        return parse_receipt(lines)
    if document_type == "TAX_CERTIFICATE":
        return parse_tax_certificate(lines)
    return parse_generic(lines)
