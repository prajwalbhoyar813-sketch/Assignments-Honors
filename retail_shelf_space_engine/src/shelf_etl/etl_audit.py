from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F


def run_spark_etl_and_audit(csv_path: str):
    """
    Reads CPG shelf-space sales CSV using Spark DataFrames & RDDs,
    performs audit checks, inspects Catalyst execution plan, and returns
    aggregated store-SKU features as a Pandas DataFrame for Deep Learning.
    """
    spark = (
        SparkSession.builder
        .appName("RetailShelfCannibalizationETL")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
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

    # Capture Catalyst query execution plan
    catalyst_plan = agg_df._jdf.queryExecution().toString()

    result_pdf = agg_df.toPandas()
    spark.stop()

    return {
        "invalid_record_count": invalid_records,
        "catalyst_plan": catalyst_plan,
        "features_df": result_pdf,
    }
