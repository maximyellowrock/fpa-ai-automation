"""
Checks Budget vs Actual against the answer key.

    python3 python/test_budget_vs_actual.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from budget_vs_actual import DATA, MONTHS, ROOT, run  # noqa: E402

bva, pnl, summary = run()
key = pd.read_csv(ROOT / "answer_key" / "budget_vs_actual_sep_nov.csv")
kpi = json.loads((ROOT / "answer_key" / "management_kpis_expected.json").read_text())
budget = pd.read_csv(DATA / "budget.csv")
gl = pd.read_csv(DATA / "general_ledger_sep_nov.csv")
checks = []


def check(name, ok):
    checks.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name)


check("no budget line is lost (outer join)",
      len(bva[~bva.no_budget]) == len(budget[budget.month.isin(MONTHS)]))
check("unbudgeted actuals are kept (interest income)", bool(bva.no_budget.any()))
check("total actual = general ledger total", abs(bva.actual_gbp.sum() - gl.amount_gbp.sum()) < 0.01)

m = key.merge(bva, on=["month", "account"], suffixes=("_key", ""))
check(f"every line = answer key ({len(m)}/{len(key)} lines)",
      len(m) == len(key) and bool(((m.variance_gbp - m.variance_gbp_key).abs() < 0.01).all()))
check("favourable / unfavourable = answer key", bool((m.favourable == m.favourable_key).all()))

for k in ["revenue_gbp", "gross_profit_gbp", "gross_margin_pct", "operating_expenses_gbp",
          "operating_profit_gbp"]:
    check(f"November {k} = answer key", abs(summary[k] - kpi[k.replace("_gbp", "_nov_gbp")
                                                           .replace("_pct", "_nov_pct")]) < 0.06)
check("revenue growth vs October = answer key",
      summary["revenue_growth_vs_oct_pct"] == kpi["revenue_growth_vs_oct_pct"])
check("three largest unfavourable variances = answer key",
      [v["account"] for v in summary["largest_unfavourable_variances"]]
      == [v["account"] for v in kpi["largest_unfavourable_variances_nov"]])

print(f"\n{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
