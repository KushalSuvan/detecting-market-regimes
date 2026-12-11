import glob
import os

from pyspark.sql import functions as F


import common

schema = ("schema_version int, kind string, ingest_ts string, run_id string, "
          "conn_id int, conn_seq long, symbol string, http_status int, payload string")
files = glob.glob(f"{common.LANDING}/**/*.jsonl.gz", recursive=True)
if not files:
    print("nothing new in landing")
    raise SystemExit(0)



spark = common.spark("bronze")
df = spark.read.schema(schema).json(files)
df = df.withColumn("hour", F.date_format(F.to_timestamp("ingest_ts"), "yyyy-MM-dd'T'HH"))
df = df.withColumn("_source_file", F.input_file_name())
df.write.mode("append").partitionBy("hour").parquet(common.BRONZE)

for f in files:
    os.remove(f)
print("loaded", len(files), "files into bronze")
# (
#     spark.readStream.schema(schema)
#     .option("pathGlobFilter", "*.jsonl.gz")
#     .option("recursiveFileLookup", "true")
#     .json(common.LANDING)
#     .withColumn("ingest_date", F.to_date("ingest_ts"))
#     .writeStream.format("delta")
#     .partitionBy("ingest_date")
#     .trigger(availableNow=True)
#     .start(common.BRONZE)
# )

