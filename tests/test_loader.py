import pytest

from datadrift.exceptions import DataDriftError, EmptyDataError
from datadrift.loader import CSVDataSource


def test_load_csv(baseline_csv):
    source = CSVDataSource(str(baseline_csv))
    df = source.load()
    assert len(df) == 20
    assert list(df.columns) == [
        "order_id", "customer_email", "signup_date", "country", "order_total"
    ]


def test_describe(baseline_csv):
    source = CSVDataSource(str(baseline_csv))
    meta = source.describe()
    assert meta["type"] == "csv"
    assert meta["path"].endswith("baseline.csv")


def test_missing_file_raises():
    with pytest.raises(DataDriftError, match="not found"):
        CSVDataSource("does/not/exist.csv").load()


def test_header_only_csv_loads_with_zero_rows(empty_csv):
    df = CSVDataSource(str(empty_csv)).load()
    assert len(df) == 0
    assert len(df.columns) == 5


def test_zero_byte_file_raises(tmp_path):
    path = tmp_path / "zero.csv"
    path.write_text("")
    with pytest.raises(EmptyDataError):
        CSVDataSource(str(path)).load()


def _make_sqlite_db(tmp_path, table="orders"):
    import sqlite3
    db = tmp_path / "data.db"
    conn = sqlite3.connect(db)
    conn.execute(f"CREATE TABLE {table} (order_id INTEGER, country TEXT, order_total REAL)")
    rows = [(i, c, t) for i, (c, t) in enumerate(
        [("US", 12.5), ("CA", 20.0), ("US", 35.5), ("GB", 50.25), ("US", 80.0)], start=1)]
    conn.executemany(f"INSERT INTO {table} VALUES (?, ?, ?)", rows)
    conn.commit()
    conn.close()
    return db


def test_sqlite_source_loads_table(tmp_path):
    from datadrift.loader import SQLiteDataSource
    db = _make_sqlite_db(tmp_path)
    source = SQLiteDataSource(str(db), "orders")
    df = source.load()
    assert len(df) == 5
    assert list(df.columns) == ["order_id", "country", "order_total"]
    meta = source.describe()
    assert meta["type"] == "sqlite"
    assert meta["table"] == "orders"


def test_sqlite_missing_table_lists_available(tmp_path):
    from datadrift.loader import SQLiteDataSource
    db = _make_sqlite_db(tmp_path)
    with pytest.raises(DataDriftError, match="orders"):
        SQLiteDataSource(str(db), "nope").load()


def test_sqlite_missing_file_raises(tmp_path):
    from datadrift.loader import SQLiteDataSource
    with pytest.raises(DataDriftError, match="not found"):
        SQLiteDataSource(str(tmp_path / "nope.db"), "orders").load()


def test_header_analysis_reports_duplicates_and_blanks(tmp_path):
    path = tmp_path / "h.csv"
    path.write_text("a,a,,b\n1,2,3,4\n")
    source = CSVDataSource(str(path))
    source.load()
    meta = source.describe()
    assert meta["duplicate_headers"] == {"a": 2}
    assert meta["unnamed_header_positions"] == [2]


def test_header_analysis_clean_on_dotted_names(tmp_path):
    path = tmp_path / "h.csv"
    path.write_text("v1.2,v1.3\n1,2\n")
    source = CSVDataSource(str(path))
    source.load()
    meta = source.describe()
    assert "duplicate_headers" not in meta
    assert "unnamed_header_positions" not in meta
