"""End-to-end offline pipeline rebuild script (stops at first error)."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_step(label: str, script_rel: str) -> None:
    script_path = PROJECT_ROOT / script_rel
    print(f"\n=== [{label}] Running {script_rel} ===", flush=True)
    t0 = time.perf_counter()
    proc = subprocess.run([sys.executable, str(script_path)], cwd=PROJECT_ROOT)
    dt = time.perf_counter() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"Step '{label}' failed with exit code {proc.returncode}")
    print(f"=== [{label}] Completed in {dt:.2f}s ===", flush=True)


def main() -> int:
    t_start = time.perf_counter()
    steps = [
        ("1. Verify raw manifest & data integrity", "scripts/verify_data.py"),
        ("2. Build processed node_sessions.parquet", "ml/data_processing/build_node_sessions.py"),
        ("3. Run EDA & generate plots", "ml/eda/run_eda.py"),
        ("4. Evaluate models & save final artefact", "ml/training/train.py"),
        ("5. Export OpenAPI schema", "scripts/export_openapi.py"),
    ]
    for label, rel in steps:
        run_step(label, rel)
    total = time.perf_counter() - t_start
    print(f"\nFull pipeline rebuild succeeded in {total:.2f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
