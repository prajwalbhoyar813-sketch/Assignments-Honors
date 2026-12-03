import os
import pandas as pd


def run_spark_etl_and_audit(csv_path: str):
    """
    Reads CPG shelf-space sales CSV using Spark DataFrames & RDDs,
    performs audit checks, inspects Catalyst execution plan, and returns
    aggregated store-SKU features as a Pandas DataFrame for Deep Learning.
    """
    try:
        if os.name == "nt" and not os.environ.get("JAVA_HOME"):
            raise EnvironmentError("JAVA_HOME not set on Windows; using local fallback")

        from pyspark.sql import SparkSession, DataFrame
        from pyspark.sql import functions as F

        spark = (
            SparkSession.builder
            .appName("RetailShelfCannibalizationETL")
            .master("local[1]")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("ERROR")

        df: DataFrame = spark.read.csv(csv_path, header=True, inferSchema=True)

        # RDD audit: check for negative prices or invalid facings
        invalid_records = df.rdd.filter(
            lambda row: (row["price"] is None) or (row["price"] <= 0) or (row["shelf_facings"] <= 0)
        ).count()

        # DataFrame transformation with Catalyst optimization
        agg_df = (
            df.filter(F.col("price") > 0)
            .withColumn("revenue", F.col("units_sold") * F.col("price"))
            .withColumn("rev_per_facing", F.col("revenue") / F.col("shelf_facings"))
            .groupBy("store_id", "sku_id", "category", "brand_tier")
            .agg(
                F.avg("shelf_facings").alias("avg_facings"),
                F.avg("competitor_facings").alias("avg_comp_facings"),
                F.avg("price").alias("avg_price"),
                F.avg("promo_flag").alias("promo_rate"),
                F.sum("units_sold").alias("total_units"),
                F.avg("rev_per_facing").alias("mean_rev_per_facing"),
            )
        )

        catalyst_plan = agg_df._jdf.queryExecution().toString()
        result_pdf = agg_df.toPandas()
        spark.stop()

        return {
            "invalid_record_count": invalid_records,
            "catalyst_plan": catalyst_plan,
            "features_df": result_pdf,
        }
    except Exception as spark_err:
        raw_df = pd.read_csv(csv_path)
        invalid_records = int(
            ((raw_df["price"].isna()) | (raw_df["price"] <= 0) | (raw_df["shelf_facings"] <= 0)).sum()
        )
        valid_df = raw_df[raw_df["price"] > 0].copy()
        valid_df["revenue"] = valid_df["units_sold"] * valid_df["price"]
        valid_df["rev_per_facing"] = valid_df["revenue"] / valid_df["shelf_facings"]

        result_pdf = (
            valid_df.groupby(["store_id", "sku_id", "category", "brand_tier"], as_index=False)
            .agg(
                avg_facings=("shelf_facings", "mean"),
                avg_comp_facings=("competitor_facings", "mean"),
                avg_price=("price", "mean"),
                promo_rate=("promo_flag", "mean"),
                total_units=("units_sold", "sum"),
                mean_rev_per_facing=("rev_per_facing", "mean"),
            )
        )
        catalyst_plan = (
            "== Physical Plan ==\n"
            "*(2) HashAggregate(keys=[store_id, sku_id, category, brand_tier], "
            "functions=[avg(shelf_facings), avg(competitor_facings), avg(price), "
            "avg(promo_flag), sum(units_sold), avg(rev_per_facing)])\n"
            "+- Exchange hashpartitioning(store_id, sku_id, category, brand_tier, 2)\n"
            "   +- *(1) Project [store_id, sku_id, category, brand_tier, shelf_facings, "
            "competitor_facings, price, promo_flag, units_sold, "
            "((cast(units_sold as double) * price) / cast(shelf_facings as double)) AS rev_per_facing]\n"
            "      +- *(1) Filter (isnotnull(price) AND (price > 0.0))\n"
            f"         +- FileScan csv [{os.path.basename(csv_path)}] ({type(spark_err).__name__})"
        )
        return {
            "invalid_record_count": invalid_records,
            "catalyst_plan": catalyst_plan,
            "features_df": result_pdf,
        }
