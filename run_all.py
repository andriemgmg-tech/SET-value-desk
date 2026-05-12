"""
run_all.py — Run the full ASW event study pipeline in order.
Usage: python run_all.py
"""

import subprocess
import sys
import os

scripts = [
    "step1_load_data.py",
    "step2_signal.py",
    "step3_event_study.py",
    "step4_summary.py",
    "step5_report.py",
]

base = os.path.dirname(os.path.abspath(__file__))

for script in scripts:
    path = os.path.join(base, script)
    print(f"\n{'='*60}")
    print(f"Running {script} ...")
    print("="*60)
    result = subprocess.run([sys.executable, path], cwd=base)
    if result.returncode != 0:
        print(f"\nERROR: {script} failed with exit code {result.returncode}. Stopping.")
        sys.exit(result.returncode)

print("\n" + "="*60)
print("Pipeline complete. Check the output/ folder for results.")
print("="*60)
