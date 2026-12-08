"""
Runs all Python modules in the right order and their tests.

    python3 python/run_all.py

Order matters: the cash forecast uses the bank rec result,
and the management KPIs use the results of every module.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    "bank_reconciliation.py", "cash_forecast.py", "budget_vs_actual.py", "management_kpis.py",
    "test_bank_reconciliation.py", "test_cash_forecast.py", "test_budget_vs_actual.py",
    "test_management_kpis.py",
]

for step in STEPS:
    result = subprocess.run([sys.executable, str(HERE / step)], capture_output=True, text=True)
    status = "OK  " if result.returncode == 0 else "FAIL"
    last = (result.stdout.strip().splitlines() or [""])[-1]
    print(f"{status} {step:<32} {last if step.startswith('test_') else ''}")
    if result.returncode != 0:
        print(result.stdout[-2000:], result.stderr[-2000:])
        sys.exit(1)

print("\nAll modules ran and all tests passed. Report data: output/management_kpis.json")
