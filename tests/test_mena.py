# -*- coding: utf-8 -*-
"""The manual fundamentals path for Tadawul and EGX names.

There is no free structured feed for those exchanges, so the honest route is a
number typed from a named page of a named report. These tests check that the
number arrives with its source, and that everything not filled in stays unknown.
"""
from __future__ import annotations

import unittest

from hs import mena
from hs.cli import apply_override
from hs.fundamentals import Fundamentals


def make_fund(**fields):
    fund = Fundamentals(symbol="COMI.CA", provider="synthetic", currency="EGP")
    for key, value in fields.items():
        if value is None:
            fund.missing[key] = "not published by the provider"
        else:
            fund.set(key, value, "EGP", "synthetic fixture")
    return fund


class CoverageTests(unittest.TestCase):
    def test_known_and_unknown_are_separated(self):
        fund = make_fund(total_debt=1_000.0, cash_and_interest_securities=500.0, receivables=None)
        fund.market_cap = 10_000.0
        cov = mena.coverage(fund)
        self.assertIn("total_debt", cov["known"])
        self.assertIn("receivables", cov["unknown"])
        self.assertFalse(cov["complete"])

    def test_template_lists_only_what_is_missing(self):
        fund = make_fund(total_debt=1_000.0, receivables=None)
        fund.market_cap = 10_000.0
        template = mena.template("COMI.CA", fund)
        self.assertIn("receivables", template["fields"])
        self.assertNotIn("total_debt", template["fields"])
        self.assertTrue(all(value is None for value in template["fields"].values()))
        self.assertIn("where_to_look", template)

    def test_exchange_is_recognised_by_suffix(self):
        self.assertEqual(mena.exchange("2222.SR")["market"], "SA")
        self.assertEqual(mena.exchange("COMI.CA")["market"], "EG")
        self.assertIsNone(mena.exchange("AAPL"))


class OverrideTests(unittest.TestCase):
    def test_override_carries_its_source(self):
        fund = make_fund(receivables=None)
        apply_override(fund, {
            "source_name": "CIB annual report FY2025",
            "source_url": "https://example.test/cib.pdf",
            "page": "p.46",
            "fields": {"receivables": 123.0},
        })
        self.assertEqual(fund.get("receivables"), 123.0)
        provenance = fund.provenance("receivables")
        self.assertIn("CIB annual report FY2025", provenance)
        self.assertIn("p.46", provenance)
        self.assertNotIn("receivables", mena.coverage(fund)["unknown"])

    def test_null_fields_stay_unknown(self):
        fund = make_fund(receivables=None)
        apply_override(fund, {"source_name": "report", "fields": {"receivables": None}})
        self.assertIsNone(fund.get("receivables"))
        self.assertIn("receivables", mena.coverage(fund)["unknown"])

    def test_market_cap_override_sets_the_source(self):
        fund = make_fund()
        apply_override(fund, {"source_name": "report", "market_cap": 500.0})
        self.assertEqual(fund.market_cap, 500.0)
        self.assertIn("report", fund.market_cap_source)


if __name__ == "__main__":
    unittest.main()
