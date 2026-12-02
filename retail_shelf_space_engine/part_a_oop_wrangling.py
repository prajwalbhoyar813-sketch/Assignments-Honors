from abc import ABC, abstractmethod
import os
import pandas as pd


class ShelfDataError(Exception):
    """Custom exception for invalid shelf-space data or missing files."""


class BaseDataLoader(ABC):
    """Abstract Base Class enforcing standardized ingestion & validation."""

    def __init__(self, filepath: str):
        if not os.path.exists(filepath):
            raise ShelfDataError(f"File not found: {filepath}")
        self.filepath = filepath

    @abstractmethod
    def load(self) -> pd.DataFrame:
        pass


class CSVShelfLoader(BaseDataLoader):
    def load(self) -> pd.DataFrame:
        try:
            df = pd.read_csv(self.filepath)
            if df.empty:
                raise ShelfDataError(f"Loaded CSV is empty: {self.filepath}")
            return df
        except pd.errors.ParserError as exc:
            raise ShelfDataError(f"Malformed CSV in {self.filepath}") from exc


class DataLoaderFactory:
    """Factory creating appropriate loaders based on file extension."""

    @staticmethod
    def get_loader(filepath: str) -> BaseDataLoader:
        ext = os.path.splitext(filepath)[1].lower()
        if ext == ".csv":
            return CSVShelfLoader(filepath)
        raise ShelfDataError(f"Unsupported file format: {ext}")


class ShelfWrangler:
    """Performs relational joins, reshaping, and GroupBy method chaining."""

    def __init__(self, sku_path: str, store_path: str, sales_path: str):
        self.sku_df = DataLoaderFactory.get_loader(sku_path).load()
        self.store_df = DataLoaderFactory.get_loader(store_path).load()
        self.sales_df = DataLoaderFactory.get_loader(sales_path).load()

    def build_analytical_table(self) -> pd.DataFrame:
        merged = (
            self.sales_df
            .merge(self.sku_df, on="sku_id", how="inner")
            .merge(self.store_df, on="store_id", how="inner")
            .assign(
                revenue=lambda d: d["units_sold"] * d["price"],
                gross_margin=lambda d: (d["price"] - d["unit_cost"]) * d["units_sold"],
                facing_share=lambda d: d["shelf_facings"] / (d["shelf_facings"] + d["competitor_facings"]),
            )
        )
        return merged

    def summarize_and_reshape(self, merged_df: pd.DataFrame) -> dict:
        category_summary = (
            merged_df
            .groupby(["region", "category", "brand_tier"], as_index=False)
            .agg(
                total_units=("units_sold", "sum"),
                total_revenue=("revenue", "sum"),
                avg_facing_share=("facing_share", "mean"),
            )
            .sort_values(by="total_revenue", ascending=False)
        )

        pivot_rev = merged_df.pivot_table(
            index="store_id",
            columns="category",
            values="revenue",
            aggfunc="sum",
            fill_value=0.0,
        )
        melted_rev = pivot_rev.reset_index().melt(
            id_vars="store_id",
            var_name="category",
            value_name="category_revenue",
        )

        return {
            "merged_df": merged_df,
            "category_summary": category_summary,
            "pivot_revenue": pivot_rev,
            "melted_revenue": melted_rev,
        }
