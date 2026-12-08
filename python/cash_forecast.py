"""
Module 4 - 13-week cash flow forecast (1 Dec 2026 - 1 Mar 2027)

Starts from the reconciled cash balance (Module 3) and adds every expected
cash movement, week by week:
  - money in from open customer invoices and from future sales
  - money out to suppliers (open bills, new AP inbox bills, future purchases)
  - payroll, rent and other regular payments, VAT and one-off payments
Weeks that close under the minimum cash buffer get a warning.

Run from the project folder (after bank_reconciliation.py):
    python3 python/cash_forecast.py
"""
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
WEEKS = 13
CATEGORIES = [
    "AR collections - open invoices", "AR collections - new sales",
    "AP payments - open bills", "AP payments - inbox bills", "AP payments - new purchases",
    "Payroll & taxes", "Overheads", "VAT", "Tax & one-off", "Other",
]


# ---------------------------------------------------------------
# 1. Load data and assumptions
# ---------------------------------------------------------------
def load():
    a = pd.read_csv(DATA / "forecast_assumptions.csv").set_index("assumption")["value"]
    company = json.loads((DATA / "company.json").read_text())
    sales = pd.read_csv(DATA / "sales_invoices.csv",
                        parse_dates=["invoice_date", "due_date", "paid_date"])
    bills = pd.read_csv(DATA / "supplier_invoices.csv", parse_dates=["invoice_date", "due_date"])
    budget = pd.read_csv(DATA / "budget.csv")
    recurring = pd.read_csv(DATA / "recurring_payments.csv")
    one_offs = pd.read_csv(DATA / "one_off_payments.csv", parse_dates=["date"])
    inbox = pd.read_csv(OUT / "ap_review.csv", parse_dates=["invoice_date", "due_date"])
    # safety: the same invoice must never be counted twice (e.g. the AP workflow was run twice)
    before = len(inbox)
    inbox = inbox.drop_duplicates(subset=["supplier_name", "supplier_invoice_ref"], keep="last")
    if len(inbox) < before:
        print(f"WARNING: ap_review.csv had {before - len(inbox)} duplicate rows. Each invoice is counted once.")
    # opening cash comes from Module 3, not typed by hand
    rec = json.loads((OUT / "bank_reconciliation_summary.json").read_text())
    return a, company, sales, bills, budget, recurring, one_offs, inbox, rec


# ---------------------------------------------------------------
# 2. Build every expected cash flow (one row per payment)
# ---------------------------------------------------------------
def build_flows(a, company, sales, bills, budget, recurring, one_offs, inbox):
    start = pd.Timestamp(a["forecast_start"])
    end = start + timedelta(days=7 * WEEKS - 1)
    as_of = pd.Timestamp(company["as_of_date"])
    flows = []

    def add(date, category, amount, ref=""):
        if start <= date <= end:
            flows.append({"date": date, "category": category,
                          "amount_gbp": round(float(amount), 2), "reference": ref})

    # 2a. Customer payment behaviour, learned from paid invoices
    paid = sales[sales.status == "paid"].copy()
    paid["days_late"] = (paid.paid_date - paid.due_date).dt.days
    delay = paid.groupby("customer_id").days_late.mean().round().astype(int)
    paid["days_to_pay"] = (paid.paid_date - paid.invoice_date).dt.days
    collection_days = int(round(np.average(paid.days_to_pay, weights=paid.gross_gbp)))

    # 2b. Open customer invoices
    for _, r in sales[sales.outstanding_gbp > 0].iterrows():
        if (as_of - r.due_date).days > 90:
            continue                                   # doubtful debt: do not count on it
        expected = r.due_date + timedelta(days=int(delay.get(r.customer_id, 0)))
        if expected <= as_of:
            expected = start + timedelta(days=7)       # overdue: collect after chasing, week 2
        add(expected, "AR collections - open invoices", r.outstanding_gbp, r.invoice_id)

    # 2c. Open supplier bills: paid on the due date
    for _, r in bills[bills.outstanding_gbp > 0].iterrows():
        add(r.due_date, "AP payments - open bills", -r.outstanding_gbp, r.bill_id)

    # 2d. New bills from the AP inbox (Module 2): skip duplicates, use net + VAT when the total is wrong
    for _, r in inbox.iterrows():
        issues = str(r.get("issues", ""))
        if "duplicate" in issues:
            continue
        amount = r.net_gbp + r.vat_gbp if "does not add up" in issues else r.gross_gbp
        add(r.due_date, "AP payments - inbox bills", -amount, r.supplier_invoice_ref)

    # 2e. Future sales and purchases from the budget, spread evenly over each day
    revenue = budget[budget.account == "Revenue"].set_index("month").budget_gbp
    sales_uplift = float(a["new_sales_vat_uplift"])
    buy_pct = float(a["new_purchases_pct_of_sales"])
    buy_uplift = float(a["new_purchases_vat_uplift"])
    buy_days = int(float(a["new_purchases_payment_days"]))
    day = start
    while day <= end:
        month = day.strftime("%Y-%m")
        if month in revenue.index:
            daily_net = revenue[month] / day.days_in_month
            add(day + timedelta(days=collection_days), "AR collections - new sales", daily_net * sales_uplift)
            add(day + timedelta(days=buy_days), "AP payments - new purchases", -daily_net * buy_pct * buy_uplift)
        day += timedelta(days=1)

    # 2f. Regular payments (payroll, rent, software...)
    for _, r in recurring.iterrows():
        month = pd.Timestamp(r.first_month + "-01")
        while month <= end:
            category = "Payroll & taxes" if r.account in ("Wages", "Payroll taxes") else "Overheads"
            add(month.replace(day=int(r.day_of_month)), category, r.amount_gbp, r["item"])
            month += pd.DateOffset(months=1)

    # 2g. VAT, one-off payments and the refund of the duplicate direct debit
    if float(a["vat_payable_gbp"]) > 0:
        add(pd.Timestamp(a["vat_payment_date"]), "VAT", -float(a["vat_payable_gbp"]), "VAT return Aug-Oct")
    if float(a["vat_repayment_gbp"]) > 0:
        add(pd.Timestamp(a["vat_repayment_date"]), "VAT", float(a["vat_repayment_gbp"]), "VAT repayment")
    for _, r in one_offs.iterrows():
        add(r.date, "Tax & one-off", r.amount_gbp, r["item"])
    add(pd.Timestamp(a["duplicate_dd_refund_date"]), "Other", float(a["duplicate_dd_refund_gbp"]),
        "Duplicate direct debit refund")

    flows = pd.DataFrame(flows).sort_values(["date", "category"]).reset_index(drop=True)
    flows["week"] = (flows.date - start).dt.days // 7 + 1
    return flows, start


