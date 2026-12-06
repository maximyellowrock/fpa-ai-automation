"""
Synthetic data generator for the FP&A AI Automation project.

Fictional company: Thameside Catering Supplies Ltd (London, UK)
A small wholesaler that sells food ingredients and packaging to cafes and restaurants.

As-of date for all reports: Monday 30 November 2026.
Bank reconciliation month: November 2026.
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

OUT = Path(__file__).parent / "data"
KEY = Path(__file__).parent / "answer_key"
OUT.mkdir(exist_ok=True)
KEY.mkdir(exist_ok=True)

AS_OF = date(2026, 11, 30)
NOV_START = date(2026, 11, 1)
OPENING_BANK_BALANCE = 52_800.00  # reconciled balance at 31 Oct 2026


def money(x):
    return round(float(x) + 1e-9, 2)


# --------------------------------------------------------------------------
# 1. Company
# --------------------------------------------------------------------------
company = {
    "name": "Thameside Catering Supplies Ltd",
    "city": "London",
    "country": "UK",
    "currency": "GBP",
    "vat_number": "GB 000 0000 00 (fictional)",
    "business": "Wholesale food ingredients and packaging for cafes and restaurants",
    "as_of_date": AS_OF.isoformat(),
    "bank": "Fictional Bank plc, business current account",
    "opening_bank_balance_2026_11_01": OPENING_BANK_BALANCE,
    "ap_approval_threshold_gbp": 5000,
    "payroll_monthly_gbp": 14200,
    "note": "All data is synthetic. Any match with a real business is a coincidence.",
}
(OUT / "company.json").write_text(json.dumps(company, indent=2))

# --------------------------------------------------------------------------
# 2. Customers
# --------------------------------------------------------------------------
# avg_delay = average days paid after the due date (negative = early)
customers_raw = [
    ("C001", "Brick Lane Bakehouse", "Sana Malik", "London", 30, 13000, -2),
    ("C002", "The Copper Kettle Cafe", "Tom Hughes", "London", 30, 5000, 3),
    ("C003", "Riverside Bistro", "Elena Rossi", "Kingston", 30, 14500, 0),
    ("C004", "Green Leaf Kitchen", "Priya Shah", "London", 30, 8000, 12),
    ("C005", "Harbour Fish Bar", "Gary Wills", "Southend-on-Sea", 30, 8000, 25),
    ("C006", "Little Italy Pizzeria", "Marco Bianchi", "London", 30, 14500, 2),
    ("C007", "Northside Coffee Co", "Jade Clarke", "Watford", 30, 6500, 8),
    ("C008", "Spice Route Restaurant", "Imran Ahmed", "Croydon", 60, 24000, 5),
    ("C009", "Old Town Tea Rooms", "Margaret Lee", "St Albans", 30, 5000, 40),
    ("C010", "Urban Burger Bar", "Leon Grant", "London", 30, 13000, 1),
    ("C011", "Sunrise Breakfast Club", "Chloe Evans", "Romford", 30, 8000, 18),
    ("C012", "Blue Door Deli", "Hannah Price", "Richmond", 30, 6500, -1),
    ("C013", "Station Road Sandwiches", "Ali Demir", "Ilford", 30, 5500, 55),
    ("C014", "Meadow Farm Shop Cafe", "Robert Fox", "Chelmsford", 60, 16000, 4),
    ("C015", "City Office Canteens Ltd", "Natalie Brooks", "London", 60, 32000, 10),
]
customers = pd.DataFrame(
    customers_raw,
    columns=["customer_id", "customer_name", "contact_name", "city",
             "payment_terms_days", "credit_limit_gbp", "_avg_delay"],
)
customers["email"] = customers["customer_name"].str.lower().str.replace(
    r"[^a-z]+", "", regex=True).map(lambda s: f"accounts@{s}.example")
customers[["customer_id", "customer_name", "contact_name", "email", "city",
           "payment_terms_days", "credit_limit_gbp"]].to_csv(
    OUT / "customers.csv", index=False)

# --------------------------------------------------------------------------
# 3. Sales invoices (AR) - August to November 2026
# --------------------------------------------------------------------------
sales_rows = []
inv_no = 1001
size = {  # typical net invoice size per customer
    "C001": 2240, "C002": 1120, "C003": 3040, "C004": 1760, "C005": 1440, "C006": 2560, "C007": 1280, "C008": 4160, "C009": 720, "C010": 2400, "C011": 1200, "C012": 1520, "C013": 960, "C014": 3360, "C015": 6080,
}
freq = {  # invoices per month
    "C001": 3, "C002": 2, "C003": 3, "C004": 2, "C005": 2, "C006": 3,
    "C007": 2, "C008": 2, "C009": 2, "C010": 3, "C011": 2, "C012": 2,
    "C013": 2, "C014": 2, "C015": 2,
}
for month in [8, 9, 10, 11]:
    for _, c in customers.iterrows():
        n = freq[c.customer_id]
        days = sorted(random.sample(range(1, 29), n))
        for d in days:
            inv_date = date(2026, month, d)
            if inv_date > AS_OF:
                continue
            category = random.choices(["Food ingredients", "Packaging"], [0.6, 0.4])[0]
            vat_rate = 0.0 if category == "Food ingredients" else 0.20
            net = money(size[c.customer_id] * np.random.uniform(0.7, 1.3))
            vat = money(net * vat_rate)
            sales_rows.append({
                "invoice_id": f"INV-{inv_no}",
                "customer_id": c.customer_id,
                "invoice_date": inv_date,
                "due_date": inv_date + timedelta(days=int(c.payment_terms_days)),
                "category": category,
                "net_gbp": net,
                "vat_rate": vat_rate,
                "vat_gbp": vat,
                "gross_gbp": money(net + vat),
                "_avg_delay": c._avg_delay,
            })
            inv_no += 1

sales = pd.DataFrame(sales_rows).sort_values(["invoice_date", "invoice_id"]).reset_index(drop=True)

# payments
sales["amount_paid_gbp"] = 0.0
sales["paid_date"] = pd.Series([None] * len(sales), dtype=object)
for i, r in sales.iterrows():
    delay = int(np.random.normal(r._avg_delay, 4))
    pay_date = r.due_date + timedelta(days=delay)
    if pay_date <= AS_OF:
        sales.at[i, "amount_paid_gbp"] = r.gross_gbp
        sales.at[i, "paid_date"] = pay_date

# Planted AR case 1: partial payment (customer paid 1,000 of a bigger invoice in November)
partial_idx = sales[(sales.customer_id == "C004") & (sales.invoice_date.map(lambda d: d.month) == 10)].index[0]
sales.at[partial_idx, "gross_gbp"] = 1200.00
sales.at[partial_idx, "vat_rate"] = 0.0
sales.at[partial_idx, "vat_gbp"] = 0.0
sales.at[partial_idx, "net_gbp"] = 1200.00
sales.at[partial_idx, "category"] = "Food ingredients"
sales.at[partial_idx, "amount_paid_gbp"] = 1000.00
sales.at[partial_idx, "paid_date"] = date(2026, 11, 17)

# Planted AR case 2: very old unpaid invoice (90+ days) from a slow payer
old_idx = sales[(sales.customer_id == "C013") & (sales.invoice_date.map(lambda d: d.month) == 8)].index[0]
sales.at[old_idx, "amount_paid_gbp"] = 0.0
sales.at[old_idx, "paid_date"] = None
sales.at[old_idx, "invoice_date"] = date(2026, 7, 28)
sales.at[old_idx, "due_date"] = date(2026, 8, 27)

# Planted AR case 3: invoice 61-90 days overdue (customer disputes a delivery)
mid_idx = sales[(sales.customer_id == "C011") & (sales.invoice_date.map(lambda d: d.month) == 8)].index[0]
sales.at[mid_idx, "invoice_date"] = date(2026, 8, 20)
sales.at[mid_idx, "due_date"] = date(2026, 9, 19)
sales.at[mid_idx, "amount_paid_gbp"] = 0.0
sales.at[mid_idx, "paid_date"] = None

sales["paid_date"] = pd.to_datetime(sales["paid_date"]).dt.date
sales["outstanding_gbp"] = (sales.gross_gbp - sales.amount_paid_gbp).round(2)


def status(r):
    if r.outstanding_gbp <= 0:
        return "paid"
    if r.amount_paid_gbp > 0:
        return "partially_paid"
    return "unpaid"


sales["status"] = sales.apply(status, axis=1)
sales_out = sales.drop(columns=["_avg_delay"])
sales_out.to_csv(OUT / "sales_invoices.csv", index=False)

# --------------------------------------------------------------------------
# 4. Suppliers
# --------------------------------------------------------------------------
suppliers_raw = [
    ("S001", "Thames Valley Flour Mills", "Cost of sales - stock", 30),
    ("S002", "Kent Dairy Co-op", "Cost of sales - stock", 14),
    ("S003", "GreenPack Packaging Ltd", "Cost of sales - stock", 30),
    ("S004", "Mediterranean Foods Import", "Cost of sales - stock", 45),
    ("S005", "Fresh Fields Produce", "Cost of sales - stock", 14),
    ("S006", "Docklands Property Ltd", "Rent", 0),
    ("S007", "PowerGrid Energy", "Utilities", 14),
    ("S008", "SwiftVan Fuel Cards", "Delivery & fuel", 30),
    ("S009", "CloudBooks Software", "Software", 0),
    ("S010", "Shield Business Insurance", "Insurance", 30),
    ("S011", "LocalReach Marketing", "Marketing", 30),
]
suppliers = pd.DataFrame(suppliers_raw, columns=["supplier_id", "supplier_name", "expense_category", "payment_terms_days"])
suppliers["email"] = suppliers["supplier_name"].str.lower().str.replace(
    r"[^a-z]+", "", regex=True).map(lambda s: f"billing@{s}.example")
suppliers.to_csv(OUT / "suppliers.csv", index=False)

# --------------------------------------------------------------------------
# 5. Supplier invoices (AP) - August to November 2026
# --------------------------------------------------------------------------
ap_rows = []
bill_no = 1
monthly_revenue = sales.groupby(sales.invoice_date.map(lambda d: d.month)).net_gbp.sum().to_dict()
stock_split = {"S001": 0.22, "S002": 0.18, "S003": 0.27, "S004": 0.18, "S005": 0.15}
for month in [8, 9, 10, 11]:
    cogs_target = monthly_revenue[month] * 0.62
    # stock suppliers: 2 bills each per month
    for sid, share in stock_split.items():
        for d in sorted(random.sample(range(2, 27), 2)):
            net = money(cogs_target * share / 2 * np.random.uniform(0.85, 1.15))
            vat_rate = 0.20 if sid == "S003" else 0.0
            ap_rows.append((sid, date(2026, month, d), net, vat_rate))
    # overheads
    ap_rows.append(("S006", date(2026, month, 1), 4500.00, 0.20))           # rent
    ap_rows.append(("S007", date(2026, month, 5), money(np.random.uniform(820, 1150)), 0.20))
    ap_rows.append(("S008", date(2026, month, 28), money(np.random.uniform(1300, 1700)), 0.20))
    ap_rows.append(("S009", date(2026, month, 3), 189.00, 0.20))
    ap_rows.append(("S010", date(2026, month, 10), 310.00, 0.0))
    if month in (9, 11):
        ap_rows.append(("S011", date(2026, month, 15), money(np.random.uniform(700, 1100)), 0.20))

ap = []
for sid, d, net, vr in sorted(ap_rows, key=lambda x: x[1]):
    s = suppliers.set_index("supplier_id").loc[sid]
    vat = money(net * vr)
    ap.append({
        "bill_id": f"BILL-{bill_no:04d}",
        "supplier_id": sid,
        "supplier_invoice_ref": f"{sid[1:]}-{random.randint(10000, 99999)}",
        "invoice_date": d,
        "due_date": d + timedelta(days=int(s.payment_terms_days)),
        "expense_category": s.expense_category,
        "net_gbp": net,
        "vat_rate": vr,
        "vat_gbp": vat,
        "gross_gbp": money(net + vat),
    })
    bill_no += 1
ap = pd.DataFrame(ap)

# company policy: pays on the due date (bank transfer), except rent/software = direct debit
ap["amount_paid_gbp"] = 0.0
ap["paid_date"] = pd.Series([None] * len(ap), dtype=object)
for i, r in ap.iterrows():
    pay = r.due_date
    if pay <= AS_OF:
        ap.at[i, "amount_paid_gbp"] = r.gross_gbp
        ap.at[i, "paid_date"] = pay
ap["paid_date"] = pd.to_datetime(ap["paid_date"]).dt.date
ap["outstanding_gbp"] = (ap.gross_gbp - ap.amount_paid_gbp).round(2)
ap["status"] = np.where(ap.outstanding_gbp <= 0, "paid", "unpaid")

# --------------------------------------------------------------------------
# 6. Cash book (company's own record) - November 2026
# --------------------------------------------------------------------------
cash = []
for _, r in sales[sales.paid_date.notna()].iterrows():
    if r.paid_date >= NOV_START and r.paid_date <= AS_OF:
        cust = customers.set_index("customer_id").loc[r.customer_id]
        cash.append({"date": r.paid_date, "type": "receipt", "reference": r.invoice_id,
                     "counterparty": cust.customer_name, "category": "Customer receipt",
                     "amount_gbp": money(r.amount_paid_gbp)})
for _, r in ap[ap.paid_date.notna()].iterrows():
    if r.paid_date >= NOV_START and r.paid_date <= AS_OF:
        sup = suppliers.set_index("supplier_id").loc[r.supplier_id]
        cash.append({"date": r.paid_date, "type": "payment", "reference": r.bill_id,
                     "counterparty": sup.supplier_name, "category": "Supplier payment",
                     "amount_gbp": -money(r.amount_paid_gbp)})
cash.append({"date": date(2026, 11, 25), "type": "payment", "reference": "PAYROLL-NOV",
             "counterparty": "Staff payroll", "category": "Wages",
             "amount_gbp": -14200.00})
cash.append({"date": date(2026, 11, 30), "type": "payment", "reference": "HMRC-PAYE-OCT",
             "counterparty": "HMRC PAYE/NIC", "category": "Payroll taxes",
             "amount_gbp": -3650.00})
cash_df = pd.DataFrame(cash).sort_values(["date", "reference"]).reset_index(drop=True)

# ---- planted reconciling items -------------------------------------------
recon_notes = []

# (a) Transposition error: a receipt recorded in the cash book with two digits swapped
tr_idx = cash_df[(cash_df.type == "receipt") & (cash_df.amount_gbp > 1000)].index[2]
true_amount = cash_df.at[tr_idx, "amount_gbp"]
s = f"{true_amount:.2f}"
digits = list(s.replace(".", ""))
# swap the first two different neighbouring digits
for k in range(len(digits) - 3):
    if digits[k] != digits[k + 1]:
        digits[k], digits[k + 1] = digits[k + 1], digits[k]
        break
wrong = float("".join(digits[:-2]) + "." + "".join(digits[-2:]))
cash_df.at[tr_idx, "amount_gbp"] = wrong
recon_notes.append({
    "item": "Transposition error in cash book",
    "reference": cash_df.at[tr_idx, "reference"],
    "cash_book_gbp": wrong, "bank_gbp": true_amount,
    "adjust": "cash book", "adjustment_gbp": money(true_amount - wrong),
    "explanation": "Receipt typed with two digits swapped. The bank amount is correct.",
})

# (b) Deposit in transit: receipt recorded on 30 Nov, reaches the bank on 2 Dec
dit_idx = cash_df[(cash_df.type == "receipt")].index[-1]
cash_df.at[dit_idx, "date"] = date(2026, 11, 30)
dit_ref = cash_df.at[dit_idx, "reference"]
dit_amt = cash_df.at[dit_idx, "amount_gbp"]
# keep the AR ledger consistent
sales.loc[sales.invoice_id == dit_ref, "paid_date"] = date(2026, 11, 30)
recon_notes.append({
    "item": "Deposit in transit", "reference": dit_ref,
    "cash_book_gbp": dit_amt, "bank_gbp": 0.0,
    "adjust": "bank", "adjustment_gbp": dit_amt,
    "explanation": "Recorded on 30 Nov, cleared by the bank on 2 Dec. Timing difference only.",
})

# (c) Unpresented payment: HMRC payment sent on 30 Nov, leaves the bank on 1 Dec
recon_notes.append({
    "item": "Unpresented payment", "reference": "HMRC-PAYE-OCT",
    "cash_book_gbp": -3650.00, "bank_gbp": 0.0,
    "adjust": "bank", "adjustment_gbp": -3650.00,
    "explanation": "Payment made on 30 Nov, shown by the bank on 1 Dec. Timing difference only.",
})

# ---- build the bank statement from the cash book ---------------------------
cash_df.insert(0, "entry_id", [f"CB-{i:04d}" for i in range(1, len(cash_df) + 1)])

# (h) One bank receipt pays two invoices (one-to-many match)
rec = cash_df[(cash_df.type == "receipt") & (~cash_df.index.isin([tr_idx, dit_idx]))]
multi = rec.groupby("counterparty").filter(lambda g: len(g) >= 2)
combo_cp = "City Office Canteens Ltd" if "City Office Canteens Ltd" in set(multi.counterparty) else multi.counterparty.iloc[0]
combo_idx = list(multi[multi.counterparty == combo_cp].index[:2])
combo_date = cash_df.at[combo_idx[1], "date"]
cash_df.at[combo_idx[0], "date"] = combo_date
for ci in combo_idx:
    sales.loc[sales.invoice_id == cash_df.at[ci, "reference"], "paid_date"] = combo_date

bank = []
for i, r in cash_df.iterrows():
    if r.reference in (dit_ref, "HMRC-PAYE-OCT"):
        continue  # timing differences, not in November bank
    if i == combo_idx[1]:
        continue  # included in the combined receipt below
    amt = r.amount_gbp
    match_type = "reference_or_amount"
    matched = r.entry_id
    if i == tr_idx:
        amt = true_amount
        match_type = "transposition_error"
    if r.type == "receipt":
        d = r.date + timedelta(days=random.choice([0, 0, 1, 1, 2, 3]))
        if d > AS_OF:
            d = AS_OF
        cp = r.counterparty.upper()[:18]
        if i == combo_idx[0]:
            amt = money(cash_df.at[combo_idx[0], "amount_gbp"] + cash_df.at[combo_idx[1], "amount_gbp"])
            desc = f"FPS CREDIT {cp} NOV PAYMENT"
            match_type = "one_to_many"
            matched = f"{cash_df.at[combo_idx[0], 'entry_id']};{cash_df.at[combo_idx[1], 'entry_id']}"
        else:
            ref_style = random.choice(["full", "full", "short", "none"])
            if ref_style == "full":
                desc = f"FPS CREDIT {cp} {r.reference}"
            elif ref_style == "short":
                desc = f"FPS CREDIT {cp} INV{r.reference[-4:]}"
            else:
                desc = f"FPS CREDIT {cp}"
                match_type = "name_and_amount_only"
    else:
        d = r.date
        if r.reference.startswith("BILL"):
            bill = ap.set_index("bill_id").loc[r.reference]
            if bill.supplier_id in ("S006", "S009"):
                desc = f"DIRECT DEBIT {r.counterparty.upper()[:20]}"
            else:
                desc = f"FPS DEBIT {r.counterparty.upper()[:20]} {bill.supplier_invoice_ref}"
        else:
            desc = f"BACS {r.counterparty.upper()}"
    bank.append({"date": d, "description": desc, "amount_gbp": money(amt),
                 "_matched": matched, "_type": match_type})

# (d) Bank charges - not in the cash book
bank.append({"date": date(2026, 11, 30), "description": "MONTHLY ACCOUNT FEE", "amount_gbp": -18.50,
             "_matched": "", "_type": "unmatched_bank_charge"})
bank.append({"date": date(2026, 11, 30), "description": "CHARGES FOR 38 FPS PAYMENTS", "amount_gbp": -11.40,
             "_matched": "", "_type": "unmatched_bank_charge"})
recon_notes.append({"item": "Bank charges", "reference": "-", "cash_book_gbp": 0.0, "bank_gbp": -29.90,
                    "adjust": "cash book", "adjustment_gbp": -29.90,
                    "explanation": "Monthly fee and payment charges taken by the bank. Not yet recorded."})

# (e) Interest received - not in the cash book
bank.append({"date": date(2026, 11, 30), "description": "CREDIT INTEREST", "amount_gbp": 3.12,
             "_matched": "", "_type": "unmatched_interest"})
recon_notes.append({"item": "Interest received", "reference": "-", "cash_book_gbp": 0.0, "bank_gbp": 3.12,
                    "adjust": "cash book", "adjustment_gbp": 3.12,
                    "explanation": "Interest paid by the bank. Not yet recorded."})

# (f) Unknown receipt - no invoice reference, not in the cash book
bank.append({"date": date(2026, 11, 19), "description": "FPS CREDIT J SMITH TRANSFER", "amount_gbp": 450.00,
             "_matched": "", "_type": "unmatched_unidentified_receipt"})
recon_notes.append({"item": "Unidentified receipt", "reference": "-", "cash_book_gbp": 0.0, "bank_gbp": 450.00,
                    "adjust": "cash book", "adjustment_gbp": 450.00,
                    "explanation": "Money received with no invoice reference. Record in suspense and investigate."})

# (g) Duplicate direct debit by the software supplier
sw = cash_df[cash_df.counterparty == "CloudBooks Software"].iloc[0]
bank.append({"date": sw.date + timedelta(days=1), "description": "DIRECT DEBIT CLOUDBOOKS SOFTWARE",
             "amount_gbp": money(sw.amount_gbp), "_matched": "", "_type": "unmatched_duplicate_direct_debit"})
recon_notes.append({"item": "Duplicate direct debit", "reference": sw.reference,
                    "cash_book_gbp": 0.0, "bank_gbp": money(sw.amount_gbp),
                    "adjust": "cash book", "adjustment_gbp": money(sw.amount_gbp),
                    "explanation": "Supplier collected the same bill twice. Record it and ask for a refund."})

bank_df = pd.DataFrame(bank).sort_values(["date", "description"]).reset_index(drop=True)
bank_df.insert(0, "transaction_id", [f"TXN-{i:04d}" for i in range(1, len(bank_df) + 1)])
bank_df["balance_gbp"] = (OPENING_BANK_BALANCE + bank_df.amount_gbp.cumsum()).round(2)
bank_df[["transaction_id", "date", "description", "amount_gbp", "_matched", "_type"]] \
    .rename(columns={"_matched": "expected_cash_book_entries", "_type": "expected_match_type"}) \
    .to_csv(KEY / "bank_matching_expected.csv", index=False)
bank_df = bank_df.drop(columns=["_matched", "_type"])
bank_df["date"] = bank_df["date"].map(lambda d: d.strftime("%d/%m/%Y"))  # UK bank format
bank_df.to_csv(OUT / "bank_statement_2026_11.csv", index=False)

cash_df.to_csv(OUT / "cash_book_2026_11.csv", index=False)

dec_open = money(bank_df.balance_gbp.iloc[-1])
dec = pd.DataFrame([
    {"date": date(2026, 12, 1), "description": "DIRECT DEBIT DOCKLANDS PROPERTY L", "amount_gbp": -5400.00},
    {"date": date(2026, 12, 1), "description": "BACS HMRC PAYE/NIC", "amount_gbp": -3650.00},
    {"date": date(2026, 12, 2), "description": f"FPS CREDIT {cash_df.loc[cash_df.reference == dit_ref, 'counterparty'].iloc[0].upper()[:18]} {dit_ref}", "amount_gbp": dit_amt},
    {"date": date(2026, 12, 3), "description": "DIRECT DEBIT CLOUDBOOKS SOFTWARE", "amount_gbp": -226.80},
])
dec.insert(0, "transaction_id", [f"TXN-12{i:02d}" for i in range(1, len(dec) + 1)])
dec["balance_gbp"] = (dec_open + dec.amount_gbp.cumsum()).round(2)
dec["date"] = dec["date"].map(lambda d: d.strftime("%d/%m/%Y"))
dec.to_csv(OUT / "bank_statement_2026_12_first_days.csv", index=False)

# save ledgers again (deposit-in-transit date changed)
sales.drop(columns=["_avg_delay"]).to_csv(OUT / "sales_invoices.csv", index=False)
ap.to_csv(OUT / "supplier_invoices.csv", index=False)

# ---- reconciliation answer key --------------------------------------------
bank_closing = money(bank_df.balance_gbp.iloc[-1])
cb_closing = money(OPENING_BANK_BALANCE + cash_df.amount_gbp.sum())
adj_bank = money(bank_closing + sum(n["adjustment_gbp"] for n in recon_notes if n["adjust"] == "bank"))
adj_cb = money(cb_closing + sum(n["adjustment_gbp"] for n in recon_notes if n["adjust"] == "cash book"))
assert abs(adj_bank - adj_cb) < 0.01, (adj_bank, adj_cb)

pd.DataFrame(recon_notes).to_csv(KEY / "bank_reconciliation_items.csv", index=False)
(KEY / "bank_reconciliation_summary.json").write_text(json.dumps({
    "opening_balance": OPENING_BANK_BALANCE,
    "bank_closing_balance": bank_closing,
    "cash_book_closing_balance": cb_closing,
    "adjusted_bank_balance": adj_bank,
    "adjusted_cash_book_balance": adj_cb,
    "difference_after_adjustments": money(adj_bank - adj_cb),
    "bank_lines": len(bank_df),
    "cash_book_lines": len(cash_df),
    "reconciling_items": len(recon_notes),
}, indent=2))

# --------------------------------------------------------------------------
# 7. AR aging answer key (as at 30 Nov 2026)
# --------------------------------------------------------------------------
open_ar = sales[sales.outstanding_gbp > 0].copy()
open_ar["days_overdue"] = open_ar.due_date.map(lambda d: (AS_OF - d).days)


def bucket(d):
    if d <= 0:
        return "Not due"
    if d <= 30:
        return "1-30"
    if d <= 60:
        return "31-60"
    if d <= 90:
        return "61-90"
    return "90+"


open_ar["aging_bucket"] = open_ar.days_overdue.map(bucket)
aging = open_ar.pivot_table(index="customer_id", columns="aging_bucket", values="outstanding_gbp",
                            aggfunc="sum", fill_value=0).round(2)
for col in ["Not due", "1-30", "31-60", "61-90", "90+"]:
    if col not in aging:
        aging[col] = 0.0
aging = aging[["Not due", "1-30", "31-60", "61-90", "90+"]]
aging["total_gbp"] = aging.sum(axis=1).round(2)
aging = aging.join(customers.set_index("customer_id")[["customer_name", "credit_limit_gbp"]])
aging["over_credit_limit"] = aging.total_gbp > aging.credit_limit_gbp
aging.reset_index().to_csv(KEY / "ar_aging_2026_11_30.csv", index=False)
open_ar[["invoice_id", "customer_id", "due_date", "outstanding_gbp", "days_overdue", "aging_bucket"]] \
    .to_csv(KEY / "ar_open_invoices_2026_11_30.csv", index=False)

# --------------------------------------------------------------------------
# 8. Budget (Sep 2026 - Feb 2027)
# --------------------------------------------------------------------------
months = ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01", "2027-02"]
seasonal = [1.00, 1.03, 1.06, 1.15, 0.85, 0.92]
base_rev = 74000
budget = []
for m, s in zip(months, seasonal):
    rev = base_rev * s
    lines = {
        "Revenue": rev,
        "Cost of sales - stock": -rev * 0.61,
        "Wages": -14200,
        "Payroll taxes": -3650,
        "Rent": -4500,
        "Utilities": -950,
        "Delivery & fuel": -1450,
        "Software": -189,
        "Insurance": -310,
        "Marketing": -600,
        "Bank charges": -25,
    }
    for acc, v in lines.items():
        budget.append({"month": m, "account": acc, "budget_gbp": money(v)})
pd.DataFrame(budget).to_csv(OUT / "budget.csv", index=False)

# General ledger (Sep - Nov 2026): one line per accounting entry, the source for actuals
gl = []
for _, r in sales.iterrows():
    gl.append({"date": r.invoice_date, "source": "sales_invoice", "reference": r.invoice_id,
               "account": "Revenue", "amount_gbp": r.net_gbp})
for _, r in ap.iterrows():
    gl.append({"date": r.invoice_date, "source": "supplier_invoice", "reference": r.bill_id,
               "account": r.expense_category, "amount_gbp": -r.net_gbp})
for m in [9, 10, 11]:
    gl.append({"date": date(2026, m, 25), "source": "payroll", "reference": f"PAYROLL-2026-{m:02d}",
               "account": "Wages", "amount_gbp": -14200.00})
    gl.append({"date": date(2026, m, 25), "source": "payroll", "reference": f"PAYE-2026-{m:02d}",
               "account": "Payroll taxes", "amount_gbp": -3650.00})
gl.append({"date": date(2026, 9, 30), "source": "bank", "reference": "BANK-FEES-2026-09", "account": "Bank charges", "amount_gbp": -21.40})
gl.append({"date": date(2026, 10, 31), "source": "bank", "reference": "BANK-FEES-2026-10", "account": "Bank charges", "amount_gbp": -24.10})
gl.append({"date": date(2026, 11, 30), "source": "bank_rec", "reference": "BANK-FEES-2026-11", "account": "Bank charges", "amount_gbp": -29.90})
gl.append({"date": date(2026, 11, 30), "source": "bank_rec", "reference": "INTEREST-2026-11", "account": "Interest income", "amount_gbp": 3.12})
gl = pd.DataFrame(gl)
gl = gl[(gl.date >= date(2026, 9, 1)) & (gl.date <= AS_OF)].sort_values(["date", "reference"]).reset_index(drop=True)
gl.insert(0, "gl_id", [f"GL-{i:05d}" for i in range(1, len(gl) + 1)])
gl.to_csv(OUT / "general_ledger_sep_nov.csv", index=False)

actuals = gl.assign(month=gl.date.map(lambda d: d.strftime("%Y-%m"))) \
    .groupby(["month", "account"], as_index=False).amount_gbp.sum().rename(columns={"amount_gbp": "actual_gbp"})
bud = pd.DataFrame(budget)
bud = bud[bud.month.isin(["2026-09", "2026-10", "2026-11"])]
# outer join: keep budget lines with no spend AND spend with no budget
bva = bud.merge(actuals, on=["month", "account"], how="outer")
bva["no_budget"] = bva.budget_gbp.isna()
bva["no_actual"] = bva.actual_gbp.isna()
bva[["budget_gbp", "actual_gbp"]] = bva[["budget_gbp", "actual_gbp"]].fillna(0.0)
bva["variance_gbp"] = (bva.actual_gbp - bva.budget_gbp).round(2)
bva["variance_pct"] = np.where(bva.budget_gbp != 0, (bva.variance_gbp / bva.budget_gbp.abs() * 100).round(1), np.nan)
bva["favourable"] = bva.variance_gbp >= 0  # signs: income +, costs -, so a higher number is always better
bva = bva.sort_values(["month", "account"]).reset_index(drop=True)
bva.round(2).to_csv(KEY / "budget_vs_actual_sep_nov.csv", index=False)

# --------------------------------------------------------------------------
# 9. VAT return Aug-Oct 2026 (computed from the ledgers) + recurring payments
# --------------------------------------------------------------------------
in_q = lambda d: date(2026, 8, 1) <= d <= date(2026, 10, 31)
output_vat = money(sales[sales.invoice_date.map(in_q)].vat_gbp.sum())
input_vat = money(ap[ap.invoice_date.map(in_q)].vat_gbp.sum())
vat_net = money(output_vat - input_vat)  # positive = pay HMRC, negative = HMRC repays
vat_return = {
    "period": "2026-08-01 to 2026-10-31",
    "output_vat_gbp": output_vat,
    "input_vat_gbp": input_vat,
    "net_vat_gbp": vat_net,
    "position": "payable" if vat_net > 0 else "repayment",
    "filing_and_payment_deadline": "2026-12-07",
    "note": "UK deadline is 1 month and 7 days after the period end. Most food sales are zero-rated, "
            "so input VAT can be higher than output VAT.",
}
(KEY / "vat_return_aug_oct_2026.json").write_text(json.dumps(vat_return, indent=2))

recurring = pd.DataFrame([
    # first_month: bills before this month are already in the AP ledger or the AP inbox
    {"item": "Payroll", "account": "Wages", "day_of_month": 25, "amount_gbp": -14200.00, "first_month": "2026-12"},
    {"item": "HMRC PAYE/NIC", "account": "Payroll taxes", "day_of_month": 22, "amount_gbp": -3650.00, "first_month": "2026-12"},
    {"item": "Rent (Docklands Property Ltd, direct debit)", "account": "Rent", "day_of_month": 1, "amount_gbp": -5400.00, "first_month": "2026-12"},
    {"item": "Software (CloudBooks, direct debit)", "account": "Software", "day_of_month": 3, "amount_gbp": -226.80, "first_month": "2026-12"},
    {"item": "Bank charges", "account": "Bank charges", "day_of_month": 28, "amount_gbp": -25.00, "first_month": "2026-12"},
    {"item": "Insurance (Shield Business Insurance)", "account": "Insurance", "day_of_month": 9, "amount_gbp": -310.00, "first_month": "2027-01"},
    {"item": "Utilities (PowerGrid Energy)", "account": "Utilities", "day_of_month": 19, "amount_gbp": -1180.00, "first_month": "2027-01"},
    {"item": "Delivery & fuel (SwiftVan)", "account": "Delivery & fuel", "day_of_month": 27, "amount_gbp": -1800.00, "first_month": "2027-01"},
    {"item": "Marketing (LocalReach)", "account": "Marketing", "day_of_month": 14, "amount_gbp": -720.00, "first_month": "2027-01"},
])
recurring.to_csv(OUT / "recurring_payments.csv", index=False)

# --------------------------------------------------------------------------
# 10. Chart of accounts
# --------------------------------------------------------------------------
pd.DataFrame([
    ("4000", "Revenue", "Income"),
    ("5000", "Cost of sales - stock", "Cost of sales"),
    ("7000", "Wages", "Overheads"),
    ("7010", "Payroll taxes", "Overheads"),
    ("7100", "Rent", "Overheads"),
    ("7200", "Utilities", "Overheads"),
    ("7300", "Delivery & fuel", "Overheads"),
    ("7400", "Software", "Overheads"),
    ("7500", "Insurance", "Overheads"),
    ("7600", "Marketing", "Overheads"),
    ("7900", "Bank charges", "Overheads"),
    ("8000", "Interest income", "Other income"),
], columns=["account_code", "account", "group"]).to_csv(OUT / "chart_of_accounts.csv", index=False)

print("bank closing", bank_closing, "| cash book closing", cb_closing, "| adjusted", adj_bank, adj_cb)
print("sales invoices", len(sales), "| AP bills", len(ap), "| bank lines", len(bank_df), "| cash book lines", len(cash_df))
print(aging[["customer_name", "total_gbp", "90+", "over_credit_limit"]].to_string())

# --------------------------------------------------------------------------
# 11. AP inbox: new supplier invoices as PDF (for the AI to read)
# --------------------------------------------------------------------------
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

INBOX = OUT / "ap_inbox"
INBOX.mkdir(exist_ok=True)
for f in INBOX.glob("*.pdf"):
    f.unlink()

dup = ap[(ap.supplier_id == "S004") & (ap.status == "unpaid")].iloc[0]

inbox = [
    # file, supplier, address, inv_ref, date, due, lines[(desc, qty, unit)], vat_rate, style, gross_override, expected_flags
    dict(file="tvfm_inv_88213_scan.pdf", supplier="Thames Valley Flour Mills", address="Unit 4, Mill Lane, Reading RG1 2AB",
         ref="001-88213", date=date(2026, 11, 26), terms=30,
         lines=[("Strong white bread flour 16kg", 90, 14.20), ("Pizza flour Tipo 00 25kg", 40, 29.50)],
         vat=0.0, style="scanned", gross_override=None, flags=["scanned_image_no_text_layer"]),
    dict(file="greenpack_GP-55120.pdf", supplier="GreenPack Packaging Ltd", address="12 Riverside Park, Dartford DA1 5QQ",
         ref="003-55120", date=date(2026, 11, 27), terms=30,
         lines=[("Kraft takeaway boxes (case of 300)", 60, 38.00), ("Compostable cups 12oz (case of 1000)", 25, 64.00),
                ("Paper carrier bags (case of 250)", 20, 31.00)],
         vat=0.20, style="modern", gross_override=None, flags=["needs_approval_over_5000"]),
    dict(file="kentdairy_30112026.pdf", supplier="Kent Dairy Co-op", address="Orchard Farm, Ashford TN24 8HE",
         ref="002-61904", date=date(2026, 11, 30), terms=14,
         lines=[("Whole milk 4 pint", 220, 1.65), ("Mozzarella block 2kg", 35, 11.80), ("Unsalted butter 5kg", 12, 28.40)],
         vat=0.0, style="minimal", gross_override=None, flags=["due_date_missing_use_terms"], hide_due=True),
    dict(file="medfoods_duplicate.pdf", supplier="Mediterranean Foods Import", address="88 Dock Road, Tilbury RM18 7EH",
         ref=dup.supplier_invoice_ref, date=dup.invoice_date, terms=45,
         lines=[("Mixed Mediterranean goods (see delivery note)", 1, float(dup.net_gbp))],
         vat=0.0, style="classic", gross_override=None, flags=["possible_duplicate"]),
    dict(file="powergrid_dec_bill.pdf", supplier="PowerGrid Energy", address="PO Box 2210, Bristol BS1 9ZZ",
         ref="007-40117", date=date(2026, 11, 28), terms=14,
         lines=[("Electricity 01/11/2026 - 30/11/2026", 1, 1012.40)],
         vat=0.20, style="modern", gross_override=1241.88, flags=["vat_or_total_mismatch"]),
    dict(file="quickfix_job_7731.pdf", supplier="QuickFix Refrigeration Services", address="3 Station Yard, Barking IG11 7BT",
         ref="QF-7731", date=date(2026, 11, 29), terms=7,
         lines=[("Emergency call-out", 1, 120.00), ("Compressor repair, cold room 2", 1, 520.00)],
         vat=0.20, style="minimal", gross_override=None, flags=["new_supplier_not_in_master_data"]),
]



def draw_scanned(path, b, net, vat, gross, due):
    """Create an image-only PDF that looks like a scanned paper invoice (no text layer)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    w, h = 1240, 1754  # A4 at 150 dpi
    img = Image.new("L", (w, h), 245)
    d = ImageDraw.Draw(img)

    def font(size, bold=False):
        names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
        for n in names:
            try:
                return ImageFont.truetype(n, size)
            except OSError:
                continue
        return ImageFont.load_default(size=size)

    d.text((90, 90), b["supplier"], font=font(44, True), fill=30)
    d.text((90, 150), b["address"], font=font(22), fill=60)
    d.text((90, 230), "INVOICE", font=font(34, True), fill=30)
    y = 320
    for label, val in [("Invoice no.", b["ref"]), ("Date", b["date"].strftime("%d/%m/%Y")), ("Due", due.strftime("%d/%m/%Y"))]:
        d.text((760, y), f"{label}: {val}", font=font(24), fill=40); y += 38
    d.text((90, 320), "Bill to: Thameside Catering Supplies Ltd", font=font(24), fill=40)
    d.text((90, 358), "21 Wharf Street, London E14 3XX", font=font(24), fill=40)
    y = 520
    d.text((90, y), "Description", font=font(24, True), fill=30); d.text((1030, y), "Amount", font=font(24, True), fill=30)
    d.line((90, y + 40, 1150, y + 40), fill=80, width=2); y += 60
    for desc, q, u in b["lines"]:
        d.text((90, y), f"{desc}  x{q} @ £{u:,.2f}", font=font(24), fill=40)
        d.text((1000, y), f"£{q * u:,.2f}", font=font(24), fill=40); y += 44
    y += 30
    for label, val in [("Net", net), ("VAT", vat), ("TOTAL", gross)]:
        d.text((760, y), label, font=font(26, label == "TOTAL"), fill=30)
        d.text((1000, y), f"£{val:,.2f}", font=font(26, label == "TOTAL"), fill=30); y += 46
    d.text((90, 1650), "Fictional document created for a portfolio project.", font=font(18), fill=90)
    # scanner effects: small rotation, blur and noise
    img = img.rotate(0.9, resample=Image.BICUBIC, fillcolor=235).filter(ImageFilter.GaussianBlur(0.8))
    noise = Image.effect_noise((w, h), 18)
    img = Image.blend(img, noise, 0.08)
    img.convert("RGB").save(path, "PDF", resolution=150)

