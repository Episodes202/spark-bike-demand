import json, statistics as st, csv, datetime as dt
from pathlib import Path

rows = json.loads(Path("predictions.json").read_text())
raw = list(csv.DictReader(open("hour.csv")))
counts = {(r["dteday"], int(r["hr"])): int(r["cnt"]) for r in raw}
test = {k for k in counts if k[0] >= "2012-10-01"}
assert len(rows) == len(test) == len({(r["dteday"], r["hr"]) for r in rows})
for r in rows:
    key = r["dteday"], r["hr"]
    assert key in test and counts[key] == r["cnt"]
    past = dt.date.fromisoformat(key[0]) - dt.timedelta(days=7)
    assert counts.get((str(past), key[1]), -1) == r["lag"]


def metrics(data, m):
    errors = [r[m] - r["cnt"] for r in data]
    mse = st.mean(x * x for x in errors)
    return [
        round(v, 3)
        for v in (
            st.mean(map(abs, errors)),
            mse**0.5,
            1 - mse / st.pvariance(r["cnt"] for r in data),
            st.mean(errors),
        )
    ]


for r in rows:
    r["naive"] = r["lag"] if r["lag"] >= 0 else r["mean"]
models = ["naive", "mean", "rf", "slotRF", "weekRF"]
result = {}
for group, subset in [
    ("all", rows),
    ("work", [r for r in rows if r["workingday"]]),
    ("off", [r for r in rows if not r["workingday"]]),
    ("peak", [r for r in rows if r["workingday"] and r["hr"] in (7, 8, 9, 16, 17, 18)]),
    ("missing", [r for r in rows if r["lag"] == -1]),
] + [(str(i), [r for r in rows if int(r["dteday"][5:7]) == i]) for i in (10, 11, 12)]:
    if subset:
        result[group] = dict(n=len(subset), **{m: metrics(subset, m) for m in models})
        print(group, result[group])
Path("metrics.json").write_text(json.dumps(result, indent=2))
print(max(rows, key=lambda r: abs(r["weekRF"] - r["cnt"])))
for w in [0, 1]:
    print(
        sorted(
            [
                (
                    round(
                        st.mean(
                            r["cnt"]
                            for r in rows
                            if r["workingday"] == w and r["hr"] == h
                        ),
                        2,
                    ),
                    h,
                )
                for h in range(24)
            ],
            reverse=True,
        )[:6]
    )
print(sum(r["cnt"] for r in rows))
