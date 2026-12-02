import os
import numpy as np
import pandas as pd


def generate_cpg_dataset(output_dir: str = "output", seed: int = 42):
    """Generates realistic synthetic CPG retail shelf-space and sales tables."""
    os.makedirs(output_dir, exist_ok=True)
    rng = np.random.default_rng(seed)

    # 1. Product Master Table (12 SKUs across 3 categories)
    skus = []
    categories = ["Beverages", "Snacks", "Dairy"]
    tiers = ["Premium", "Mainstream", "Value"]
    for i in range(1, 13):
        cat = categories[(i - 1) // 4]
        tier = tiers[(i - 1) % 3]
        base_price = {"Premium": 120.0, "Mainstream": 75.0, "Value": 45.0}[tier]
        skus.append({
            "sku_id": f"SKU_{i:02d}",
            "category": cat,
            "brand_tier": tier,
            "unit_cost": round(base_price * 0.6, 2),
            "mrp": base_price,
        })
    sku_df = pd.DataFrame(skus)

    # 2. Store Master Table (8 stores)
    stores = []
    regions = ["North", "South", "West", "East"]
    for s in range(1, 9):
        stores.append({
            "store_id": f"ST_{s:02d}",
            "region": regions[(s - 1) % 4],
            "store_sqft": int(rng.integers(1500, 5000)),
            "total_shelf_slots": int(rng.integers(60, 120)),
        })
    store_df = pd.DataFrame(stores)

    # 3. Weekly Shelf & POS Panel Data (26 weeks)
    records = []
    weeks = pd.date_range("2026-01-05", periods=26, freq="W-MON")
    for _, st in store_df.iterrows():
        for _, sk in sku_df.iterrows():
            base_facings = int(rng.integers(2, 8))
            for w_idx, w_date in enumerate(weeks):
                facings = max(1, base_facings + int(rng.choice([-1, 0, 0, 1])))
                comp_facings = int(rng.integers(4, 18))
                promo = int(rng.random() < 0.22)
                price = round(sk["mrp"] * (0.88 if promo else 1.0), 2)

                # Econometric demand model with diminishing shelf elasticity & cannibalization
                own_shelf_effect = 18.0 * np.log1p(facings)
                cannibalization = -1.35 * comp_facings
                price_effect = -0.35 * price
                promo_lift = 14.0 * promo
                seasonality = 6.0 * np.sin(2 * np.pi * w_idx / 26.0)
                noise = rng.normal(0, 3.5)

                units = max(1, int(round(
                    65.0 + own_shelf_effect + cannibalization + price_effect + promo_lift + seasonality + noise
                )))

                records.append({
                    "week_date": w_date.strftime("%Y-%m-%d"),
                    "week_num": w_idx + 1,
                    "store_id": st["store_id"],
                    "sku_id": sk["sku_id"],
                    "shelf_facings": facings,
                    "competitor_facings": comp_facings,
                    "price": price,
                    "promo_flag": promo,
                    "units_sold": units,
                })

    sales_df = pd.DataFrame(records)

    sku_path = os.path.join(output_dir, "sku_master.csv")
    store_path = os.path.join(output_dir, "store_master.csv")
    sales_path = os.path.join(output_dir, "weekly_pos_sales.csv")

    sku_df.to_csv(sku_path, index=False)
    store_df.to_csv(store_path, index=False)
    sales_df.to_csv(sales_path, index=False)

    return sku_path, store_path, sales_path


if __name__ == "__main__":
    paths = generate_cpg_dataset()
    print("Generated files:", paths)