key_rows = []
for b in inbox:
    net = money(sum(q * u for _, q, u in b["lines"]))
    vat = money(net * b["vat"])
    gross = b["gross_override"] if b["gross_override"] else money(net + vat)
    due = b["date"] + timedelta(days=b["terms"])
    if b["style"] == "scanned":
        draw_scanned(INBOX / b["file"], b, net, vat, gross, due)
        key_rows.append({
            "file": b["file"], "supplier_name": b["supplier"], "supplier_invoice_ref": b["ref"],
            "invoice_date": b["date"].isoformat(), "due_date": due.isoformat(),
            "net_gbp": net, "vat_gbp": vat, "gross_gbp": gross,
            "expected_flags": ";".join(b["flags"]) if b["flags"] else "none",
        })
        continue
    c = canvas.Canvas(str(INBOX / b["file"]), pagesize=A4)
    W, H = A4
    if b["style"] == "modern":
        c.setFillColorRGB(0.12, 0.35, 0.30); c.rect(0, H - 40 * mm, W, 40 * mm, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1); c.setFont("Helvetica-Bold", 20); c.drawString(20 * mm, H - 22 * mm, b["supplier"])
        c.setFont("Helvetica", 9); c.drawString(20 * mm, H - 30 * mm, b["address"])
        c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica-Bold", 16); c.drawRightString(W - 20 * mm, H - 55 * mm, "TAX INVOICE")
        date_str = b["date"].strftime("%d %B %Y"); due_str = due.strftime("%d %B %Y")
    elif b["style"] == "minimal":
        c.setFont("Helvetica-Bold", 14); c.drawString(20 * mm, H - 25 * mm, b["supplier"].upper())
        c.setFont("Helvetica", 9); c.drawString(20 * mm, H - 31 * mm, b["address"])
        c.setFont("Helvetica", 12); c.drawRightString(W - 20 * mm, H - 25 * mm, "Invoice")
        date_str = b["date"].strftime("%d/%m/%Y"); due_str = due.strftime("%d/%m/%Y")
    else:
        c.setFont("Times-Bold", 22); c.drawCentredString(W / 2, H - 25 * mm, b["supplier"])
        c.setFont("Times-Roman", 10); c.drawCentredString(W / 2, H - 32 * mm, b["address"])
        c.line(20 * mm, H - 36 * mm, W - 20 * mm, H - 36 * mm)
        c.setFont("Times-Bold", 14); c.drawString(20 * mm, H - 48 * mm, "INVOICE")
        date_str = b["date"].strftime("%-d %b %Y"); due_str = due.strftime("%-d %b %Y")

    y = H - 68 * mm
    c.setFont("Helvetica", 10)
    header = [("Invoice number", b["ref"]), ("Invoice date", date_str)]
    if not b.get("hide_due"):
        header.append(("Payment due", due_str))
    for label, val in header:
        c.drawString(W - 90 * mm, y, label + ":"); c.drawRightString(W - 20 * mm, y, val); y -= 6 * mm
    c.setFont("Helvetica-Bold", 10); c.drawString(20 * mm, H - 68 * mm, "Bill to:")
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, H - 74 * mm, "Thameside Catering Supplies Ltd")
    c.drawString(20 * mm, H - 80 * mm, "21 Wharf Street, London E14 3XX")

    y = H - 100 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, y, "Description"); c.drawRightString(130 * mm, y, "Qty")
    c.drawRightString(160 * mm, y, "Unit price"); c.drawRightString(W - 20 * mm, y, "Amount")
    c.line(20 * mm, y - 2 * mm, W - 20 * mm, y - 2 * mm); y -= 8 * mm
    c.setFont("Helvetica", 10)
    for desc, q, u in b["lines"]:
        c.drawString(20 * mm, y, desc); c.drawRightString(130 * mm, y, f"{q}")
        c.drawRightString(160 * mm, y, f"£{u:,.2f}"); c.drawRightString(W - 20 * mm, y, f"£{q * u:,.2f}")
        y -= 7 * mm
    c.line(110 * mm, y + 3 * mm, W - 20 * mm, y + 3 * mm)
    y -= 5 * mm
    for label, val, bold in [("Net", net, False), (f"VAT {int(b['vat'] * 100)}%", vat, False), ("Total due", gross, True)]:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 10)
        c.drawString(115 * mm, y, label); c.drawRightString(W - 20 * mm, y, f"£{val:,.2f}"); y -= 7 * mm
    c.setFont("Helvetica", 8)
    if b.get("hide_due"):
        c.drawString(20 * mm, 30 * mm, f"Payment terms: {b['terms']} days from the invoice date.")
    c.drawString(20 * mm, 25 * mm, f"Please pay by bank transfer quoting {b['ref']}. Thank you for your business.")
    c.drawString(20 * mm, 20 * mm, "Fictional document created for a portfolio project.")
    c.save()

    key_rows.append({
        "file": b["file"], "supplier_name": b["supplier"], "supplier_invoice_ref": b["ref"],
        "invoice_date": b["date"].isoformat(), "due_date": due.isoformat(),
        "net_gbp": net, "vat_gbp": vat, "gross_gbp": gross,
        "expected_flags": ";".join(b["flags"]) if b["flags"] else "none",
    })

