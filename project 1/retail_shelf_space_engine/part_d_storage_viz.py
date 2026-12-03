import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

try:
    from numba import njit, prange

    @njit(parallel=True)
    def parallel_shelf_profit_sim(facings, comp_facings, price, unit_cost):
        n = facings.shape[0]
        profits = np.empty(n, dtype=np.float64)
        for i in prange(n):
            demand = 65.0 + 18.0 * np.log1p(facings[i]) - 1.35 * comp_facings[i] - 0.35 * price[i]
            if demand < 0.0:
                demand = 0.0
            profits[i] = demand * (price[i] - unit_cost[i])
        return profits

except Exception:
    def parallel_shelf_profit_sim(facings, comp_facings, price, unit_cost):
        demand = np.maximum(
            0.0,
            65.0 + 18.0 * np.log1p(facings) - 1.35 * comp_facings - 0.35 * price,
        )
        return demand * (price - unit_cost)


def run_storage_and_visualization(merged_df, output_dir: str = "output") -> dict:
    os.makedirs(output_dir, exist_ok=True)
    n = len(merged_df)

    shelf_dtype = np.dtype([
        ("store_id", "U8"),
        ("sku_id", "U8"),
        ("facings", "i4"),
        ("comp_facings", "i4"),
        ("price", "f8"),
        ("units_sold", "i4"),
        ("sim_profit", "f8"),
    ])

    sim_profits = parallel_shelf_profit_sim(
        merged_df["shelf_facings"].values.astype(np.float64),
        merged_df["competitor_facings"].values.astype(np.float64),
        merged_df["price"].values.astype(np.float64),
        merged_df["unit_cost"].values.astype(np.float64),
    )

    struct_arr = np.zeros(n, dtype=shelf_dtype)
    struct_arr["store_id"] = merged_df["store_id"].values
    struct_arr["sku_id"] = merged_df["sku_id"].values
    struct_arr["facings"] = merged_df["shelf_facings"].values
    struct_arr["comp_facings"] = merged_df["competitor_facings"].values
    struct_arr["price"] = merged_df["price"].values
    struct_arr["units_sold"] = merged_df["units_sold"].values
    struct_arr["sim_profit"] = sim_profits

    memmap_path = os.path.join(output_dir, "sim_profits.dat")
    mm = np.memmap(memmap_path, dtype="float64", mode="w+", shape=(n,))
    mm[:] = sim_profits[:]
    mm.flush()
    del mm

    h5_path = os.path.join(output_dir, "shelf_analytics.h5")
    try:
        import h5py
        with h5py.File(h5_path, "w") as hf:
            hf.create_dataset("sim_profits", data=sim_profits, compression="gzip")
            hf.create_dataset("facings", data=struct_arr["facings"])
            hf.create_dataset("units_sold", data=struct_arr["units_sold"])
            hf.attrs["description"] = "CPG Shelf-Space Econometric Simulation Store"
    except Exception:
        np.savez_compressed(
            h5_path + ".npz",
            sim_profits=sim_profits,
            facings=struct_arr["facings"],
            units_sold=struct_arr["units_sold"],
        )

    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))

    sns.lineplot(
        data=merged_df, x="shelf_facings", y="units_sold",
        hue="category", marker="o", ax=axes[0, 0]
    )
    axes[0, 0].set_title("Shelf Facings vs. Units Sold (Diminishing Returns)")

    sns.regplot(
        data=merged_df.sample(min(400, n), random_state=42),
        x="competitor_facings", y="units_sold",
        scatter_kws={"alpha": 0.35}, line_kws={"color": "crimson"}, ax=axes[0, 1]
    )
    axes[0, 1].set_title("Cannibalization: Competitor Facings vs. Own Sales")

    merged_plot = merged_df.copy()
    merged_plot["sim_profit"] = sim_profits
    sns.boxplot(data=merged_plot, x="brand_tier", y="sim_profit", palette="Set2", ax=axes[1, 0])
    axes[1, 0].set_title("Simulated Weekly Profit by Brand Tier")

    piv = merged_df.pivot_table(index="store_id", columns="category", values="revenue", aggfunc="sum")
    sns.heatmap(piv / 1000.0, annot=True, fmt=".1f", cmap="YlGnBu", ax=axes[1, 1])
    axes[1, 1].set_title("Store Revenue Heatmap (INR Thousands)")

    plt.tight_layout()
    plot_path = os.path.join(output_dir, "diagnostic_dashboard.png")
    plt.savefig(plot_path, dpi=150)
    plt.close(fig)

    return {
        "memmap_path": memmap_path,
        "h5_path": h5_path,
        "plot_path": plot_path,
        "mean_sim_profit": float(np.mean(sim_profits)),
    }
