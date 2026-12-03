import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

try:
    from numba import float64, guvectorize, vectorize

    @vectorize([float64(float64, float64, float64)], nopython=True)
    def numba_shelf_utility(facings, comp_facings, price):
        return (18.0 * np.log1p(facings) - 1.35 * comp_facings) / (price * 0.05 + 1.0)

    @guvectorize([(float64[:], float64[:], float64[:])], "(n),(n)->(n)", nopython=True)
    def numba_cannibalization_matrix_row(own_shares, elasticities, out_impact):
        n = own_shares.shape[0]
        for i in range(n):
            acc = 0.0
            for j in range(n):
                if i != j:
                    acc += own_shares[j] * elasticities[j]
            out_impact[i] = acc

except Exception:
    # Pure NumPy ufunc fallback if Numba isn't supported on a bleeding-edge Python build
    def _utility_scalar(facings, comp_facings, price):
        return (18.0 * np.log1p(facings) - 1.35 * comp_facings) / (price * 0.05 + 1.0)

    numba_shelf_utility = np.frompyfunc(_utility_scalar, 3, 1)

    def numba_cannibalization_matrix_row(own_shares, elasticities):
        weighted = own_shares * elasticities
        return weighted.sum(axis=1, keepdims=True) - weighted


def run_vectorized_engine(merged_df) -> dict:
    rev_pivot = merged_df.pivot_table(
        index="store_id", columns="week_num", values="revenue", aggfunc="sum", fill_value=0.0
    )
    rev_c = np.ascontiguousarray(rev_pivot.values, dtype=np.float64)
    rev_f = np.asfortranarray(rev_c)

    assert rev_c.flags["C_CONTIGUOUS"]
    assert rev_f.flags["F_CONTIGUOUS"]

    rolling_4w_view = sliding_window_view(rev_c, window_shape=4, axis=1)
    assert np.shares_memory(rev_c, rolling_4w_view)
    rolling_4w_mean = rolling_4w_view.mean(axis=-1)

    cumulative_rev = np.add.accumulate(rev_c, axis=1)
    block_sums = np.add.reduceat(rev_c, indices=[0, 6, 13, 20], axis=1)

    sku_prices = (
        merged_df.groupby("sku_id")["price"].mean().sort_index().values.astype(np.float64)
    )
    price_ratio_matrix = np.divide.outer(sku_prices, sku_prices)

    utility_scores = np.asarray(
        numba_shelf_utility(
            merged_df["shelf_facings"].values.astype(np.float64),
            merged_df["competitor_facings"].values.astype(np.float64),
            merged_df["price"].values.astype(np.float64),
        ),
        dtype=np.float64,
    )

    share_pivot = merged_df.pivot_table(
        index="store_id", columns="sku_id", values="facing_share", aggfunc="mean", fill_value=0.0
    ).values.astype(np.float64)
    elasticities = np.full(share_pivot.shape[1], -0.25, dtype=np.float64)
    cross_cannibalization = numba_cannibalization_matrix_row(share_pivot, elasticities)

    return {
        "zero_copy_verified": bool(np.shares_memory(rev_c, rolling_4w_view)),
        "rolling_4w_shape": rolling_4w_mean.shape,
        "cumulative_rev_final": cumulative_rev[:, -1],
        "block_sums_shape": block_sums.shape,
        "price_ratio_shape": price_ratio_matrix.shape,
        "mean_numba_utility": float(np.mean(utility_scores)),
        "mean_cross_cannibalization": float(np.mean(cross_cannibalization)),
    }
