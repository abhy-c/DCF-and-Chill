"""Run a filing-backed annual valuation with dated manual price input."""
from argparse import ArgumentParser
from dataclasses import asdict, replace
from datetime import date
import json

from services.ingestion.filings import fetch_company, select_filings
from .annual import Assumptions, Base, analyze


def filing_valuation(ticker, price=None, price_date=None, as_of=None, overrides=None):
    cutoff = date.fromisoformat(as_of or price_date) if as_of or price_date else date.today()
    if (price is None) != (price_date is None):
        raise ValueError("Provide a manual price and its date together")
    if price_date and date.fromisoformat(price_date) > cutoff:
        raise ValueError("Price date must be on or before the filing cutoff")
    facts, submissions = fetch_company(ticker)
    filings = select_filings(facts, submissions, cutoff.isoformat())
    annual = filings.get("10-K")
    if not annual:
        raise ValueError("No annual US 10-K available as of the filing cutoff")
    evidence = annual["facts"]

    def amount(key, optional=False):
        field = evidence[key]
        if field["selected"]:
            return field["selected"]["value"]
        if optional and field["status"] == "missing":
            return 0
        raise ValueError(f"Annual field {key} is {field['status']}")

    revenue = amount("revenue")
    if revenue <= 0:
        raise ValueError("Annual revenue must be positive")
    ebit = amount("operating_income")
    optional = ("short_term_investments", "short_term_borrowings", "debt_current")
    net_cash = (amount("cash") - amount("debt_noncurrent")
                + amount(optional[0], True) - amount(optional[1], True) - amount(optional[2], True))
    base = Base(revenue, ebit / revenue, amount("diluted_shares"), net_cash)
    assumptions = replace(Assumptions(), marginT=base.margin, daPct=amount("depreciation") / revenue,
                          capexPct=amount("capex") / revenue)
    assumptions = replace(assumptions, **(overrides or {}))
    return {
        "ticker": ticker.strip().upper(), "company": submissions["name"], "as_of": cutoff.isoformat(),
        "filings": filings, "base": asdict(base), "assumptions": asdict(assumptions),
        "assumption_sources": {"marginT": "annual operating_income / revenue",
                               "daPct": "annual depreciation / revenue", "capexPct": "annual capex / revenue",
                               "manual_overrides": sorted(overrides or {})},
        "calculation_sources": {"revenue": ["revenue"], "margin": ["operating_income", "revenue"],
                                "shares": ["diluted_shares"],
                                "net_cash": ["cash", "short_term_investments", "short_term_borrowings", "debt_current", "debt_noncurrent"]},
        "market": {"price": price, "date": price_date, "source": "manual"} if price is not None else None,
        "limitations": ["Latest available 10-K supplies model inputs. The latest 10-Q is reported separately.",
                        "Forecast assumptions are illustrative and editable.",
                        "Optional annual balance-sheet fields omitted from net cash: " +
                        (", ".join(key for key in optional if evidence[key]["status"] == "missing") or "none")],
        "valuation": analyze(base, assumptions, price),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("ticker")
    parser.add_argument("--price", type=float)
    parser.add_argument("--price-date")
    parser.add_argument("--as-of")
    parser.add_argument("--assumptions", type=json.loads, help="JSON object with annual assumption overrides")
    args = parser.parse_args()
    try:
        result = filing_valuation(args.ticker, args.price, args.price_date, args.as_of, args.assumptions)
    except (ValueError, TypeError, OSError) as error:
        parser.exit(2, f"Valuation failed: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
