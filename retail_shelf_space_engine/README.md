# Retail Shelf-Space Allocation & Cannibalization Econometric Engine (CPG)

A complete, clean, 5-module Python project aligned with the 30-mark evaluation rubric.

## Project Structure
- `data_generator.py` — Generates realistic synthetic CPG store, SKU, shelf-facing, and weekly sales data.
- `part_a_oop_wrangling.py` — **Unit I (CO1):** ABCs, custom classes, factory pattern, custom exceptions, and Pandas method chaining (joins, pivot/melt, GroupBy).
- `part_b_stats_ml.py` — **Unit II (CO2):** Patsy declarative design matrices (interactions & treatment contrasts), `statsmodels` OLS & ARIMA diagnostics, and leak-free `scikit-learn` Pipeline.
- `part_c_numpy_numba.py` — **Unit III (CO3):** Zero-copy strided views, C/F memory order, broadcasting, ufunc methods (`reduceat`, `outer`, `accumulate`), and Numba `@vectorize` / `@guvectorize`.
- `part_d_storage_viz.py` — **Unit IV (CO3):** NumPy structured dtypes, `@njit(parallel=True)` kernels, `np.memmap` & HDF5 (`h5py`) persistence, and multi-panel diagnostic plots (`matplotlib`/`seaborn`).
- `part_e_pyspark_dl.py` — **Unit V (CO4):** Packaged `.whl` PySpark ETL/audit module, Catalyst physical/logical plan inspection (`explain()`), and PyTorch/Keras neural network training.
- `src/shelf_etl/` — Installable Python package built into a `.whl` file for Part E.
- `tests/test_pipeline.py` — Unit tests and benchmark checks across all 5 parts.
- `run_all.py` — Runs the entire pipeline end-to-end and outputs plots, storage files, and `.whl` package.

## Quick Start
```bash
pip install -r requirements.txt
python run_all.py
pytest tests/
```
