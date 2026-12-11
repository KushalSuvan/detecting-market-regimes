import glob
import os
import shutil
from datetime import datetime, timedelta, timezone


import common

hours = float(os.getenv("RETENTION_HOURS", "2"))
cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
keep_from = f"hour={cutoff:%Y-%m-%dT%H}"



for d in sorted(glob.glob(f"{common.BRONZE}/hour=*")):
    if os.path.basename(d) < keep_from:
        shutil.rmtree(d)

        print("deleted", d)


# spark = common.spark("maintenance")
# spark.conf.set("spark.databricks.delta.retentionDurationCheck.enabled", "false")
# DeltaTable.forPath(spark, common.BRONZE).delete(F.to_timestamp("ingest_ts") < F.lit(cutoff))
# for p in [common.BRONZE, common.SILVER_DIFFS, common.SILVER_SNAPSHOTS, common.GOLD]:
#     DeltaTable.forPath(spark, p).vacuum(0)

