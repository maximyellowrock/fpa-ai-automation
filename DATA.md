# Data for the FP&A AI Automation project

All data is **synthetic**. It is created by `generate_data.py` with a fixed random seed, so the same files come out every time. `validate_data.py` checks that every answer key agrees with the raw data (29 checks).

## The company

**Thameside Catering Supplies Ltd** is a fictional wholesaler in London. It sells food ingredients and packaging to cafes and restaurants.

| Setting | Value |
|---|---|
| As-of date for all reports | Monday 30 November 2026 |
| Bank reconciliation month | November 2026 |
| Opening bank balance (1 Nov 2026) | £52,800.00 |
| Monthly revenue | about £75,000 (net) |
| Gross margin | about 38% |
| AP approval rule | supplier invoices over £5,000 need approval |
| Minimum cash buffer | £25,000 |
| VAT | 20% on packaging and most services, 0% on most food |

## Files in `data/`

| File | What it is | Module |
|---|---|---|
| `company.json` | company settings | all |
| `customers.csv` | 15 customers, payment terms, credit limits | AR |
| `sales_invoices.csv` | 136 sales invoices (Jul–Nov) with payments | AR, forecast |
| `suppliers.csv` | 11 suppliers and expense categories | AP |
| `supplier_invoices.csv` | 62 supplier bills (AP ledger) with payments | AP, forecast |
| `ap_inbox/*.pdf` | 6 new supplier invoices, not in the ledger yet (one is a scanned image) | AP |
| `cash_book_2026_11.csv` | the company's own record of money in and out in November | bank rec |
| `bank_statement_2026_11.csv` | the bank statement for November (UK date format) | bank rec |
| `bank_statement_2026_12_first_days.csv` | first 3 days of December, to confirm the timing differences | bank rec |
| `general_ledger_sep_nov.csv` | every accounting entry Sep–Nov, the source of actuals | BvA |
| `budget.csv` | monthly budget by account, Sep 2026 – Feb 2027 | BvA, forecast |
| `chart_of_accounts.csv` | account codes and groups | BvA |
| `recurring_payments.csv` | payroll, PAYE, rent, software, overheads (with first month) | forecast |
| `one_off_payments.csv` | corporation tax and an approved van deposit | forecast |
| `forecast_assumptions.csv` | every rule and number the cash forecast uses | forecast |

## Files in `answer_key/`

| File | Checks |
|---|---|
| `ar_aging_2026_11_30.csv` | AR aging by customer (Not due, 1–30, 31–60, 61–90, 90+) and credit limit breaches |
| `ar_open_invoices_2026_11_30.csv` | every open invoice with days overdue |
| `customer_payment_behaviour.csv` | average days each customer pays after the due date |
| `ap_inbox_expected.csv` | fields the AI should read from each PDF, and the control flag it should raise |
| `bank_matching_expected.csv` | for every bank line: the matching cash book entries and the match type |
| `bank_reconciliation_items.csv` | the 7 reconciling items and how to treat each one |
| `bank_reconciliation_summary.json` | balances before and after reconciliation (difference must be £0.00) |
| `budget_vs_actual_sep_nov.csv` | budget, actual, variance and favourable/unfavourable by account and month |
| `vat_return_aug_oct_2026.json` | VAT return computed from the ledgers |
| `cash_forecast_flows_expected.csv` | every forecast cash flow, with date and week |
| `cash_forecast_13_weeks_expected.csv` | weekly opening, inflows, outflows and closing cash |
| `management_kpis_expected.json` | KPIs for the weekly management report |

## Methods

- **AR aging buckets:** days overdue = 30 Nov 2026 − due date. Not due (≤0), 1–30, 31–60, 61–90, 90+.
- **DSO:** AR outstanding (gross) ÷ gross sales 1 Sep–30 Nov × 91 days.
- **DPO:** AP outstanding (gross) ÷ gross supplier bills 1 Sep–30 Nov × 91 days.
- **Budget vs Actual:** outer join of budget and actuals, so budget lines with no spend and spend with no budget are both kept. Income is positive and costs are negative, so a positive variance is always favourable.
- **Cash forecast:** starts from the reconciled cash balance at 30 Nov. Items in transit are already inside that balance, so they are not forecast again. All other rules are in `forecast_assumptions.csv`.
- **Simplification:** stock purchases are treated as cost of sales in the month of the bill (no stock movements).

## Recreate and check the data

```bash
pip install -r requirements.txt
python3 generate_data.py
python3 validate_data.py
```
