"""Independent checks: every answer key must agree with the raw data."""
import json
import sys
import pandas as pd

D, K = "data/", "answer_key/"
s = pd.read_csv(D + "sales_invoices.csv", parse_dates=["invoice_date", "due_date", "paid_date"])
ap = pd.read_csv(D + "supplier_invoices.csv", parse_dates=["invoice_date", "due_date", "paid_date"])
cb = pd.read_csv(D + "cash_book_2026_11.csv")
bk = pd.read_csv(D + "bank_statement_2026_11.csv")
cust = pd.read_csv(D + "customers.csv")
co = json.load(open(D + "company.json"))
ok = []

def check(name, cond):
    ok.append(cond)
    print(("PASS " if cond else "FAIL ") + name)

check("sales: unique invoice ids", s.invoice_id.is_unique)
check("sales: net + vat = gross", ((s.net_gbp + s.vat_gbp - s.gross_gbp).abs() < 0.01).all())
check("sales: outstanding = gross - paid", ((s.gross_gbp - s.amount_paid_gbp - s.outstanding_gbp).abs() < 0.01).all())
check("sales: no payment before invoice date", (s.paid_date.isna() | (s.paid_date >= s.invoice_date)).all())
check("sales: every customer exists", s.customer_id.isin(cust.customer_id).all())
check("ap: net + vat = gross", ((ap.net_gbp + ap.vat_gbp - ap.gross_gbp).abs() < 0.01).all())
check("bank: running balance correct",
      ((co["opening_bank_balance_2026_11_01"] + bk.amount_gbp.cumsum() - bk.balance_gbp).abs() < 0.01).all())

rec = json.load(open(K + "bank_reconciliation_summary.json"))
items = pd.read_csv(K + "bank_reconciliation_items.csv")
cb_close = round(co["opening_bank_balance_2026_11_01"] + cb.amount_gbp.sum(), 2)
bk_close = round(bk.balance_gbp.iloc[-1], 2)
adj_b = round(bk_close + items[items.adjust == "bank"].adjustment_gbp.sum(), 2)
adj_c = round(cb_close + items[items.adjust == "cash book"].adjustment_gbp.sum(), 2)
check("bank rec: closing balances match key", cb_close == rec["cash_book_closing_balance"] and bk_close == rec["bank_closing_balance"])
check("bank rec: difference after adjustments is 0.00", abs(adj_b - adj_c) < 0.01)
m = pd.read_csv(K + "bank_matching_expected.csv")
check("bank rec: every bank line has an expected match", len(m) == len(bk) and m.expected_match_type.notna().all())

as_of = pd.Timestamp(co["as_of_date"])
o = s[s.outstanding_gbp > 0].copy()
o["d"] = (as_of - o.due_date).dt.days
aging = pd.read_csv(K + "ar_aging_2026_11_30.csv")
check("AR: aging total = open invoices", abs(aging.total_gbp.sum() - o.outstanding_gbp.sum()) < 0.01)
check("AR: 90+ bucket", abs(aging["90+"].sum() - o[o.d > 90].outstanding_gbp.sum()) < 0.01)
check("AR: 61-90 bucket is not empty", aging["61-90"].sum() > 0)

bva = pd.read_csv(K + "budget_vs_actual_sep_nov.csv")
bud = pd.read_csv(D + "budget.csv")
check("BvA: no budget line lost", len(bud[bud.month.isin(["2026-09", "2026-10", "2026-11"])]) <= len(bva))
gl = pd.read_csv(D + "general_ledger_sep_nov.csv")
check("BvA: actuals = general ledger total", abs(gl.amount_gbp.sum() - bva.actual_gbp.sum()) < 0.01)

fc = pd.read_csv(K + "cash_forecast_13_weeks_expected.csv")
flows = pd.read_csv(K + "cash_forecast_flows_expected.csv")
check("forecast: opening = reconciled cash", abs(fc.opening_cash.iloc[0] - rec["adjusted_cash_book_balance"]) < 0.01)
check("forecast: closing = opening + all flows", abs(fc.closing_cash.iloc[-1] - (fc.opening_cash.iloc[0] + flows.amount_gbp.sum())) < 0.05)
check("forecast: 13 weeks", len(fc) == 13)
check("forecast: timing items not counted twice", not flows.reference.isin(["HMRC-PAYE-OCT"]).any())

vat = json.load(open(K + "vat_return_aug_oct_2026.json"))
q = lambda d: (d >= "2026-08-01") & (d <= "2026-10-31")
v = round(s[q(s.invoice_date)].vat_gbp.sum() - ap[q(ap.invoice_date)].vat_gbp.sum(), 2)
check("VAT: return matches ledgers", abs(v - vat["net_vat_gbp"]) < 0.01)

inbox = pd.read_csv(K + "ap_inbox_expected.csv")
mism = inbox[inbox.expected_flags.str.contains("vat_or_total_mismatch")]
check("AP inbox: mismatch invoice really does not add up", ((mism.net_gbp + mism.vat_gbp - mism.gross_gbp).abs() > 0.01).all())
ok_rows = inbox[~inbox.expected_flags.str.contains("vat_or_total_mismatch")]
check("AP inbox: other invoices add up", ((ok_rows.net_gbp + ok_rows.vat_gbp - ok_rows.gross_gbp).abs() < 0.01).all())
dup = inbox[inbox.expected_flags.str.contains("possible_duplicate")]
check("AP inbox: duplicate exists in the AP ledger", dup.supplier_invoice_ref.isin(ap.supplier_invoice_ref).all())
sup = pd.read_csv(D + "suppliers.csv")
new = inbox[inbox.expected_flags.str.contains("new_supplier")]
check("AP inbox: new supplier is not in master data", (~new.supplier_name.isin(sup.supplier_name)).all())

amt = cb.set_index("entry_id").amount_gbp
mm = m[m.expected_match_type.isin(["reference_or_amount", "name_and_amount_only", "one_to_many"])]
diff = mm.apply(lambda r: round(sum(amt[e] for e in r.expected_cash_book_entries.split(";")) - r.amount_gbp, 2), axis=1)
check("bank matching: matched lines have equal amounts", (diff.abs() < 0.01).all())

k = json.load(open(K + "management_kpis_expected.json"))
check("KPI: AR outstanding = sales ledger", abs(k["ar_outstanding_gbp"] - s.outstanding_gbp.sum()) < 0.01)
check("KPI: AP outstanding = AP ledger", abs(k["ap_outstanding_gbp"] - ap.outstanding_gbp.sum()) < 0.01)
check("KPI: forecast minimum = forecast table", abs(k["forecast_min_closing_cash_gbp"] - fc.closing_cash.min()) < 0.01)
check("KPI: reconciled cash = bank rec", abs(k["reconciled_cash_gbp"] - rec["adjusted_cash_book_balance"]) < 0.01)

print(f"\n{sum(ok)}/{len(ok)} checks passed")
sys.exit(0 if all(ok) else 1)