# ---------------------------------------------------------------
# 3. Weekly table
# ---------------------------------------------------------------
def weekly_table(flows, start, opening_cash, buffer):
    t = flows.pivot_table(index="week", columns="category", values="amount_gbp",
                          aggfunc="sum", fill_value=0.0)
    t = t.reindex(index=range(1, WEEKS + 1), columns=CATEGORIES, fill_value=0.0).round(2)
    t["net_cash_flow"] = t[CATEGORIES].sum(axis=1).round(2)
    t["closing_cash"] = (opening_cash + t.net_cash_flow.cumsum()).round(2)
    t["opening_cash"] = (t.closing_cash - t.net_cash_flow).round(2)
    t["below_buffer"] = t.closing_cash < buffer
    t.insert(0, "week_start", [(start + timedelta(days=7 * (w - 1))).date() for w in t.index])
    t.insert(1, "week_end", [(start + timedelta(days=7 * w - 1)).date() for w in t.index])
    return t[["week_start", "week_end", "opening_cash"] + CATEGORIES
             + ["net_cash_flow", "closing_cash", "below_buffer"]].reset_index()


def run():
    a, company, sales, bills, budget, recurring, one_offs, inbox, rec = load()
    opening = rec["adjusted_cash_book_balance"]
    buffer = float(a["minimum_cash_buffer_gbp"])
    flows, start = build_flows(a, company, sales, bills, budget, recurring, one_offs, inbox)
    table = weekly_table(flows, start, opening, buffer)

    low = table.loc[table.closing_cash.idxmin()]
    summary = {
        "forecast_start": str(table.week_start.iloc[0]),
        "forecast_end": str(table.week_end.iloc[-1]),
        "opening_cash_gbp": opening,
        "closing_cash_week_13_gbp": float(table.closing_cash.iloc[-1]),
        "minimum_cash_gbp": float(low.closing_cash),
        "minimum_cash_week": int(low.week),
        "minimum_cash_week_start": str(low.week_start),
        "cash_buffer_gbp": buffer,
        "weeks_below_buffer": table.loc[table.below_buffer, "week"].astype(int).tolist(),
        "total_in_gbp": round(float(flows.loc[flows.amount_gbp > 0, "amount_gbp"].sum()), 2),
        "total_out_gbp": round(float(flows.loc[flows.amount_gbp < 0, "amount_gbp"].sum()), 2),
    }
    OUT.mkdir(exist_ok=True)
    flows.to_csv(OUT / "cash_forecast_flows.csv", index=False, date_format="%Y-%m-%d")
    table.to_csv(OUT / "cash_forecast_13_weeks.csv", index=False)
    (OUT / "cash_forecast_summary.json").write_text(json.dumps(summary, indent=2))
    return flows, table, summary


if __name__ == "__main__":
    flows, table, s = run()
    print("13-WEEK CASH FORECAST")
    print(f"Opening cash (reconciled, 30 Nov): £{s['opening_cash_gbp']:>11,.2f}")
    print(f"Closing cash week 13:              £{s['closing_cash_week_13_gbp']:>11,.2f}")
    print(f"Lowest point: week {s['minimum_cash_week']} ({s['minimum_cash_week_start']}): "
          f"£{s['minimum_cash_gbp']:,.2f}")
    if s["weeks_below_buffer"]:
        print(f"WARNING: cash below the £{s['cash_buffer_gbp']:,.0f} buffer in weeks {s['weeks_below_buffer']}")
    print()
    view = table[["week", "week_start", "opening_cash", "net_cash_flow", "closing_cash", "below_buffer"]]
    print(view.to_string(index=False))
