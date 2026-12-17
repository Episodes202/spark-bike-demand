"""Train chronological demand models and export audit-ready hourly predictions."""

from pathlib import Path
import hashlib, json, time
from pyspark.sql import SparkSession, functions as F
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import RandomForestRegressor

start = time.monotonic()
assert (
    hashlib.sha256(Path("hour.csv").read_bytes()).hexdigest()
    == "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
)
spark = (
    SparkSession.builder.master("local[4]")
    .appName("BikeDemand")
    .config("spark.sql.shuffle.partitions", 8)
    .config("spark.ui.enabled", "false")
    .config("spark.sql.adaptive.enabled", "false")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("ERROR")
df = spark.read.csv("hour.csv", header=True, inferSchema=True).cache()
keys = ["dteday", "hr"]
assert df.count() == df.select(*keys).distinct().count() == df.na.drop().count()
assert not df.filter(
    "cnt != casual + registered OR cnt < 0 OR hr NOT BETWEEN 0 AND 23"
).take(1)
# Join by date rather than row offset: the time series has gaps.
past = df.select(
    F.date_add("dteday", 7).alias("dteday"), "hr", F.col("cnt").alias("lag")
)
data = (
    df.join(past, keys, "left")
    .fillna({"lag": -1})
    .withColumn("slot", F.expr("hr + 24 * workingday"))
    .repartition(4, "dteday")
    .sortWithinPartitions(*keys)
    .cache()
)
train = data.where("dteday < '2012-10-01'")
test = data.where("dteday >= '2012-10-01'")
summary = dict(
    spark=spark.version,
    train=train.count(),
    test=test.count(),
    missing=[s.where("lag=-1").count() for s in (train, test)],
)
groups = ["hr", "workingday"]
out = test.join(train.groupBy(*groups).agg(F.avg("cnt").alias("mean")), groups)
base = ["hr", "weekday", "workingday", "holiday", "mnth", "yr"]
for name, features in [
    ("rf", base),
    ("slotRF", base + ["slot"]),
    ("weekRF", base + ["slot", "lag"]),
]:
    vec = VectorAssembler(inputCols=features, outputCol="features")
    forest = RandomForestRegressor(
        labelCol="cnt",
        predictionCol=name,
        numTrees=40,
        maxDepth=10,
        maxBins=64,
        minInstancesPerNode=4,
        seed=41,
        featureSubsetStrategy="sqrt",
    )
    model = forest.fit(vec.transform(train))
    summary[name] = dict(zip(features, model.featureImportances.toArray().tolist()))
    out = model.transform(vec.transform(out)).drop("features")
    print(name, time.monotonic() - start, flush=True)
rows = (
    out.select(
        *keys,
        "workingday",
        "weathersit",
        "cnt",
        "lag",
        "mean",
        "rf",
        "slotRF",
        "weekRF",
    )
    .orderBy(*keys)
    .collect()
)
assert len(rows) == summary["test"]
Path("predictions.json").write_text(json.dumps([r.asDict() for r in rows], default=str))
summary["seconds"] = round(time.monotonic() - start, 2)
Path("run.json").write_text(json.dumps(summary, indent=2))
spark.stop()
