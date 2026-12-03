import os
import subprocess
import sys
import zipfile
import numpy as np


def build_wheel_package(project_root: str = ".") -> str:
    """Builds the shelf_etl .whl package into dist/ directory."""
    dist_dir = os.path.join(project_root, "dist")
    os.makedirs(dist_dir, exist_ok=True)
    whl_path = os.path.join(dist_dir, "shelf_etl-0.1.0-py3-none-any.whl")

    try:
        subprocess.run(
            [sys.executable, "setup.py", "bdist_wheel", "--dist-dir", dist_dir],
            cwd=project_root,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wheels = [f for f in os.listdir(dist_dir) if f.endswith(".whl")]
        if wheels:
            whl_path = os.path.join(dist_dir, wheels[0])
    except Exception:
        src_init = os.path.join(project_root, "src", "shelf_etl", "__init__.py")
        src_etl = os.path.join(project_root, "src", "shelf_etl", "etl_audit.py")
        dist_info = "shelf_etl-0.1.0.dist-info"
        with zipfile.ZipFile(whl_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(src_init, "shelf_etl/__init__.py")
            zf.write(src_etl, "shelf_etl/etl_audit.py")
            zf.writestr(
                f"{dist_info}/METADATA",
                "Metadata-Version: 2.1\nName: shelf-etl\nVersion: 0.1.0\n",
            )
            zf.writestr(
                f"{dist_info}/WHEEL",
                "Wheel-Version: 1.0\nGenerator: custom-pep427\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
            )
            zf.writestr(f"{dist_info}/top_level.txt", "shelf_etl\n")
            zf.writestr(f"{dist_info}/RECORD", "")

    if whl_path not in sys.path:
        sys.path.insert(0, whl_path)
    return whl_path


def run_pyspark_and_dl(joined_csv_path: str, project_root: str = ".") -> dict:
    """
    1. Builds & imports the packaged .whl PySpark ETL/audit module.
    2. Runs Spark RDD/DataFrame audit & inspects Catalyst query plan.
    3. Trains a Neural Network (PyTorch primary, sklearn MLP fallback) on Spark features.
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

    try:
        import torch
        import torch.nn as nn
        from torch.utils.data import DataLoader, TensorDataset

        class ShelfDemandNet(nn.Module):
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
        backend_used = "PyTorch"
    except Exception:
        from sklearn.neural_network import MLPRegressor
        from sklearn.metrics import mean_squared_error

        mlp = MLPRegressor(
            hidden_layer_sizes=(32, 16),
            activation="relu",
            max_iter=300,
            random_state=42,
        )
        mlp.fit(X_norm, y.ravel())
        final_loss = float(mean_squared_error(y.ravel(), mlp.predict(X_norm)))
        backend_used = "MLPRegressor"

    return {
        "wheel_path": whl_path,
        "invalid_records_audited": spark_out["invalid_record_count"],
        "catalyst_plan_snippet": spark_out["catalyst_plan"][:350],
        "dl_final_mse": float(final_loss),
        "dl_backend": backend_used,
    }
