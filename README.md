# datadrift

**Your pipeline didn't fail. Your data did — and nothing told you.**

A vendor renames `customer_email`. A date column flips from `2024-01-05` to `05/01/2024` and still parses. A null rate creeps from 2% to 40%. No exception, no alert — just wrong dashboards and degrading models until someone notices weeks later.

`datadrift` baselines what healthy data looks like, then fails your pipeline the moment a delivery stops looking like that.

```bash
pip install -e .

datadrift baseline orders.csv        # learn "healthy" once
datadrift check new_orders.csv       # every delivery after
echo $?                              # 2 = critical drift → block the load
```

```
datadrift check: new_orders.csv vs .datadrift/baseline.json
  CRITICAL schema_drift.column_removed [customer_email]: Column 'customer_email' present in baseline but missing in current file.
  CRITICAL null_rate_drift [country]: Null rate of 'country' increased from 0.0% to 36.4% (+36.4 pts), exceeds threshold of 10.0 pts.
  WARNING  category_drift.new_values [country]: Column 'country' has 1 value(s) never seen in the baseline: ['BR'].
  WARNING  outlier_drift [order_total]: Outlier rate of 'order_total' increased from 0.0% to 4.5% (+4.5 pts); ...
```

Every run writes `report.json` (for machines) and a self-contained `report.html` (for whoever decides at 9am whether the numbers are trustworthy).

**See it catch a bad delivery first:** [`examples/`](examples/) has a two-file demo with the expected output — `cd examples && ./run_demo.sh`.

## What `check` catches

| Check | Fires when | Severity |
|---|---|---|
| `schema_drift.column_removed` / `column_added` | Column disappeared / appeared (a rename is one of each) | critical / warning |
| `schema_drift.type_changed` | Column's inferred type changed (`integer` → `string`, …) | critical |
| `schema_drift.date_format_changed` | Date format flipped but values still parse (`%Y-%m-%d` → `%m/%d/%Y`) | critical |
| `schema_drift.columns_reordered` | Same columns, different order | warning |
| `null_rate_drift` | Null rate jumped > 10 pts (configurable) | critical |
| `category_drift.new_values` / `missing_values` | A low-cardinality column gained/lost values vs baseline | warning |
| `duplicate_rate_drift` | Duplicate-row rate jumped > 5 pts | warning |
| `outlier_drift` | Outlier rate (IQR fences, k=1.5) jumped > 3 pts | warning |
| `row_count_drift` | Row count changed > ±20% | warning |

`datadrift scan <file>` runs baseline-free versions of the null/duplicate/outlier/schema checks for one-off audits.

**Exit codes:** `0` clean · `1` warnings (with `--fail-on warning`) · `2` critical · `3` operational error. `check` fails on critical by default — drop it into CI or your DAG as-is.

## Configuration

Commit a `datadrift.toml` next to your data job (auto-discovered, or `--config path`; explicit flags win):

```toml
ignore_columns = ["updated_at", "etl_run_id"]

[thresholds]
null_drift_threshold = 0.05      # any CLI threshold flag, underscored
```

- **SQLite:** every command takes `--table`: `datadrift check warehouse.db --table orders`. Postgres lands via the same `DataSource` interface.
- **Slack/webhooks:** `datadrift check ... --webhook-url $SLACK_HOOK` posts a summary when there are findings. Notification failure never changes the exit code.
- **Baselines are plain JSON** — diffable, committable, auditable. Overwriting with `--force` archives the old one to `history/`, never deletes it.

## Design choices you'll want to verify

- Types are inferred from **non-null values**, so a NaN promoting an int column to float64 in pandas does not raise a false "type changed" alert.
- Outliers use **IQR fences, not z-scores** — quartiles don't get dragged by the outliers you're hunting, and they hold up on skewed data.
- Ambiguous dates (`01/02/2024`) resolve month-first, identically on every run: no false format alerts, but a true `MM/DD`→`DD/MM` flip where all days ≤ 12 is undetectable from data alone.

## Development

```bash
pip install -e ".[dev]" && pytest    # 112 tests
```

`tests/fixtures/` contains a clean file and a deliberately drifted twin (renamed column, reorder, null spike, duplicates, outlier); the suite asserts `check` finds exactly those drifts and nothing else.

MIT licensed.
