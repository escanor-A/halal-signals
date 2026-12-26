# -*- coding: utf-8 -*-
"""Read the numbers out of SEC Form D and Form 4 filings.

The EDGAR feeds hand back a title and a link. The money and the share counts sit
inside the filing's XML, which is what this module parses:

  * Form D - a private placement. Offering size, how much was sold, how much is
    left, the industry group, the revenue range, and the number of related
    persons. Many issuers declare "Indefinite" instead of an amount; that is
    reported as "not stated", never as zero.
  * Form 4 - an insider transaction. Who, what security, how many shares, at what
    price, and whether it was a purchase (P), a sale (S), an award (A), an option
    exercise (M) or tax withholding (F).

Two EDGAR quirks this module handles rather than pretends away:
  * a Form 4 link from the submissions API points at the XSL-rendered view
    (`.../xslF345X06/form4.xml`), which is HTML and does not parse as XML; the
    raw document is the same URL with that segment removed.
  * amount fields are sometimes text ("Indefinite", "Decline to Disclose"), so a
    number is only returned when the text is actually a number.

Everything here is pure parsing plus two thin fetchers. The tests feed it sample
XML, so the offline suite never touches the network.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from . import net

XSL_SEGMENT = "/xslF345X06/"


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def _first(node, name: str):
    for element in node.iter():
        if _local(element.tag) == name:
            return element
    return None


def _value(node, name: str) -> str:
    """Text of a field, unwrapping the <value> child EDGAR uses for numbers."""
    element = _first(node, name)
    if element is None:
        return ""
    inner = _first(element, "value")
    if inner is not None and len(list(element)) > 0:
        return (inner.text or "").strip()
    return (element.text or "").strip()


def _number(text: str) -> float | None:
    if not text:
        return None
    cleaned = text.replace(",", "").replace("$", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def raw_xml_url(url: str) -> str:
    """The document itself, not the XSL-rendered HTML view of it."""
    return url.replace(XSL_SEGMENT, "/")


def parse_form_d(xml_text: str) -> dict:
    root = ET.fromstring(xml_text)
    offering = _value(root, "totalOfferingAmount")
    sold = _value(root, "totalAmountSold")
    remaining = _value(root, "totalRemaining")
    notes = []
    for label, text in (("offering amount", offering), ("amount sold", sold), ("amount remaining", remaining)):
        if text and _number(text) is None:
            notes.append(f"{label} not stated: '{text}'")
    investors = _number(_value(root, "investorCount"))
    related = sum(1 for element in root.iter() if _local(element.tag) == "relatedPersonInfo")
    return {
        "form": "D",
        "company": _value(root, "entityName") or _value(root, "companyName"),
        "entity_type": _value(root, "entityType"),
        "industry": _value(root, "industryGroupType"),
        "revenue_range": _value(root, "revenueRange"),
        "offering_amount": _number(offering),
        "amount_sold": _number(sold),
        "amount_remaining": _number(remaining),
        "offering_amount_text": offering,
        "amount_sold_text": sold,
        "investors": int(investors) if investors is not None else None,
        "related_persons": related,
        "is_amendment": _value(root, "isAmendment").lower() == "true",
        "first_sale_date": _value(root, "dateOfFirstSale"),
        "signed": _value(root, "signatureDate"),
        "notes": notes,
    }


INSIDER_CODES = {
    "P": "open market purchase",
    "S": "open market sale",
    "A": "grant or award",
    "M": "option exercise",
    "F": "tax withholding",
    "G": "gift",
    "C": "conversion",
}


def parse_form_4(xml_text: str) -> dict:
    root = ET.fromstring(xml_text)
    owner = _value(root, "rptOwnerName")
    transactions = []
    for node in root.iter():
        if _local(node.tag) != "nonDerivativeTransaction":
            continue
        code = _value(node, "transactionCode").upper()
        shares = _number(_value(node, "transactionShares"))
        price = _number(_value(node, "transactionPricePerShare"))
        transactions.append({
            "security": _value(node, "securityTitle"),
            "date": _value(node, "transactionDate"),
            "code": code,
            "meaning": INSIDER_CODES.get(code, "other"),
            "shares": shares,
            "price": price,
            "value": (shares * price) if (shares is not None and price is not None) else None,
            "direction": _value(node, "transactionAcquiredDisposedCode"),
            "shares_after": _number(_value(node, "sharesOwnedFollowingTransaction")),
        })

    def total(code: str, field: str) -> float:
        return sum(t[field] or 0.0 for t in transactions if t["code"] == code)

    return {
        "form": "4",
        "owner": owner,
        "is_director": _value(root, "isDirector").lower() == "true",
        "is_officer": _value(root, "isOfficer").lower() == "true",
        "is_ten_percent_owner": _value(root, "isTenPercentOwner").lower() == "true",
        "officer_title": _value(root, "officerTitle"),
        "transactions": transactions,
        "totals": {
            "purchase_shares": total("P", "shares"),
            "purchase_value": total("P", "value"),
            "sale_shares": total("S", "shares"),
            "sale_value": total("S", "value"),
            "award_shares": total("A", "shares"),
            "withholding_shares": total("F", "shares"),
        },
        "notes": [] if transactions else ["no non-derivative transactions in this filing"],
    }


def _filing_files(index_json: dict) -> list[str]:
    return [item["name"] for item in index_json.get("directory", {}).get("item", [])]


def fetch_form_d(index_url: str, offline: bool = False) -> dict:
    """Fetch a Form D by its filing index page URL and parse it."""
    import json
    import re

    match = re.search(r"/Archives/edgar/data/(\d+)/(\d+)/", index_url)
    if not match:
        raise ValueError(f"not an EDGAR filing index url: {index_url}")
    cik, accession = match.group(1), match.group(2)
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}"
    index = json.loads(net.get_text(f"{base}/index.json", ua=net.SEC_UA, offline=offline))
    xml_files = [name for name in _filing_files(index) if name.lower().endswith(".xml")]
    if not xml_files:
        raise LookupError("no XML document in this filing")
    body = net.get_text(f"{base}/{xml_files[0]}", ua=net.SEC_UA, offline=offline)
    parsed = parse_form_d(body)
    parsed["url"] = f"{base}/{xml_files[0]}"
    parsed["index_url"] = index_url
    return parsed


def fetch_form_4(url: str, offline: bool = False) -> dict:
    """Fetch a Form 4 by the URL the submissions API gives and parse it."""
    raw = raw_xml_url(url)
    parsed = parse_form_4(net.get_text(raw, ua=net.SEC_UA, offline=offline))
    parsed["url"] = raw
    return parsed