pd.DataFrame(key_rows).to_csv(KEY / "ap_inbox_expected.csv", index=False)
print("AP inbox PDFs:", len(key_rows))

# --------------------------------------------------------------------------
# 12. 13-week cash forecast: assumptions + expected result
# --------------------------------------------------------------------------
FC_START = date(2026, 12, 1)
FC_END = FC_START + timedelta(days=13 * 7 - 1)   # 1 Mar 2027
CASH_BUFFER = 25_000.00
OPENING_CASH = adj_cb                              # reconciled balance at 30 Nov 2026

# customer payment behaviour from history: average days paid after the due date
paid_hist = sales[sales.status == "paid"].copy()
paid_hist["delay"] = paid_hist.apply(lambda r: (r.paid_date - r.due_date).days, axis=1)
cust_delay = paid_hist.groupby("customer_id").delay.mean().round().astype(int)
pd.DataFrame({"customer_id": cust_delay.index, "avg_days_after_due": cust_delay.values}) \
    .to_csv(KEY / "customer_payment_behaviour.csv", index=False)
paid_hist["days_to_pay"] = paid_hist.apply(lambda r: (r.paid_date - r.invoice_date).days, axis=1)
avg_collection_days = int(round(np.average(paid_hist.days_to_pay, weights=paid_hist.gross_gbp)))
stock_terms = {"S001": 30, "S002": 14, "S003": 30, "S004": 45, "S005": 14}
avg_purchase_days = int(round(sum(stock_split[k] * stock_terms[k] for k in stock_split)))

