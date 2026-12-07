"""
Module 3 - Bank reconciliation (November 2026)

Matches every line of the bank statement with the company's cash book,
finds the reconciling items and builds a bank reconciliation statement.

Run from the project folder:
    python3 python/bank_reconciliation.py
"""
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
DATE_TOLERANCE_DAYS = 3


# ---------------------------------------------------------------
# 1. Load data
# ---------------------------------------------------------------
def load_data():
    company = json.loads((DATA / "company.json").read_text())
    bank = pd.read_csv(DATA / "bank_statement_2026_11.csv")
    bank["date"] = pd.to_datetime(bank["date"], format="%d/%m/%Y")   # UK bank format
    cash = pd.read_csv(DATA / "cash_book_2026_11.csv", parse_dates=["date"])
    bills = pd.read_csv(DATA / "supplier_invoices.csv")
    dec = pd.read_csv(DATA / "bank_statement_2026_12_first_days.csv")
    dec["date"] = pd.to_datetime(dec["date"], format="%d/%m/%Y")
    # supplier invoice reference for each bill (the bank shows this, the cash book shows the bill id)
    cash = cash.merge(bills[["bill_id", "supplier_invoice_ref"]],
                      left_on="reference", right_on="bill_id", how="left").drop(columns="bill_id")
    return company, bank, cash, dec


# ---------------------------------------------------------------
# 2. Helpers
# ---------------------------------------------------------------
def bank_name(description):
    """The name part of a bank line: remove 'FPS CREDIT', 'DIRECT DEBIT' etc. and any references."""
    d = str(description).upper()
    d = re.sub(r"^(FPS CREDIT|FPS DEBIT|DIRECT DEBIT|BACS)\s+", "", d)
    d = re.sub(r"\bINV-?\d{4}\b|\b\d{3}-\d{5}\b|\bNOV PAYMENT\b|\bTRANSFER\b", "", d)
    return re.sub(r"[^A-Z ]", "", d).strip()


def name_similarity(counterparty, description):
    """0-1 score: does the bank line show this customer or supplier?
    Banks cut long names short, so 'BRICK LANE BAKEHOU' must match 'Brick Lane Bakehouse'."""
    b = bank_name(description)
    c = re.sub(r"[^A-Z ]", "", str(counterparty).upper()).strip()
    if not b or not c:
        return 0.0
    if c.startswith(b) or b.startswith(c):
        return 1.0
    return SequenceMatcher(None, c[:len(b)], b).ratio()


def refs_in_text(text):
    """Invoice references written in a bank description: INV-1069, INV1069, 003-55120."""
    text = str(text).upper()
    refs = {f"INV-{m}" for m in re.findall(r"INV-?(\d{4})", text)}
    refs |= set(re.findall(r"\b\d{3}-\d{5}\b", text))
    return refs


def close_dates(d1, d2):
    return abs((d1 - d2).days) <= DATE_TOLERANCE_DAYS


