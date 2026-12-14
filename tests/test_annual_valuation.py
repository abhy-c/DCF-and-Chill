import unittest

from services.ingestion.filings import select_filings
from services.valuation.annual import Assumptions, Base, analyze, solve


class AnnualValuationTest(unittest.TestCase):
    def test_adobe_filing_snapshot(self):
        revenue = 23769000000
        margin = 8706000000 / revenue
        base = Base(revenue, margin, 427000000, 385000000)
        assumptions = Assumptions(marginT=margin, daPct=818000000 / revenue, capexPct=179000000 / revenue)
        result = analyze(base, assumptions, 400)
        self.assertAlmostEqual(result["per_share"], 497.3391321103034)
        self.assertAlmostEqual(result["terminal_weight"], .6745265198237937)
        self.assertAlmostEqual(result["reverse_dcf"]["constant_growth"], .0342446336530429)
        self.assertAlmostEqual(result["reverse_dcf"]["wacc"], .08559168666951607)
        self.assertIsNone(result["reverse_dcf"]["terminal_margin"])
        for grid in result["sensitivity"].values():
            self.assertEqual(len(grid["values"]), 5)
            self.assertAlmostEqual(grid["values"][2][2], result["per_share"])

    def test_solver_endpoints_and_no_bracket(self):
        self.assertEqual(solve(lambda x: x, 0, 2), 0)
        self.assertEqual(solve(lambda x: x - 2, 0, 2), 2)
        self.assertIsNone(solve(lambda x: x + 2, 0, 2))

    def test_quarterly_revenue_and_year_to_date_cash_flow(self):
        accn = "0000796343-26-000156"
        recent = {"form": ["10-Q"], "reportDate": ["2026-08-28"], "filingDate": ["2026-09-22"],
                  "primaryDocument": ["adbe-20260828.htm"], "accessionNumber": [accn]}
        filings = {"cik": "796343", "filings": {"recent": recent}}
        def series(quarter, ytd):
            return {"units": {"USD": [
                {"accn": accn, "end": "2026-08-28", "start": "2026-05-30", "val": quarter},
                {"accn": accn, "end": "2026-08-28", "start": "2025-11-29", "val": ytd},
            ]}}
        facts = {"facts": {"us-gaap": {"Revenues": series(6760000000, 19971000000),
                                     "NetCashProvidedByUsedInOperatingActivities": series(1, 7646000000)}}}
        self.assertEqual(select_filings(facts, filings, "2026-09-21"), {})
        fields = select_filings(facts, filings, "2026-09-22")["10-Q"]["facts"]
        self.assertEqual(fields["revenue"]["selected"]["value"], 6760000000)
        self.assertEqual(fields["operating_cash_flow"]["selected"]["value"], 7646000000)
        self.assertTrue(fields["revenue"]["selected"]["source"]["url"].endswith("/adbe-20260828.htm"))
