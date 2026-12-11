import pandas as pd
from pyspark.sql import Window
from pyspark.sql import functions as F
import common
from common import DEC

spark = common.spark("gold")
diffs = spark.read.parquet(common.SILVER_DIFFS)
snaps = spark.read.parquet(common.SILVER_SNAPSHOTS)

w = Window.partitionBy("symbol", "segment_id").orderBy("last_update_id")

anchors = snaps.withColumn("n", F.row_number().over(w)).where("n = 1")
anchor_ids = anchors.select("symbol", "segment_id", F.col("last_update_id").alias("anchor_id"))
events = anchors.select(
    "symbol", "segment_id", F.col("last_update_id").alias("update_id"),
    F.lit(None).cast("timestamp").alias("second"), "bids", "asks",
).unionByName(
    diffs.join(anchor_ids, ["symbol", "segment_id"])
    .where("final_update_id > anchor_id")
    .select("symbol", "segment_id", F.col("final_update_id").alias("update_id"),
            F.date_trunc("second", "event_time").alias("second"), "bids", "asks")
)

OUT = f"symbol string, segment_id long, second timestamp, best_bid {DEC}, best_bid_qty {DEC}, best_ask {DEC}, best_ask_qty {DEC}"


def rebuild(pdf):
    sym, seg = pdf["symbol"].iloc[0], pdf["segment_id"].iloc[0]
    bids, asks, rows, cur = {}, {}, [], None


    def record(sec):
        b, a = max(bids, default=None), min(asks, default=None)
        rows.append((sym, seg, sec, b, bids.get(b), a, asks.get(a)))

    for e in pdf.sort_values("update_id").itertuples():
        if pd.notna(cur) and e.second != cur:
            record(cur)
        for book, changes in ((bids, e.bids), (asks, e.asks)):
            for lvl in changes:
                if lvl["qty"] == 0:
                    book.pop(lvl["price"], None)
                else:
                    book[lvl["price"]] = lvl["qty"]
        cur = e.second
    if pd.notna(cur):
        record(cur)
    return pd.DataFrame(rows, columns=["symbol", "segment_id", "second",
                                       "best_bid", "best_bid_qty", "best_ask", "best_ask_qty"])

# def rebuild(pdf):
#     sym, seg = pdf["symbol"].iloc[0], pdf["segment_id"].iloc[0]
#     bids, asks, rows = {}, {}, []
#     for e in pdf.itertuples():
#         for lvl in e.bids:
#             bids[float(lvl["price"])] = bids.get(float(lvl["price"]), 0) + float(lvl["qty"])
#         for lvl in e.asks:
#             asks[float(lvl["price"])] = asks.get(float(lvl["price"]), 0) + float(lvl["qty"])
#         b, a = max(bids), min(asks)
#         rows.append((sym, seg, e.second, b, bids[b], a, asks[a]))
#     return pd.DataFrame(rows, columns=["symbol", "segment_id", "second",
#                                        "best_bid", "best_bid_qty", "best_ask", "best_ask_qty"])

gold = events.groupBy("symbol", "segment_id").applyInPandas(rebuild, OUT)
gold = gold.withColumn("spread", F.col("best_ask") - F.col("best_bid"))
gold = gold.withColumn("spread_bps", F.col("spread").cast("double") / F.col("best_bid").cast("double") * 10_000)
# gold = gold.withColumn("spread_bps", F.col("spread") / F.col("best_bid") * 10000)
gold = gold.withColumn("is_crossed", F.col("best_bid") >= F.col("best_ask"))
gold.write.mode("overwrite").parquet(common.GOLD)


gold = spark.read.parquet(common.GOLD)
gold.orderBy(F.desc("second")).show(5, truncate=False)
gold.groupBy("symbol").agg(F.count("*").alias("seconds"),
                           F.sum(F.col("is_crossed").cast("int")).alias("crossed")).show()

