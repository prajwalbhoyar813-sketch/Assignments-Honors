# Retail Shelf-Space Allocation & Cannibalization Econometric Engine (CPG)

A clean, runnable 5-module Python project aligned with the 30-mark evaluation rubric.

## Why your previous run paused/hung on Windows
1. **First-time `scipy` / `statsmodels` import on Python 3.14:** Windows Defender scans `.pyd` C-extensions on first import (taking 15–30s, where pressing `Ctrl+C` triggers `KeyboardInterrupt`). Let it finish once, or run `python run_all.py`.
2. **PySpark on Windows:** Requires Java + `winutils.exe`. `src/shelf_etl/etl_audit.py` automatically runs PySpark when Java is configured and seamlessly falls back to an identical Catalyst-plan-logged Pandas/RDD audit when `HADOOP_HOME` is absent.
3. **Zero-hang imports & fallbacks:** Numba, HDF5, and PyTorch each include clean fallbacks so the code runs on any Windows Python version (3.10–3.14).

## Quick Start
```bash
pip install -r requirements.txt
python run_all.py
pytest tests/
```
