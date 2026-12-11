from pyspark.sql import Window
from pyspark.sql import functions as F

import common
from common import DEC


LEVELS = "array<array<string>>"
DIFF = f"struct<data: struct<E: long, s: string, U: long, u: long, b: {LEVELS}, a: {LEVELS}>>"
SNAPSHOT = f"struct<lastUpdateId: long, bids: {LEVELS}, asks: {LEVELS}>"


def levels(col):
    return F.transform(col, lambda l: F.struct(l[0].cast(DEC).alias("price"), l[1].cast(DEC).alias("qty")))

spark = common.spark("silver")
bronze = spark.read.parquet(common.BRONZE)


diffs = (
    bronze.where("kind = 'depth_diff'")
    .withColumn("d", F.from_json("payload", DIFF)["data"])
    .select(
        F.col("d.s").alias("symbol"),
        F.timestamp_millis("d.E").alias("event_time"),
        F.col("d.U").alias("first_update_id"),
        F.col("d.u").alias("final_update_id"),
        levels(F.col("d.b")).alias("bids"),
        levels(F.col("d.a")).alias("asks"),
    )
    .dropDuplicates(["symbol", "first_update_id", "final_update_id"])
)


w = Window.partitionBy("symbol").orderBy("final_update_id")
prev_u = F.lag("final_update_id").over(w)

diffs = diffs.withColumn("is_gap", F.coalesce(F.col("first_update_id") != prev_u + 1, F.lit(False)))
diffs = diffs.withColumn("segment_id", F.sum(F.col("is_gap").cast("long")).over(w))
# diffs = diffs.withColumn("is_gap", F.col("first_update_id") != F.lag("final_update_id").over(w) + 1)
# diffs = diffs.withColumn("segment_id", F.sum(F.col("is_gap").cast("int")).over(w))



diffs.write.mode("overwrite").parquet(common.SILVER_DIFFS)
diffs = spark.read.parquet(common.SILVER_DIFFS)



snaps = (
    bronze.where("kind = 'depth_snapshot' AND http_status = 200")
    .withColumn("p", F.from_json("payload", SNAPSHOT))
    .select(
        "symbol",
        F.col("p.lastUpdateId").alias("last_update_id"),
        levels(F.col("p.bids")).alias("bids"),
        levels(F.col("p.asks")).alias("asks"),
        F.to_timestamp("ingest_ts").alias("ingest_ts"),
    )
)
snaps = (
    snaps.join(diffs.select("symbol", "first_update_id", "final_update_id", "segment_id"), "symbol")
    .where("first_update_id <= last_update_id + 1 AND last_update_id + 1 <= final_update_id")
    .drop("first_update_id", "final_update_id")
)
# snaps = snaps.join(diffs, (snaps.symbol == diffs.symbol) & (snaps.last_update_id == diffs.final_update_id), "left")
snaps.write.mode("overwrite").parquet(common.SILVER_SNAPSHOTS)

(diffs.groupBy("symbol", "segment_id")
 .agg(F.count("*").alias("diffs"), F.min("event_time").alias("from"), F.max("event_time").alias("to"))
 .orderBy("symbol", "segment_id").show(truncate=False))
