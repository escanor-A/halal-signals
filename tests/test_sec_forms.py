# -*- coding: utf-8 -*-
"""Parsers for Form D and Form 4, tested on sample filings.

The samples are trimmed copies of the real element names (namespaced, with the
<value> child EDGAR puts around numbers), so a change in the parser that breaks
against real filings breaks here first.
"""
from __future__ import annotations

import unittest

from hs import sec_forms

FORM_D = """<?xml version="1.0"?>
<edgarSubmission xmlns="http://www.sec.gov/edgar/formd">
  <primaryIssuer>
    <cik>0001234567</cik>
    <entityName>Acme Robotics, Inc.</entityName>
    <entityType>Corporation</entityType>
    <yearOfInc><withinFiveYears>true</withinFiveYears><value>2024</value></yearOfInc>
    <issuerSize><revenueRange>Decline to Disclose</revenueRange></issuerSize>
    <industryGroup><industryGroupType>Other Technology</industryGroupType></industryGroup>
  </primaryIssuer>
  <relatedPersonsList>
    <relatedPersonInfo><relatedPersonName><firstName>Jane</firstName><lastName>Doe</lastName></relatedPersonName></relatedPersonInfo>
    <relatedPersonInfo><relatedPersonName><firstName>John</firstName><lastName>Roe</lastName></relatedPersonName></relatedPersonInfo>
  </relatedPersonsList>
  <offeringData>
    <industryGroup><industryGroupType>Other Technology</industryGroupType></industryGroup>
    <federalExemptionsExemptOrExceptions><item>06b</item></federalExemptionsExemptOrExceptions>
    <offeringSalesAmounts>
      <totalOfferingAmount>5,000,000</totalOfferingAmount>
      <totalAmountSold>2,250,000</totalAmountSold>
      <totalRemaining>2,750,000</totalRemaining>
    </offeringSalesAmounts>
    <investorCount>7</investorCount>
    <dateOfFirstSale><value>2026-11-30</value></dateOfFirstSale>
  </offeringData>
  <signatureDate>2026-12-23</signatureDate>
</edgarSubmission>
"""

FORM_D_INDEFINITE = """<?xml version="1.0"?>
<edgarSubmission>
  <entityName>Pooled Fund LP</entityName>
  <industryGroup><industryGroupType>Pooled Investment Fund</industryGroupType></industryGroup>
  <offeringSalesAmounts>
    <totalOfferingAmount>Indefinite</totalOfferingAmount>
    <totalAmountSold>0</totalAmountSold>
    <totalRemaining>Indefinite</totalRemaining>
  </offeringSalesAmounts>
  <isAmendment>true</isAmendment>
  <signatureDate>2026-12-24</signatureDate>
</edgarSubmission>
"""

FORM_4 = """<?xml version="1.0"?>
<ownershipDocument xmlns="http://www.sec.gov/edgar/ownership">
  <documentType>4</documentType>
  <reportingOwner>
    <reportingOwnerId><rptOwnerName>Newstead Jennifer</rptOwnerName></reportingOwnerId>
    <reportingOwnerRelationship>
      <isDirector>false</isDirector><isOfficer>true</isOfficer>
      <officerTitle>SVP, GC and Government Affairs</officerTitle>
    </reportingOwnerRelationship>
  </reportingOwner>
  <nonDerivativeTable>
    <nonDerivativeTransaction>
      <securityTitle><value>Common Stock</value></securityTitle>
      <transactionDate><value>2026-12-18</value></transactionDate>
      <transactionCoding><transactionCode>S</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>1,000</value></transactionShares>
        <transactionPricePerShare><value>345.67</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
      <postTransactionAmounts>
        <sharesOwnedFollowingTransaction><value>12,345</value></sharesOwnedFollowingTransaction>
      </postTransactionAmounts>
    </nonDerivativeTransaction>
    <nonDerivativeTransaction>
      <securityTitle><value>Common Stock</value></securityTitle>
      <transactionDate><value>2026-12-19</value></transactionDate>
      <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>200</value></transactionShares>
        <transactionPricePerShare><value>340.00</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
  </nonDerivativeTable>
</ownershipDocument>
"""


class FormDTests(unittest.TestCase):
    def test_amounts_and_industry(self):
        parsed = sec_forms.parse_form_d(FORM_D)
        self.assertEqual(parsed["company"], "Acme Robotics, Inc.")
        self.assertEqual(parsed["industry"], "Other Technology")
        self.assertEqual(parsed["offering_amount"], 5_000_000.0)
        self.assertEqual(parsed["amount_sold"], 2_250_000.0)
        self.assertEqual(parsed["amount_remaining"], 2_750_000.0)
        self.assertEqual(parsed["investors"], 7)
        self.assertEqual(parsed["related_persons"], 2)
        self.assertEqual(parsed["signed"], "2026-12-23")
        self.assertFalse(parsed["is_amendment"])
        self.assertEqual(parsed["notes"], [])

    def test_indefinite_is_not_a_number_and_not_zero(self):
        parsed = sec_forms.parse_form_d(FORM_D_INDEFINITE)
        self.assertIsNone(parsed["offering_amount"])
        self.assertEqual(parsed["amount_sold"], 0.0)
        self.assertIsNone(parsed["amount_remaining"])
        self.assertEqual(parsed["offering_amount_text"], "Indefinite")
        self.assertTrue(any("Indefinite" in note for note in parsed["notes"]))
        self.assertTrue(parsed["is_amendment"])

    def test_missing_fields_do_not_crash(self):
        parsed = sec_forms.parse_form_d("<edgarSubmission><entityName>X</entityName></edgarSubmission>")
        self.assertEqual(parsed["company"], "X")
        self.assertIsNone(parsed["offering_amount"])
        self.assertEqual(parsed["related_persons"], 0)


class Form4Tests(unittest.TestCase):
    def test_owner_and_transactions(self):
        parsed = sec_forms.parse_form_4(FORM_4)
        self.assertEqual(parsed["owner"], "Newstead Jennifer")
        self.assertTrue(parsed["is_officer"])
        self.assertFalse(parsed["is_director"])
        self.assertEqual(len(parsed["transactions"]), 2)
        sale = parsed["transactions"][0]
        self.assertEqual(sale["code"], "S")
        self.assertEqual(sale["meaning"], "open market sale")
        self.assertEqual(sale["shares"], 1000.0)
        self.assertAlmostEqual(sale["value"], 345_670.0)
        self.assertEqual(sale["shares_after"], 12_345.0)
        self.assertEqual(parsed["transactions"][1]["meaning"], "open market purchase")

    def test_totals_split_buys_and_sells(self):
        totals = sec_forms.parse_form_4(FORM_4)["totals"]
        self.assertEqual(totals["sale_shares"], 1000.0)
        self.assertEqual(totals["purchase_shares"], 200.0)
        self.assertAlmostEqual(totals["purchase_value"], 68_000.0)

    def test_empty_table_is_reported(self):
        parsed = sec_forms.parse_form_4("<ownershipDocument><reportingOwnerId><rptOwnerName>X</rptOwnerName></reportingOwnerId></ownershipDocument>")
        self.assertEqual(parsed["transactions"], [])
        self.assertTrue(parsed["notes"])

    def test_xsl_view_is_rewritten_to_the_raw_document(self):
        url = "https://www.sec.gov/Archives/edgar/data/320193/000114036126049485/xslF345X06/form4.xml"
        self.assertEqual(sec_forms.raw_xml_url(url),
                         "https://www.sec.gov/Archives/edgar/data/320193/000114036126049485/form4.xml")


if __name__ == "__main__":
    unittest.main()
