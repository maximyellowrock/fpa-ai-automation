"""
Module 6 (part 1) - Management KPIs

Collects the results of all modules into ONE file for the weekly report:
    output/management_kpis.json
n8n reads this file, Gemini writes the commentary, Gmail sends the report.
All numbers are calculated here, in Python. The AI does not calculate anything.

Run from the project folder (after modules 3-5):
    python3 python/management_kpis.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"


def read_json(name):
    return json.loads((OUT / name).read_text())


def run():
    company = json.loads((DATA / "company.json").read_text())
    as_of = pd.Timestamp(company["as_of_date"])
    window_start = as_of - pd.Timedelta(days=90)          # last 91 days: 1 Sep - 30 Nov
    days = (as_of - window_start).days + 1

    sales = pd.read_csv(DATA / "sales_invoices.csv", parse_dates=["invoice_date", "due_date"])
    bills = pd.read_csv(DATA / "supplier_invoices.csv", parse_dates=["invoice_date"])
    customers = pd.read_csv(DATA / "customers.csv")
    inbox = pd.read_csv(OUT / "ap_review.csv").drop_duplicates(
        subset=["supplier_name", "supplier_invoice_ref"], keep="last")
    rec = read_json("bank_reconciliation_summary.json")
    rec_items = pd.read_csv(OUT / "bank_reconciliation_items.csv")
    fc = read_json("cash_forecast_summary.json")
    bva = read_json("budget_vs_actual_summary.json")

    # ---- Accounts receivable ----
    open_ar = sales[sales.outstanding_gbp > 0].copy()
    open_ar["days_overdue"] = (as_of - open_ar.due_date).dt.days
    balance = open_ar.groupby("customer_id").outstanding_gbp.sum()
    limits = customers.set_index("customer_id")
    over_limit = [limits.at[c, "customer_name"] for c, b in balance.items()
                  if b > limits.at[c, "credit_limit_gbp"]]
    ar_out = round(open_ar.outstanding_gbp.sum(), 2)
    in_window = lambda d: (d >= window_start) & (d <= as_of)
    gross_sales = sales.loc[in_window(sales.invoice_date), "gross_gbp"].sum()

    # ---- Accounts payable ----
    ap_out = round(bills.outstanding_gbp.sum(), 2)
    gross_bills = bills.loc[in_window(bills.invoice_date), "gross_gbp"].sum()
    issues = inbox.issues.fillna("")

    kpis = {
        "company": company["name"],
        "as_of_date": company["as_of_date"],
        "profit_and_loss": {
            "month": bva["month"],
            "revenue_gbp": bva["revenue_gbp"],
            "revenue_growth_vs_last_month_pct": bva["revenue_growth_vs_oct_pct"],
            "gross_profit_gbp": bva["gross_profit_gbp"],
            "gross_margin_pct": bva["gross_margin_pct"],
            "operating_expenses_gbp": bva["operating_expenses_gbp"],
            "operating_profit_gbp": bva["operating_profit_gbp"],
            "operating_profit_budget_gbp": bva["operating_profit_budget_gbp"],
            "largest_unfavourable_variances": bva["largest_unfavourable_variances"],
        },
        "receivables": {
            "outstanding_gbp": ar_out,
            "overdue_gbp": round(open_ar.loc[open_ar.days_overdue > 0, "outstanding_gbp"].sum(), 2),
            "over_90_days_gbp": round(open_ar.loc[open_ar.days_overdue > 90, "outstanding_gbp"].sum(), 2),
            "customers_over_credit_limit": over_limit,
            "dso_days": round(ar_out / gross_sales * days, 1),
        },
        "payables": {
            "outstanding_gbp": ap_out,
            "dpo_days": round(ap_out / gross_bills * days, 1),
            "new_invoices_received": int(len(inbox)),
            "new_invoices_need_approval": int(inbox.approval.eq("required").sum()),
            "new_invoices_need_review": int(inbox.status.eq("needs_review").sum()),
            "possible_duplicates": int(issues.str.contains("duplicate").sum()),
            "totals_that_do_not_add_up": int(issues.str.contains("does not add up").sum()),
            "new_suppliers": int(issues.str.contains("new supplier").sum()),
        },
        "cash": {
            "reconciled_cash_gbp": rec["adjusted_cash_book_balance"],
            "bank_rec_difference_gbp": rec["difference_after_adjustments"],
            "bank_reconciling_item_types": int(rec_items["item"].nunique()),
            "unidentified_receipts_gbp": rec["unidentified_receipts_gbp"],
            "forecast_lowest_cash_gbp": fc["minimum_cash_gbp"],
            "forecast_lowest_week_start": fc["minimum_cash_week_start"],
            "forecast_cash_buffer_gbp": fc["cash_buffer_gbp"],
            "forecast_weeks_below_buffer": fc["weeks_below_buffer"],
            "forecast_closing_cash_week_13_gbp": fc["closing_cash_week_13_gbp"],
        },
    }
    (OUT / "management_kpis.json").write_text(json.dumps(kpis, indent=2))
    return kpis


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
