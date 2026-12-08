"""
Checks the 13-week cash forecast against the answer key.

    python3 python/test_cash_forecast.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cash_forecast import CATEGORIES, ROOT, run  # noqa: E402

flows, table, summary = run()
expected = pd.read_csv(ROOT / "answer_key" / "cash_forecast_13_weeks_expected.csv")
checks = []


def check(name, ok):
    checks.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name)


check("13 weeks", len(table) == 13)
check("opening cash = reconciled balance from Module 3 (£63,617.78)",
      abs(table.opening_cash.iloc[0] - 63617.78) < 0.01)
check("each week opens where the last one closed",
      bool((table.opening_cash.iloc[1:].values - table.closing_cash.iloc[:-1].values == 0).all()))
check("closing cash = opening + all cash flows",
      abs(table.closing_cash.iloc[-1] - (table.opening_cash.iloc[0] + flows.amount_gbp.sum())) < 0.05)

worst = 0.0
for col in CATEGORIES + ["net_cash_flow", "closing_cash"]:
    worst = max(worst, (table[col] - expected[col]).abs().max())
check(f"every week and category = answer key (largest difference £{worst:.2f})", worst < 0.01)

check("timing items from the bank rec are not forecast again",
      not flows.reference.isin(["HMRC-PAYE-OCT", "INV-1085"]).any())
check("duplicate supplier invoice is not paid",
      not flows.reference.astype(str).str.contains("004-49651").any())
check("invoices over 90 days overdue are not counted on",
      not flows.reference.isin(["INV-1029"]).any())
check(f"cash warning weeks = answer key {summary['weeks_below_buffer']}",
      summary["weeks_below_buffer"] == expected.loc[expected.below_buffer, "week"].tolist())

print(f"\n{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
