import os
import sys

# Ensure current script directory is on sys.path regardless of working directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from data_generator import generate_cpg_dataset
from part_a_oop_wrangling import ShelfWrangler
from part_b_stats_ml import run_econometric_and_ml_models
from part_c_numpy_numba import run_vectorized_engine
from part_d_storage_viz import run_storage_and_visualization
from part_e_pyspark_dl import run_pyspark_and_dl

def main():
    out_dir = os.path.join(SCRIPT_DIR, "output")
    print("=== Step 0: Generating Synthetic CPG Dataset ===")
    sku_path, store_path, sales_path = generate_cpg_dataset(out_dir)

    print("\n=== Part A: OOP Ingestion & Pandas Chaining ===")
    wrangler = ShelfWrangler(sku_path, store_path, sales_path)
    merged_df = wrangler.build_analytical_table()
    summaries = wrangler.summarize_and_reshape(merged_df)
    joined_csv = os.path.join(out_dir, "joined_shelf_panel.csv")
    merged_df.to_csv(joined_csv, index=False)
    print(f"Merged rows: {len(merged_df)}, Top Category Summary rows: {len(summaries['category_summary'])}")

    print("\n=== Part B: Patsy, Statsmodels OLS/ARIMA & Sklearn Pipeline ===")
    stats_res = run_econometric_and_ml_models(merged_df)
    print(f"OLS R2: {stats_res['ols_r2']:.3f} | Cannibalization Coef: {stats_res['cannibalization_coef']:.3f}")
    print(f"Durbin-Watson: {stats_res['durbin_watson']:.3f} | ARIMA AIC: {stats_res['arima_aic']:.2f}")
    print(f"Sklearn Pipeline Test R2: {stats_res['ml_test_r2']:.3f} | RMSE: {stats_res['ml_test_rmse']:.2f}")

    print("\n=== Part C: NumPy Strides, ufuncs & Numba Vectorization ===")
    vec_res = run_vectorized_engine(merged_df)
    print(f"Zero-copy rolling view verified: {vec_res['zero_copy_verified']}")
    print(f"Mean Numba Utility: {vec_res['mean_numba_utility']:.3f} | Cross-Cannibalization: {vec_res['mean_cross_cannibalization']:.3f}")

    print("\n=== Part D: Structured Arrays, @njit, Memmap/HDF5 & Plots ===")
    storage_res = run_storage_and_visualization(merged_df, out_dir)
    print(f"Saved Memmap: {storage_res['memmap_path']} | HDF5: {storage_res['h5_path']}")
    print(f"Saved Diagnostic Dashboard: {storage_res['plot_path']}")

    print("\n=== Part E: Packaged .whl PySpark ETL & Deep Learning NN ===")
    dl_res = run_pyspark_and_dl(joined_csv, SCRIPT_DIR)
    print(f"Built Wheel: {dl_res['wheel_path']} | Audited Invalid Rows: {dl_res['invalid_records_audited']}")
    print(f"Catalyst Plan Preview: {dl_res['catalyst_plan_snippet'].splitlines()[1]}")
    print(f"Neural Net ({dl_res['dl_backend']}) Final Training MSE: {dl_res['dl_final_mse']:.3f}")


if __name__ == "__main__":
    main()
