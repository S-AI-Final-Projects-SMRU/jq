#!/usr/bin/env python3
"""R07-T002 evidence check.

Run from the repo root:  python3 work/R07-T002/check.py

Runs the reusable check in tools/course_checks/r07-t002.py and saves its
evidence (results.json, both generated files) here in work/R07-T002/.
The exit code is passed through, so a failed assertion fails this check.
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

result = subprocess.run(
    [sys.executable, str(REPO / "tools/course_checks/r07-t002.py"), "--out", str(HERE)]
)
sys.exit(result.returncode)