assumptions = [
    ("forecast_start", FC_START.isoformat(), "Week 1 = Tue 1 Dec to Mon 7 Dec 2026; 13 weeks in total"),
    ("opening_cash_gbp", OPENING_CASH, "Adjusted (reconciled) cash balance at 30 Nov 2026. Timing items are already inside it, so do not forecast them again"),
    ("minimum_cash_buffer_gbp", CASH_BUFFER, "About one month of payroll and rent. Weeks that close below this get a warning"),
    ("open_ar_rule", "due_date + customer average delay", "Average delay from paid invoice history (answer_key/customer_payment_behaviour.csv)"),
    ("overdue_ar_rule", "collect in week 2", "If the expected date is already past, assume collection after chasing, in week 2"),
    ("doubtful_ar_rule", "exclude 90+ days overdue", "Invoices more than 90 days overdue are not forecast (doubtful debt)"),
    ("open_ap_rule", "pay on due date", "Company policy: suppliers are paid on the due date"),
    ("ap_inbox_rule", "include approved inbox bills", "All inbox bills except the duplicate. PowerGrid at the corrected total 1,214.88. Kent Dairy due date from 14-day terms"),
    ("new_sales_net_by_month", "budget.csv Revenue", "Spread evenly over the days of each month"),
    ("new_sales_vat_uplift", 1.08, "40% packaging at 20% VAT, 60% food at 0% VAT"),
    ("new_sales_collection_days", avg_collection_days, "Weighted average days from invoice to payment in history"),
    ("new_purchases_pct_of_sales", 0.61, "Stock purchases = 61% of budget revenue (net), same as the budget"),
    ("new_purchases_vat_uplift", 1.054, "Packaging supplier is 27% of stock purchases at 20% VAT"),
    ("new_purchases_payment_days", avg_purchase_days, "Weighted average stock supplier payment terms"),
    ("recurring_payments", "recurring_payments.csv", "From first_month onwards, on day_of_month"),
    ("one_off_payments", "one_off_payments.csv", "Corporation tax and the approved van deposit"),
    ("vat_repayment_gbp", -vat_net if vat_net < 0 else 0.0, "Only if the Aug-Oct return is a repayment (it is payable, so 0)"),
    ("vat_repayment_date", "2026-12-21", "Only used if the return is a repayment"),
    ("vat_payment_date", "2026-12-07", "Deadline for the Aug-Oct return: 1 month and 7 days after the period end"),
    ("vat_payable_gbp", vat_net if vat_net > 0 else 0.0, "Aug-Oct return, computed from the ledgers (answer_key/vat_return_aug_oct_2026.json)"),
    ("next_vat_return", "2027-03-07", "Nov-Jan quarter is due after the forecast ends"),
    ("duplicate_dd_refund_gbp", money(abs(sw.amount_gbp)), "CloudBooks refunds the duplicate direct debit"),
    ("duplicate_dd_refund_date", "2026-12-10", "Assumed refund date"),
]
one_offs = pd.DataFrame([
    {"item": "Corporation tax, year to 31 Mar 2026", "date": "2027-01-01", "amount_gbp": -21400.00,
     "note": "Due 9 months and 1 day after the year end"},
    {"item": "Delivery van deposit (approved by the director)", "date": "2027-01-15", "amount_gbp": -15000.00,
     "note": "Planned purchase of a second delivery van"},
])
one_offs.to_csv(OUT / "one_off_payments.csv", index=False)
pd.DataFrame(assumptions, columns=["assumption", "value", "explanation"]).to_csv(OUT / "forecast_assumptions.csv", index=False)

