"""
Checks the management KPIs against the answer key.

    python3 python/test_management_kpis.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from management_kpis import ROOT, run  # noqa: E402

k = run()
key = json.loads((ROOT / "answer_key" / "management_kpis_expected.json").read_text())
checks = []


def check(name, got, exp, tol=0.06):
    ok = abs(got - exp) <= tol if isinstance(exp, (int, float)) else got == exp
    checks.append(ok)
    print(("PASS  " if ok else "FAIL  ") + f"{name}: {got}" + ("" if ok else f" (expected {exp})"))


p, ar, ap, c = k["profit_and_loss"], k["receivables"], k["payables"], k["cash"]
check("revenue", p["revenue_gbp"], key["revenue_nov_gbp"])
check("gross margin %", p["gross_margin_pct"], key["gross_margin_nov_pct"])
check("operating profit", p["operating_profit_gbp"], key["operating_profit_nov_gbp"])
check("AR outstanding", ar["outstanding_gbp"], key["ar_outstanding_gbp"])
check("AR overdue", ar["overdue_gbp"], key["ar_overdue_gbp"])
check("AR over 90 days", ar["over_90_days_gbp"], key["ar_90_plus_gbp"])
check("customers over credit limit", sorted(ar["customers_over_credit_limit"]),
      sorted(key["customers_over_credit_limit"]))
check("DSO days", ar["dso_days"], key["dso_days"])
check("AP outstanding", ap["outstanding_gbp"], key["ap_outstanding_gbp"])
check("DPO days", ap["dpo_days"], key["dpo_days"])
check("reconciled cash", c["reconciled_cash_gbp"], key["reconciled_cash_gbp"])
check("bank reconciling item types", c["bank_reconciling_item_types"], key["bank_reconciling_items"])
check("forecast lowest cash", c["forecast_lowest_cash_gbp"], key["forecast_min_closing_cash_gbp"])
check("weeks below cash buffer", len(c["forecast_weeks_below_buffer"]), key["forecast_weeks_below_buffer"])
check("AP invoices needing approval", ap["new_invoices_need_approval"],
      key["ap_inbox_flags"]["needs_approval_over_5000"])
check("possible duplicate invoices", ap["possible_duplicates"], key["ap_inbox_flags"]["possible_duplicate"])

print(f"\n{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
