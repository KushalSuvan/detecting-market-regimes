import os
import sys



from pyspark.sql import SparkSession

LAKE = os.getenv("LAKE_ROOT", os.path.abspath("data"))
LANDING = f"{LAKE}/landing/binance_spot"
BRONZE = f"{LAKE}/bronze/depth"
SILVER_DIFFS = f"{LAKE}/silver/diffs"
SILVER_SNAPSHOTS = f"{LAKE}/silver/snapshots"
GOLD = f"{LAKE}/gold/top_of_book_1s"
DEC = "decimal(38,18)"


def spark(name):
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    s = (
        SparkSession.builder.appName(name).master("local[*]")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.caseSensitive", "true")
        .config("spark.driver.memory", "2g")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    s.sparkContext.setLogLevel("WARN")
    return s