"""Select facts by filing accession, fiscal context and unit, retaining citations."""
from datetime import date
import json
from urllib.request import Request, urlopen

from .sec_client import build_company_facts_url, normalize_cik
from services.config.env import get_sec_config

FIELDS = {
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"),
    "operating_income": ("OperatingIncomeLoss",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "depreciation": ("DepreciationDepletionAndAmortization",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "cash": ("CashAndCashEquivalentsAtCarryingValue",),
    "short_term_investments": ("ShortTermInvestments",),
    "short_term_borrowings": ("ShortTermBorrowings",),
    "debt_current": ("LongTermDebtCurrent",),
    "debt_noncurrent": ("LongTermDebtNoncurrent", "LongTermDebt"),
    "diluted_shares": ("WeightedAverageNumberOfDilutedSharesOutstanding",),
}
INSTANT = {"cash", "short_term_investments", "short_term_borrowings", "debt_current", "debt_noncurrent"}


def sec_json(url):
    agent = get_sec_config().user_agent
    if "example.com" in agent:
        raise ValueError("Set SEC_USER_AGENT to your application name and contact email")
    request = Request(url, headers={"User-Agent": agent, "Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def fetch_company(ticker):
    companies = sec_json("https://www.sec.gov/files/company_tickers.json")
    company = next((row for row in companies.values() if row["ticker"] == ticker.strip().upper()), None)
    if company is None:
        raise ValueError("Ticker not found in SEC company directory")
    cik = company["cik_str"]
    return (sec_json(build_company_facts_url(cik)),
            sec_json(f"https://data.sec.gov/submissions/{normalize_cik(cik)}.json"))


def select_filings(facts, submissions, as_of):
    recent = submissions["filings"]["recent"]
    cik = int(submissions["cik"])
    output = {}
    for form in ("10-K", "10-Q"):
        rows = [i for i, name in enumerate(recent["form"]) if name in {form, form + "/A"}
                and recent["filingDate"][i] <= as_of and recent["reportDate"][i]]
        if not rows:
            continue
        i = max(rows, key=lambda j: (recent["reportDate"][j], recent["filingDate"][j]))
        accn, end, filed, document = (recent[field][i] for field in ("accessionNumber", "reportDate", "filingDate", "primaryDocument"))
        source = {"form": recent["form"][i], "accession": accn, "period_end": end, "filed": filed,
                  "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/{document}"}
        observations = {}
        for key, tags in FIELDS.items():
            unit = "shares" if key == "diluted_shares" else "USD"
            candidates = []
            for tag in tags:
                items = facts["facts"].get("us-gaap", {}).get(tag, {}).get("units", {}).get(unit, [])
                for item in items:
                    if item.get("accn") != accn or item.get("end") != end:
                        continue
                    start = item.get("start")
                    if key in INSTANT:
                        if start:
                            continue
                    elif not start:
                        continue
                    else:
                        days = (date.fromisoformat(end) - date.fromisoformat(start)).days
                        bounds = ((330, 395) if form == "10-K" else
                                  (65, 115) if key in {"revenue", "operating_income", "diluted_shares"} else (65, 295))
                        if not bounds[0] <= days <= bounds[1]:
                            continue
                    candidates.append({"tag": "us-gaap:" + tag, "value": item["val"], "unit": unit,
                                       "period_start": start, "source": source})
            if form == "10-Q" and key in {"operating_cash_flow", "depreciation", "capex"} and candidates:
                start = min(row["period_start"] for row in candidates)
                candidates = [row for row in candidates if row["period_start"] == start]
            unique = list({(row["tag"], row["value"], row["period_start"]): row for row in candidates}.values())
            status = "missing" if not unique else "reported" if len({row["value"] for row in unique}) == 1 else "conflict"
            observations[key] = {"status": status, "selected": unique[0] if status == "reported" else None, "observations": unique}
        output[form] = {"source": source, "facts": observations}
    return output
