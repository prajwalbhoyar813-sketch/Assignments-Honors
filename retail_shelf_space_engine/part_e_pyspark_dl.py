import os
import subprocess
import sys
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset


def build_wheel_package(project_root: str = ".") -> str:
    """Builds the shelf_etl .whl package into dist/ directory."""
    dist_dir = os.path.join(project_root, "dist")
    os.makedirs(dist_dir, exist_ok=True)
    subprocess.run(
        [sys.executable, "setup.py", "bdist_wheel", "--dist-dir", dist_dir],
        cwd=project_root,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wheels = [f for f in os.listdir(dist_dir) if f.endswith(".whl")]
    if not wheels:
        raise RuntimeError("Failed to build .whl package")
    whl_path = os.path.join(dist_dir, wheels[0])

    if whl_path not in sys.path:
        sys.path.insert(0, whl_path)
    return whl_path


class ShelfDemandNet(nn.Module):
    """Simple Feedforward Neural Network predicting optimal revenue per facing."""

    def __init__(self, in_features: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
        )

    def forward(self, x):
        return self.net(x)


def run_pyspark_and_dl(joined_csv_path: str, project_root: str = ".") -> dict:
    """
    1. Builds & imports the packaged .whl PySpark ETL/audit module.
    2. Runs Spark RDD/DataFrame audit & inspects Catalyst query plan.
    3. Trains a PyTorch neural network on the Spark-aggregated feature table.
    """
    whl_path = build_wheel_package(project_root)

    from shelf_etl import run_spark_etl_and_audit
    spark_out = run_spark_etl_and_audit(joined_csv_path)
    pdf = spark_out["features_df"]

    feature_cols = ["avg_facings", "avg_comp_facings", "avg_price", "promo_rate"]
    X = pdf[feature_cols].values.astype(np.float32)
    y = pdf["mean_rev_per_facing"].values.astype(np.float32).reshape(-1, 1)

    X_mean, X_std = X.mean(axis=0), X.std(axis=0) + 1e-6
    X_norm = (X - X_mean) / X_std

    dataset = TensorDataset(torch.tensor(X_norm), torch.tensor(y))
    loader = DataLoader(dataset, batch_size=16, shuffle=True)

    torch.manual_seed(42)
    model = ShelfDemandNet(in_features=X.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.02)
    criterion = nn.MSELoss()

    final_loss = 0.0
    for _epoch in range(40):
        epoch_loss = 0.0
        for bx, by in loader:
            optimizer.zero_grad()
            pred = model(bx)
            loss = criterion(pred, by)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * len(bx)
        final_loss = epoch_loss / len(dataset)

    return {
        "wheel_path": whl_path,
        "invalid_records_audited": spark_out["invalid_record_count"],
        "catalyst_plan_snippet": spark_out["catalyst_plan"][:350],
        "dl_final_mse": float(final_loss),
    }
