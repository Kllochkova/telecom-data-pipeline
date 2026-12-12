from pathlib import Path
import subprocess
import sys


SRC = Path(__file__).resolve().parent

scripts = [
    "generate_infrastructure.py",
    "generate_kpi.py",
    "generate_events.py",
    "split_daily.py",
    "inject_errors.py"
]

for script in scripts:

    print("\n" + "=" * 60)
    print(f"Running: {script}")
    print("=" * 60)

    subprocess.run(
        [sys.executable, str(SRC / script)],
        check=True
    )

print("\nAll datasets generated successfully.")