# ---------------------------------------------------------------
# 3. Matching (four passes, strictest first)
# ---------------------------------------------------------------
def match(bank, cash):
    bank = bank.copy()
    cash = cash.copy()
    bank["matched_entries"] = ""
    bank["match_type"] = ""
    cash["matched_txn"] = ""

    def link(bi, cis, mtype):
        bank.at[bi, "matched_entries"] = ";".join(cash.loc[cis, "entry_id"])
        bank.at[bi, "match_type"] = mtype
        cash.loc[cis, "matched_txn"] = bank.at[bi, "transaction_id"]

    def open_cash():
        return cash[cash.matched_txn == ""]

    # Pass 1: invoice reference + same amount
    for bi, b in bank.iterrows():
        refs = refs_in_text(b.description)
        if not refs:
            continue
        c = open_cash()
        hit = c[(c.reference.isin(refs) | c.supplier_invoice_ref.isin(refs))
                & ((c.amount_gbp - b.amount_gbp).abs() < 0.01)]
        if len(hit) == 1:
            link(bi, [hit.index[0]], "reference_or_amount")

    # Pass 2: same amount + similar name + date within tolerance
    for bi, b in bank[bank.match_type == ""].iterrows():
        c = open_cash()
        hit = c[((c.amount_gbp - b.amount_gbp).abs() < 0.01)
                & c.date.apply(lambda d: close_dates(d, b.date))
                & c.counterparty.apply(lambda n: name_similarity(n, b.description) >= 0.8)]
        if len(hit) >= 1:
            hit = hit.assign(gap=(hit.date - b.date).abs()).sort_values("gap")
            # receipts without an invoice number are the risky ones: label them separately
            mtype = "name_and_amount_only" if (b.amount_gbp > 0 and not refs_in_text(b.description)) \
                else "reference_or_amount"
            link(bi, [hit.index[0]], mtype)

    # Pass 3: one bank receipt = two cash book receipts from the same customer
    for bi, b in bank[(bank.match_type == "") & (bank.amount_gbp > 0)].iterrows():
        c = open_cash()
        c = c[(c.type == "receipt")
              & c.counterparty.apply(lambda n: name_similarity(n, b.description) >= 0.8)
              & c.date.apply(lambda d: close_dates(d, b.date))]
        done = False
        for i in c.index:
            for j in c.index:
                if i < j and abs(c.at[i, "amount_gbp"] + c.at[j, "amount_gbp"] - b.amount_gbp) < 0.01:
                    link(bi, [i, j], "one_to_many")
                    done = True
                    break
            if done:
                break

    # Pass 4: transposition error (same customer, close date, difference divisible by 9)
    for bi, b in bank[bank.match_type == ""].iterrows():
        c = open_cash()
        c = c[c.counterparty.apply(lambda n: name_similarity(n, b.description) >= 0.8)
              & c.date.apply(lambda d: close_dates(d, b.date))]
        for ci, e in c.iterrows():
            diff = round(abs(e.amount_gbp - b.amount_gbp) * 100)   # in pence
            if diff > 0 and diff % 9 == 0 and (e.amount_gbp > 0) == (b.amount_gbp > 0):
                link(bi, [ci], "transposition_error")
                break

    return bank, cash


# ---------------------------------------------------------------
# 4. Classify what is left
# ---------------------------------------------------------------
def classify(bank, cash, dec):
    items = []

    for bi, b in bank[bank.match_type == ""].iterrows():
        d = str(b.description).upper()
        if "FEE" in d or "CHARGE" in d:
            kind, note = "unmatched_bank_charge", "Bank charge, not yet in the cash book."
        elif "INTEREST" in d:
            kind, note = "unmatched_interest", "Interest from the bank, not yet in the cash book."
        elif "DIRECT DEBIT" in d and bank[(bank.match_type != "") & (bank.description == b.description)
                                          & ((bank.amount_gbp - b.amount_gbp).abs() < 0.01)].shape[0] > 0:
            kind, note = "unmatched_duplicate_direct_debit", "Same direct debit taken twice. Ask the supplier for a refund."
        else:
            kind, note = "unmatched_unidentified_receipt" if b.amount_gbp > 0 else "unmatched_unidentified_payment", \
                "No matching entry. Post to suspense and investigate."
        bank.at[bi, "match_type"] = kind
        items.append({"item": kind, "source": "bank", "reference": b.transaction_id,
                      "description": b.description, "amount_gbp": b.amount_gbp,
                      "adjust": "cash book", "adjustment_gbp": round(b.amount_gbp, 2), "note": note})

    # transposition errors: correct the cash book to the bank amount
    for bi, b in bank[bank.match_type == "transposition_error"].iterrows():
        e = cash[cash.entry_id == b.matched_entries].iloc[0]
        diff = round(b.amount_gbp - e.amount_gbp, 2)
        items.append({"item": "transposition_error", "source": "cash book", "reference": e.reference,
                      "description": f"Cash book {e.amount_gbp:.2f}, bank {b.amount_gbp:.2f}",
                      "amount_gbp": diff, "adjust": "cash book", "adjustment_gbp": diff,
                      "note": "Digits swapped in the cash book. Difference is divisible by 9."})

    # cash book entries with no bank line: timing differences, checked against December
    for ci, e in cash[cash.matched_txn == ""].iterrows():
        in_dec = dec[(dec.amount_gbp - e.amount_gbp).abs() < 0.01]
        cleared = in_dec.iloc[0].date.strftime("%d %b %Y") if len(in_dec) else "not yet"
        kind = "deposit_in_transit" if e.amount_gbp > 0 else "unpresented_payment"
        items.append({"item": kind, "source": "cash book", "reference": e.reference,
                      "description": e.counterparty, "amount_gbp": e.amount_gbp,
                      "adjust": "bank", "adjustment_gbp": round(e.amount_gbp, 2),
                      "note": f"Timing difference. Cleared by the bank: {cleared}."})
    return bank, pd.DataFrame(items)


