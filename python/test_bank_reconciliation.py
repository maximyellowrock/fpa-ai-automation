"""
Checks the bank reconciliation against the answer key.

    python3 python/test_bank_reconciliation.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bank_reconciliation import ROOT, run  # noqa: E402

KEY = ROOT / "answer_key"

bank, items, summary = run()
expected = pd.read_csv(KEY / "bank_matching_expected.csv").fillna("")
key_summary = json.loads((KEY / "bank_reconciliation_summary.json").read_text())
key_items = pd.read_csv(KEY / "bank_reconciliation_items.csv")

checks = []


def check(name, ok):
    checks.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name)


m = expected.merge(bank.fillna(""), on="transaction_id", suffixes=("_exp", ""))
line_ok = (m.expected_cash_book_entries == m.matched_entries) & (m.expected_match_type == m.match_type)
check(f"every bank line matched correctly ({line_ok.sum()}/{len(m)})", bool(line_ok.all()))

check("difference after adjustments is £0.00", summary["difference_after_adjustments"] == 0)
check("adjusted balance = answer key",
      abs(summary["adjusted_cash_book_balance"] - key_summary["adjusted_cash_book_balance"]) < 0.01)
check("bank and cash book closing balances = answer key",
      summary["bank_closing_balance"] == key_summary["bank_closing_balance"]
      and summary["cash_book_closing_balance"] == key_summary["cash_book_closing_balance"])

for adjust in ["bank", "cash book"]:
    got = round(items.loc[items.adjust == adjust, "adjustment_gbp"].sum(), 2)
    exp = round(key_items.loc[key_items.adjust == adjust, "adjustment_gbp"].sum(), 2)
    check(f"total {adjust} adjustments = answer key (£{got:,.2f})", abs(got - exp) < 0.01)

check("transposition error found (£900, divisible by 9)",
      bool(((items.item == "transposition_error") & (items.adjustment_gbp.abs() == 900)).any()))
check("one bank receipt matched to two invoices", bool((bank.match_type == "one_to_many").any()))
check("deposit in transit confirmed in December statement",
      bool(items[items.item == "deposit_in_transit"].note.str.contains("Dec").all()))

print(f"\n{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
