import os
import sys
import time
import numpy as np
import pytest

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from data_generator import generate_cpg_dataset
from part_a_oop_wrangling import DataLoaderFactory, ShelfDataError, ShelfWrangler
from part_b_stats_ml import run_econometric_and_ml_models
from part_c_numpy_numba import run_vectorized_engine
from part_d_storage_viz import parallel_shelf_profit_sim, run_storage_and_visualization
from part_e_pyspark_dl import run_pyspark_and_dl


@pytest.fixture(scope="module")
def sample_data(tmp_path_factory):
    out_dir = str(tmp_path_factory.mktemp("cpg_data"))
    sku_p, store_p, sales_p = generate_cpg_dataset(out_dir)
    wrangler = ShelfWrangler(sku_p, store_p, sales_p)
    merged_df = wrangler.build_analytical_table()
    return merged_df, out_dir


def test_part_a_custom_exception():
    with pytest.raises(ShelfDataError):
        DataLoaderFactory.get_loader("non_existent_file.csv")


def test_part_b_econometrics(sample_data):
    merged_df, _ = sample_data
    res = run_econometric_and_ml_models(merged_df)
    assert res["cannibalization_coef"] < 0
    assert res["ml_test_r2"] > 0.75


def test_part_c_vectorization(sample_data):
    merged_df, _ = sample_data
    res = run_vectorized_engine(merged_df)
    assert res["zero_copy_verified"] is True


def test_part_d_storage_and_benchmark(sample_data):
    merged_df, out_dir = sample_data
    res = run_storage_and_visualization(merged_df, out_dir)
    assert res["mean_sim_profit"] > 0

    f = merged_df["shelf_facings"].values.astype(np.float64)
    cf = merged_df["competitor_facings"].values.astype(np.float64)
    p = merged_df["price"].values.astype(np.float64)
    c = merged_df["unit_cost"].values.astype(np.float64)

    _ = parallel_shelf_profit_sim(f, cf, p, c)
    t0 = time.perf_counter()
    _ = parallel_shelf_profit_sim(f, cf, p, c)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.5


def test_part_e_wheel_and_dl(sample_data, tmp_path):
    merged_df, out_dir = sample_data
    joined_csv = f"{out_dir}/joined_test.csv"
    merged_df.to_csv(joined_csv, index=False)
    res = run_pyspark_and_dl(joined_csv, PROJECT_DIR)
    assert res["invalid_records_audited"] == 0
    assert res["dl_final_mse"] >= 0