flows = []  # date, category, amount

def add(d, cat, amt, ref=""):
    if FC_START <= d <= FC_END:
        flows.append({"date": d, "category": cat, "amount_gbp": money(amt), "reference": ref})

week2 = FC_START + timedelta(days=7)
for _, r in sales[sales.outstanding_gbp > 0].iterrows():
    if (AS_OF - r.due_date).days > 90:
        continue
    exp = r.due_date + timedelta(days=int(cust_delay.get(r.customer_id, 0)))
    if exp <= AS_OF:
        exp = week2
    add(exp, "AR collections - open invoices", r.outstanding_gbp, r.invoice_id)

for _, r in ap[ap.outstanding_gbp > 0].iterrows():
    add(r.due_date, "AP payments - open bills", -r.outstanding_gbp, r.bill_id)
for k in key_rows:
    if "possible_duplicate" in k["expected_flags"]:
        continue
    amt = 1214.88 if "vat_or_total_mismatch" in k["expected_flags"] else k["gross_gbp"]
    add(date.fromisoformat(k["due_date"]), "AP payments - inbox bills", -amt, k["supplier_invoice_ref"])

bud_df = pd.DataFrame(budget).set_index(["month", "account"]).budget_gbp
d = FC_START - timedelta(days=avg_collection_days + 31)
while d <= FC_END:
    m = d.strftime("%Y-%m")
    if d >= FC_START and (m, "Revenue") in bud_df.index:
        days_in_m = (date(d.year + (d.month == 12), d.month % 12 + 1, 1) - date(d.year, d.month, 1)).days
        daily_net = bud_df[(m, "Revenue")] / days_in_m
        add(d + timedelta(days=avg_collection_days), "AR collections - new sales", daily_net * 1.08)
        add(d + timedelta(days=avg_purchase_days), "AP payments - new purchases", -daily_net * 0.61 * 1.054)
    d += timedelta(days=1)

