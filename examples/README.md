# Demo: catch a bad delivery in 60 seconds

Two files, one story. `orders_week1.csv` is a clean delivery from your vendor.
`orders_week2.csv` is the next week's file — and the vendor changed things
without telling anyone: renamed a column, started sending empty countries,
introduced a new country code, duplicated rows, and let a bad amount through.

Nothing about week 2 would crash a pipeline. Every value parses. That's the point.

Run it yourself (from this directory, after `pip install -e ..`):

```bash
./run_demo.sh        # or run the three steps below by hand
```

## Step 1 — sanity-check the first file

```
$ datadrift scan orders_week1.csv
datadrift scan: orders_week1.csv
  no findings — clean.
  reports written to datadrift-report/report.json and datadrift-report/report.html
$ echo $?
0
```

## Step 2 — declare it the baseline

```
$ datadrift baseline orders_week1.csv
datadrift baseline: saved profile of orders_week1.csv (20 rows, 5 columns) to .datadrift/baseline.json
```

Open `.datadrift/baseline.json` — it's plain JSON: column types, null rates,
quartiles, the set of country codes seen. This file is the contract; commit it.

## Step 3 — check the next delivery

```
$ datadrift check orders_week2.csv
datadrift check: orders_week2.csv vs .datadrift/baseline.json
  CRITICAL schema_drift.column_removed [customer_email]: Column 'customer_email' present in baseline but missing in current file.
  CRITICAL null_rate_drift [country]: Null rate of 'country' increased from 0.0% to 28.6% (+28.6 pts), exceeds threshold of 10.0 pts.
  WARNING  schema_drift.column_added [email]: Column 'email' present in current file but not in baseline.
  WARNING  category_drift.new_values [country]: Column 'country' has 1 value(s) never seen in the baseline: ['BR'].
  WARNING  duplicate_rate_drift: Duplicate row rate increased from 0.0% to 9.5% (+9.5 pts).
  WARNING  outlier_drift [amount]: Outlier rate of 'amount' increased from 0.0% to 14.3% (+14.3 pts); fences moved from [-14.36, 112] to [-21.77, 140.8].
  reports written to datadrift-report/report.json and datadrift-report/report.html
$ echo $?
2
```

Every planted problem, caught:

| What the vendor did | What datadrift said |
|---|---|
| Renamed `customer_email` → `email` | `column_removed` (critical) + `column_added` |
| Sent 6 rows with empty `country` | `null_rate_drift` 0% → 28.6% (critical) |
| Started shipping Brazil orders | `category_drift.new_values ['BR']` |
| Duplicated a row twice | `duplicate_rate_drift` 0% → 9.5% |
| Let a $4,999 amount through | `outlier_drift` on `amount` |

The exit code `2` is what your pipeline acts on:

```bash
datadrift check todays_delivery.csv || { echo "blocking load"; exit 1; }
```

And `datadrift-report/report.html` is the same story as a self-contained page —
send it to whoever owns the vendor relationship.

## What to do about each finding

- **Real problem** (the null spike, the outlier): stop the load, raise it upstream.
- **Legitimate change** (the rename, Brazil launching): accept the new reality —
  `datadrift baseline orders_week2.csv --force` (the old baseline is archived
  to `.datadrift/history/`, never deleted).
- **Noise for your use case**: tune it — ignore a column or relax a threshold
  in `datadrift.toml` (see the main README).