# ---------------------------------------------------------------
# 5. Reconciliation statement
# ---------------------------------------------------------------
def reconcile(company, bank, cash, items):
    opening = company["opening_bank_balance_2026_11_01"]
    bank_close = round(bank.balance_gbp.iloc[-1], 2)
    cb_close = round(opening + cash.amount_gbp.sum(), 2)
    adj_bank = round(bank_close + items.loc[items.adjust == "bank", "adjustment_gbp"].sum(), 2)
    adj_cb = round(cb_close + items.loc[items.adjust == "cash book", "adjustment_gbp"].sum(), 2)
    return {
        "period": "November 2026",
        "opening_balance": opening,
        "bank_closing_balance": bank_close,
        "cash_book_closing_balance": cb_close,
        "adjusted_bank_balance": adj_bank,
        "adjusted_cash_book_balance": adj_cb,
        "difference_after_adjustments": round(adj_bank - adj_cb, 2),
        "bank_lines": int(len(bank)),
        "bank_lines_matched": int(bank.match_type.isin(
            ["reference_or_amount", "name_and_amount_only", "one_to_many"]).sum()),
        "reconciling_items": int(len(items)),
        "unidentified_receipts_gbp": round(items.loc[items.item == "unmatched_unidentified_receipt",
                                                     "amount_gbp"].sum(), 2),
    }


def run():
    company, bank, cash, dec = load_data()
    bank, cash = match(bank, cash)
    bank, items = classify(bank, cash, dec)
    summary = reconcile(company, bank, cash, items)

    OUT.mkdir(exist_ok=True)
    bank[["transaction_id", "date", "description", "amount_gbp", "matched_entries", "match_type"]] \
        .to_csv(OUT / "bank_matching.csv", index=False, date_format="%Y-%m-%d")
    items.to_csv(OUT / "bank_reconciliation_items.csv", index=False)
    (OUT / "bank_reconciliation_summary.json").write_text(json.dumps(summary, indent=2))
    return bank, items, summary


if __name__ == "__main__":
    bank, items, s = run()
    print("BANK RECONCILIATION - NOVEMBER 2026")
    print(f"Bank lines matched:        {s['bank_lines_matched']} of {s['bank_lines']}")
    print(f"Reconciling items:         {s['reconciling_items']}")
    print(f"Bank closing balance:      £{s['bank_closing_balance']:>12,.2f}")
    print(f"Cash book closing balance: £{s['cash_book_closing_balance']:>12,.2f}")
    print(f"Adjusted bank balance:     £{s['adjusted_bank_balance']:>12,.2f}")
    print(f"Adjusted cash book:        £{s['adjusted_cash_book_balance']:>12,.2f}")
    print(f"Difference:                £{s['difference_after_adjustments']:>12,.2f}")
    print()
    print(items[["item", "reference", "adjustment_gbp", "note"]].to_string(index=False))
