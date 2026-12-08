"""
Module 5 - Budget vs Actual (September - November 2026)

Compares the actual results from the general ledger with the budget,
by account and month, and builds a short P&L (profit and loss) summary.

Sign rule: income is positive, costs are negative.
So a positive variance is always good (favourable), a negative one is bad.

Run from the project folder:
    python3 python/budget_vs_actual.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
MONTHS = ["2026-09", "2026-10", "2026-11"]


# ---------------------------------------------------------------
# 1. Load
# ---------------------------------------------------------------
def load():
    gl = pd.read_csv(DATA / "general_ledger_sep_nov.csv", parse_dates=["date"])
    budget = pd.read_csv(DATA / "budget.csv")
    accounts = pd.read_csv(DATA / "chart_of_accounts.csv")
    return gl, budget, accounts


# ---------------------------------------------------------------
# 2. Budget vs actual by account and month
# ---------------------------------------------------------------
def compare(gl, budget, accounts):
    actual = (gl.assign(month=gl.date.dt.strftime("%Y-%m"))
                .groupby(["month", "account"], as_index=False).amount_gbp.sum()
                .rename(columns={"amount_gbp": "actual_gbp"}))
    budget = budget[budget.month.isin(MONTHS)]

    # outer join: keep budget lines with no spending AND spending with no budget
    bva = budget.merge(actual, on=["month", "account"], how="outer")
    bva["no_budget"] = bva.budget_gbp.isna()
    bva["no_actual"] = bva.actual_gbp.isna()
    bva[["budget_gbp", "actual_gbp"]] = bva[["budget_gbp", "actual_gbp"]].fillna(0.0)

    bva["variance_gbp"] = (bva.actual_gbp - bva.budget_gbp).round(2)
    bva["variance_pct"] = np.where(bva.budget_gbp != 0,
                                   (bva.variance_gbp / bva.budget_gbp.abs() * 100).round(1), np.nan)
    bva["favourable"] = bva.variance_gbp >= 0
    bva = bva.merge(accounts[["account", "group"]], on="account", how="left")
    return bva.sort_values(["month", "account"]).reset_index(drop=True).round(2)


# ---------------------------------------------------------------
# 3. P&L summary by month (budget and actual)
# ---------------------------------------------------------------
def pnl(bva):
    rows = []
    for month, m in bva.groupby("month"):
        for kind in ["budget_gbp", "actual_gbp"]:
            revenue = m.loc[m.group == "Income", kind].sum()
            cogs = -m.loc[m.group == "Cost of sales", kind].sum()
            overheads = -m.loc[m.group == "Overheads", kind].sum()
            other = m.loc[m.group == "Other income", kind].sum()
            gross = revenue - cogs
            rows.append({
                "month": month, "type": kind.replace("_gbp", ""),
                "revenue_gbp": round(revenue, 2),
                "cost_of_sales_gbp": round(cogs, 2),
                "gross_profit_gbp": round(gross, 2),
                "gross_margin_pct": round(gross / revenue * 100, 1) if revenue else None,
                "operating_expenses_gbp": round(overheads, 2),
                "operating_profit_gbp": round(gross - overheads, 2),
                "other_income_gbp": round(other, 2),
                "net_profit_before_tax_gbp": round(gross - overheads + other, 2),
            })
    return pd.DataFrame(rows)


def run():
    gl, budget, accounts = load()
    bva = compare(gl, budget, accounts)
    summary_pnl = pnl(bva)

    nov = bva[bva.month == "2026-11"]
    nov_a = summary_pnl[(summary_pnl.month == "2026-11") & (summary_pnl.type == "actual")].iloc[0]
    oct_a = summary_pnl[(summary_pnl.month == "2026-10") & (summary_pnl.type == "actual")].iloc[0]
    worst = nov[nov.variance_gbp < 0].sort_values("variance_gbp").head(3)
    ytd = bva.groupby("account")[["budget_gbp", "actual_gbp", "variance_gbp"]].sum().round(2)

    summary = {
        "month": "2026-11",
        "revenue_gbp": float(nov_a.revenue_gbp),
        "revenue_growth_vs_oct_pct": round((nov_a.revenue_gbp / oct_a.revenue_gbp - 1) * 100, 1),
        "gross_profit_gbp": float(nov_a.gross_profit_gbp),
        "gross_margin_pct": float(nov_a.gross_margin_pct),
        "operating_expenses_gbp": float(nov_a.operating_expenses_gbp),
        "operating_profit_gbp": float(nov_a.operating_profit_gbp),
        "operating_profit_budget_gbp": float(summary_pnl[(summary_pnl.month == "2026-11")
                                                         & (summary_pnl.type == "budget")].operating_profit_gbp.iloc[0]),
        "largest_unfavourable_variances": [
            {"account": r.account, "variance_gbp": float(r.variance_gbp),
             "variance_pct": None if pd.isna(r.variance_pct) else float(r.variance_pct)}
            for r in worst.itertuples()],
        "unbudgeted_items": nov.loc[nov.no_budget, "account"].tolist(),
        "ytd_sep_nov_variance_gbp": round(float(ytd.variance_gbp.sum()), 2),
    }

    OUT.mkdir(exist_ok=True)
    bva.to_csv(OUT / "budget_vs_actual.csv", index=False)
    summary_pnl.to_csv(OUT / "pnl_summary.csv", index=False)
    (OUT / "budget_vs_actual_summary.json").write_text(json.dumps(summary, indent=2))
    return bva, summary_pnl, summary


if __name__ == "__main__":
    bva, p, s = run()
    print("BUDGET VS ACTUAL - NOVEMBER 2026")
    print(f"Revenue:            £{s['revenue_gbp']:>10,.2f}  ({s['revenue_growth_vs_oct_pct']:+.1f}% vs October)")
    print(f"Gross profit:       £{s['gross_profit_gbp']:>10,.2f}  (margin {s['gross_margin_pct']}%)")
    print(f"Operating expenses: £{s['operating_expenses_gbp']:>10,.2f}")
    print(f"Operating profit:   £{s['operating_profit_gbp']:>10,.2f}  (budget £{s['operating_profit_budget_gbp']:,.2f})")
    print("\nLargest unfavourable variances (November):")
    for v in s["largest_unfavourable_variances"]:
        print(f"  {v['account']:<25} £{v['variance_gbp']:>10,.2f}  ({v['variance_pct']}%)")
    print("\nNovember by account:")
    view = bva[bva.month == "2026-11"][["account", "budget_gbp", "actual_gbp", "variance_gbp",
                                         "variance_pct", "favourable"]]
    print(view.to_string(index=False))