for _, r in recurring.iterrows():
    y, mth = map(int, r.first_month.split("-"))
    while date(y, mth, 1) <= FC_END:
        cat = "Payroll & taxes" if r.account in ("Wages", "Payroll taxes") else "Overheads"
        add(date(y, mth, int(r.day_of_month)), cat, r.amount_gbp, r["item"])
        y, mth = (y + 1, 1) if mth == 12 else (y, mth + 1)

if vat_net < 0:
    add(date(2026, 12, 21), "VAT", -vat_net, "VAT repayment Aug-Oct")
else:
    add(date(2026, 12, 7), "VAT", -vat_net, "VAT return Aug-Oct")
for _, r in one_offs.iterrows():
    add(date.fromisoformat(r.date), "Tax & one-off", r.amount_gbp, r["item"])
add(date(2026, 12, 10), "Other", abs(sw.amount_gbp), "Duplicate direct debit refund")

flows = pd.DataFrame(flows)
flows["week"] = flows.date.map(lambda x: (x - FC_START).days // 7 + 1)
flows.sort_values(["date", "category"]).to_csv(KEY / "cash_forecast_flows_expected.csv", index=False)
pivot = flows.pivot_table(index="week", columns="category", values="amount_gbp", aggfunc="sum", fill_value=0.0)
cols = ["AR collections - open invoices", "AR collections - new sales", "AP payments - open bills",
        "AP payments - inbox bills", "AP payments - new purchases", "Payroll & taxes", "Overheads", "VAT", "Tax & one-off", "Other"]
pivot = pivot.reindex(index=range(1, 14), columns=cols, fill_value=0.0).round(2)
pivot["net_cash_flow"] = pivot[cols].sum(axis=1).round(2)
pivot["closing_cash"] = (OPENING_CASH + pivot.net_cash_flow.cumsum()).round(2)
pivot["opening_cash"] = (pivot.closing_cash - pivot.net_cash_flow).round(2)
pivot["below_buffer"] = pivot.closing_cash < CASH_BUFFER
pivot.insert(0, "week_start", [(FC_START + timedelta(days=7 * (w - 1))).isoformat() for w in pivot.index])
pivot.insert(1, "week_end", [(FC_START + timedelta(days=7 * w - 1)).isoformat() for w in pivot.index])
pivot = pivot[["week_start", "week_end", "opening_cash"] + cols + ["net_cash_flow", "closing_cash", "below_buffer"]]
pivot.reset_index().to_csv(KEY / "cash_forecast_13_weeks_expected.csv", index=False)

# --------------------------------------------------------------------------
# 13. Management KPIs (expected values for the weekly report)
# --------------------------------------------------------------------------
def month_sum(df, col, m):
    return money(df[df.invoice_date.map(lambda x: x.strftime("%Y-%m")) == m][col].sum())

window = lambda x: date(2026, 9, 1) <= x <= AS_OF   # last 91 days
days_window = (AS_OF - date(2026, 9, 1)).days + 1
ar_out = money(sales.outstanding_gbp.sum())
ap_out = money(ap.outstanding_gbp.sum())
gross_sales_91 = money(sales[sales.invoice_date.map(window)].gross_gbp.sum())
gross_purch_91 = money(ap[ap.invoice_date.map(window)].gross_gbp.sum())
nov = bva[bva.month == "2026-11"].set_index("account")
rev_nov, rev_oct = month_sum(sales, "net_gbp", "2026-11"), month_sum(sales, "net_gbp", "2026-10")
cogs_nov = -nov.loc["Cost of sales - stock", "actual_gbp"]
opex_nov = -money(nov[(nov.index != "Revenue") & (nov.index != "Cost of sales - stock") & (nov.actual_gbp < 0)].actual_gbp.sum())
worst = nov[nov.variance_gbp < 0].sort_values("variance_gbp").head(3)
kpis = {
    "as_of_date": AS_OF.isoformat(),
    "revenue_nov_gbp": rev_nov,
    "revenue_growth_vs_oct_pct": round((rev_nov / rev_oct - 1) * 100, 1),
    "gross_profit_nov_gbp": money(rev_nov - cogs_nov),
    "gross_margin_nov_pct": round((rev_nov - cogs_nov) / rev_nov * 100, 1),
    "operating_expenses_nov_gbp": opex_nov,
    "operating_profit_nov_gbp": money(rev_nov - cogs_nov - opex_nov),
    "ar_outstanding_gbp": ar_out,
    "ar_overdue_gbp": money(open_ar[open_ar.days_overdue > 0].outstanding_gbp.sum()),
    "ar_90_plus_gbp": money(open_ar[open_ar.days_overdue > 90].outstanding_gbp.sum()),
    "customers_over_credit_limit": aging[aging.over_credit_limit].customer_name.tolist(),
    "dso_days": round(ar_out / gross_sales_91 * days_window, 1),
    "dso_method": "AR outstanding (gross) / gross sales 1 Sep - 30 Nov x 91 days",
    "ap_outstanding_gbp": ap_out,
    "dpo_days": round(ap_out / gross_purch_91 * days_window, 1),
    "dpo_method": "AP outstanding (gross) / gross supplier bills 1 Sep - 30 Nov x 91 days",
    "reconciled_cash_gbp": adj_cb,
    "bank_reconciling_items": len(recon_notes),
    "unidentified_receipts_gbp": 450.00,
    "forecast_min_closing_cash_gbp": money(pivot.closing_cash.min()),
    "forecast_min_week": int(pivot.closing_cash.idxmin()),
    "forecast_weeks_below_buffer": int(pivot.below_buffer.sum()),
    "ap_inbox_received": len(key_rows),
    "ap_inbox_flags": {f: sum(f in k["expected_flags"] for k in key_rows) for f in
                       ["needs_approval_over_5000", "possible_duplicate", "vat_or_total_mismatch",
                        "new_supplier_not_in_master_data", "due_date_missing_use_terms", "scanned_image_no_text_layer"]},
    "largest_unfavourable_variances_nov": [
        {"account": a, "variance_gbp": money(v)} for a, v in worst.variance_gbp.items()],
}
(KEY / "management_kpis_expected.json").write_text(json.dumps(kpis, indent=2))
print("forecast min", kpis["forecast_min_closing_cash_gbp"], "week", kpis["forecast_min_week"],
      "| DSO", kpis["dso_days"], "| DPO", kpis["dpo_days"])
