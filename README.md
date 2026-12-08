# FP&A AI Automation

Month-end finance work for a small UK wholesaler, automated with **n8n**, **Python** and **Gemini**.

The project covers six jobs that a finance team does every month: chasing customers, checking supplier invoices, bank reconciliation, cash forecasting, budget vs actual and the management report. Every number is checked against an answer key.

![n8n](https://img.shields.io/badge/n8n-workflows-EA4B71)
![Python](https://img.shields.io/badge/Python-pandas-3776AB)
![Gemini](https://img.shields.io/badge/Gemini-AI-4285F4)
![Google Sheets](https://img.shields.io/badge/Google%20Sheets-data-34A853)
![Tests](https://img.shields.io/badge/tests-46%2F46%20passed-brightgreen)

---

## The company

**Thameside Catering Supplies Ltd** is a fictional food and packaging wholesaler in London. It sells to cafes and restaurants on credit. All reports are as of **30 November 2026**.

All data is **synthetic**. I created it with AI help in `generate_data.py` (fixed seed), and `validate_data.py` checks it with 29 checks. See [DATA.md](DATA.md) for every file and method.

---

## How it works

```mermaid
flowchart LR
    S[(Google Sheets)] --> M1[1. AR aging & reminders<br/>n8n]
    D[(Google Drive<br/>PDF invoices)] --> M2[2. AP invoice checks<br/>n8n + Gemini]
    M2 --> AP[ap_review.csv]
    B[(Bank statement<br/>cash book)] --> M3[3. Bank reconciliation<br/>Python]
    M3 --> M4[4. 13-week cash forecast<br/>Python]
    AP --> M4
    G[(General ledger<br/>budget)] --> M5[5. Budget vs Actual<br/>Python]
    M3 & M4 & M5 --> K[management_kpis.json]
    K --> M6[6. Management report<br/>n8n + Gemini + Gmail]
    M1 --> E1[Reminder emails<br/>Telegram alert]
    M2 --> E2[Telegram alerts]
```

**One rule for the whole project:** Python calculates the numbers and tests them. AI only reads documents and writes text. It never calculates.

---

## The six modules

### 1. AR aging and payment reminders (n8n)

Reads customers and invoices from Google Sheets, builds the aging table (Not due, 1–30, 31–60, 61–90, 90+ days) and sends one reminder per customer.

- Reminder tone depends on days overdue: friendly, firm or final
- 7-day cooldown, so a customer does not get the same reminder twice in a week
- Every email is logged in a `reminder_log` sheet
- One Telegram alert lists customers over their credit limit
- **Test mode** is on by default: all emails go to a test address. If the setting is missing or unclear, the workflow stays in test mode.

![AR workflow](screenshots/01_ar_workflow.png)

| AR aging sheet | Reminder email |
|---|---|
| ![](screenshots/01_ar_aging_sheet.png) | ![](screenshots/01_ar_reminder_email.png) |

| Reminder log | Credit alert |
|---|---|
| ![](screenshots/01_ar_reminder_log.png) | ![](screenshots/01_ar_credit_alert.png) |

### 2. AP invoice processing (n8n + Gemini)

Takes new supplier invoices (PDF) from a Google Drive folder. Gemini reads each invoice, then a Code node checks it:

| Check | Example in the data |
|---|---|
| Net + VAT = total | PowerGrid bill does not add up |
| Duplicate invoice number | MedFoods invoice is already in the ledger |
| Supplier not in master data | QuickFix is a new supplier |
| Over the £5,000 approval limit | GreenPack needs approval |
| Missing due date | Kent Dairy: due date calculated from payment terms |
| Scanned image, no text layer | TVFM invoice is still read correctly |

Results go to an `ap_review` sheet. Invoices that need action are sent to Telegram. The sheet uses **append or update** on the file name, so running the workflow twice does not create duplicate rows.

![AP workflow](screenshots/02_ap_workflow.png)

| What Gemini reads from a PDF | AP review sheet | Telegram alerts |
|---|---|---|
| ![](screenshots/02_ap_ai_output.png) | ![](screenshots/02_ap_review_sheet.png) | ![](screenshots/02_ap_telegram_alerts.png) |

### 3. Bank reconciliation (Python)

Matches 49 bank lines to the cash book in four passes: reference and amount, amount and name and date (±3 days), one-to-many payments, and transposition errors (the difference divides by 9).

Then it classifies what is left: bank charges, interest, a duplicate direct debit, an unidentified receipt, deposits in transit and unpresented payments. Timing items are confirmed with the first days of the December statement.

**Result:** reconciled cash **£63,617.78**, difference **£0.00**.

### 4. 13-week cash forecast (Python)

Starts from the reconciled cash. Adds customer receipts using each customer's real payment delay, supplier payments from the AP ledger and the new AP invoices, payroll, rent, VAT and one-off payments.

**Result:** cash falls to **£16,760.85** in the week of 19 January 2027. Weeks 7 and 8 are below the £25,000 buffer.

### 5. Budget vs Actual (Python)

Compares the general ledger with the budget for September to November. It uses an outer join, so a budget line with no spend and spend with no budget are both kept. Income is positive and costs are negative, so a positive variance is always favourable.

**Result:** November operating profit **£3,890.51** against a budget of **£4,717.60**. The largest overspend is Marketing (−£357.32).

### 6. Management report (Python + n8n + Gemini + Gmail)

`management_kpis.py` collects the results of all modules into one JSON file. An n8n workflow reads the file, Gemini writes five bullet points using only those numbers, and Gmail sends the report every Monday at 09:00 (London time).

| Workflow | Email |
|---|---|
| ![](screenshots/06_management_workflow.png) | ![](screenshots/06_management_report_email.png) |

---

## Results checked against the answer key

| Module | Checks |
|---|---|
| Data | 29 / 29 |
| AR aging (n8n) | 15 / 15 customers |
| AP invoices (n8n + Gemini) | 6 / 6 invoices |
| Bank reconciliation | 9 / 9 |
| Cash forecast | 9 / 9 |
| Budget vs Actual | 12 / 12 |
| Management KPIs | 16 / 16 |

---

## Run it

**Python modules**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 python/run_all.py
```

`run_all.py` runs the four modules in the right order and then all tests.

**n8n workflows**

1. Import the JSON files from `n8n/` into n8n.
2. Import the CSV files from `data/` into a Google Sheet (one tab per file) and upload `data/ap_inbox/` to a Google Drive folder.
3. Add your own credentials: Google Sheets, Google Drive, Gmail, Gemini and Telegram.
4. For Module 6, n8n must see the `output/` folder. With Docker, mount it read-only:

```bash
docker run -d --name n8n -p 5678:5678 \
  -e GENERIC_TIMEZONE=Europe/London -e TZ=Europe/London \
  -v n8n_data:/home/node/.n8n \
  -v ~/projects/fpa-ai-automation/output:/home/node/.n8n-files/fpa_output:ro \
  docker.n8n.io/n8nio/n8n
```

---

## Project structure

```
fpa-ai-automation/
├── data/            synthetic company data and 6 PDF invoices
├── answer_key/      expected results for every module
├── python/          modules 3–6 and their tests
├── n8n/             workflows for modules 1, 2 and 6, and Code node scripts
├── output/          results from the Python modules
├── screenshots/
├── generate_data.py
├── validate_data.py
└── DATA.md
```

---

## What I learned

- **A £0.00 difference does not prove the reconciliation is right.** My first version showed £0.00, but 9 of the 49 bank lines were matched to the wrong entries because bank names were cut short. I only found it by checking every match against the answer key.
- **Run a workflow twice before you trust it.** The AP sheet used "append", so a second run added the same 6 invoices again. The cash forecast was then wrong by £10,957.68. I changed the node to "append or update" and added a duplicate check in Python.
- **Keep AI away from the numbers.** Gemini reads PDFs and writes the commentary. All calculations are in Python and tested.
- **Make safety settings fail-safe.** Test mode is on unless the setting clearly says `false`.

---

## Notes

- The data is synthetic and was generated with AI help. The company, customers and suppliers are not real.
- The workflows run on a local n8n in Docker on Linux (Kubuntu).
- The Python modules are run by hand with `run_all.py`. A REST API and scheduled runs are planned as a separate project.

---

## Author

**Maxim Irinov**, data analyst with an economics and accounting background.

GitHub: [maximyellowrock](https://github.com/maximyellowrock)
