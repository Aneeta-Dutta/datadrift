import pytest

from datadrift.baseline import compare, load_baseline, save_baseline
from datadrift.config import Thresholds
from datadrift.exceptions import BaselineExistsError, BaselineNotFoundError
from datadrift.models import Severity

CFG = Thresholds()


def test_save_load_round_trip(baseline_profile, tmp_path):
    path = tmp_path / "baseline.json"
    save_baseline(baseline_profile, str(path))
    loaded, created_at = load_baseline(str(path))
    assert created_at
    assert loaded.row_count == baseline_profile.row_count
    assert loaded.duplicate_rate == baseline_profile.duplicate_rate
    assert [c.name for c in loaded.columns] == [c.name for c in baseline_profile.columns]
    for orig, back in zip(baseline_profile.columns, loaded.columns):
        assert back.logical_type == orig.logical_type
        assert back.null_rate == orig.null_rate
        assert back.q1 == orig.q1
        assert back.upper_fence == orig.upper_fence


def test_save_refuses_overwrite_without_force(baseline_profile, tmp_path):
    path = tmp_path / "baseline.json"
    save_baseline(baseline_profile, str(path))
    with pytest.raises(BaselineExistsError):
        save_baseline(baseline_profile, str(path))
    save_baseline(baseline_profile, str(path), force=True)  # no raise


def test_load_missing_baseline_raises(tmp_path):
    with pytest.raises(BaselineNotFoundError):
        load_baseline(str(tmp_path / "nope.json"))


def test_load_corrupt_baseline_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    with pytest.raises(BaselineNotFoundError):
        load_baseline(str(path))


def test_compare_detects_exactly_the_injected_drifts(baseline_profile, drifted_profile):
    report = compare(baseline_profile, drifted_profile, CFG)
    checks = sorted(f.check for f in report.findings)
    # The drifted fixture injects: a renamed column (removed + added),
    # a column reorder, a null spike in 'country', two duplicate rows,
    # and one order_total outlier — and nothing else.
    assert checks == [
        "duplicate_rate_drift",
        "null_rate_drift",
        "outlier_drift",
        "schema_drift.column_added",
        "schema_drift.column_removed",
        "schema_drift.columns_reordered",
    ]
    assert report.overall_status == Severity.CRITICAL

    by_check = {f.check: f for f in report.findings}
    assert by_check["schema_drift.column_removed"].column == "customer_email"
    assert by_check["schema_drift.column_added"].column == "email"
    assert by_check["null_rate_drift"].column == "country"
    assert by_check["outlier_drift"].column == "order_total"


def test_compare_identical_profiles_clean(baseline_profile):
    report = compare(baseline_profile, baseline_profile, CFG)
    assert report.findings == []
    assert report.overall_status == Severity.OK


def test_overwrite_archives_old_baseline(baseline_profile, tmp_path):
    path = tmp_path / "baseline.json"
    save_baseline(baseline_profile, str(path))
    save_baseline(baseline_profile, str(path), force=True)
    save_baseline(baseline_profile, str(path), force=True)
    history = sorted((tmp_path / "history").glob("baseline-*.json"))
    assert len(history) == 2
    # Archived files are intact, loadable baselines.
    archived, created_at = load_baseline(str(history[0]))
    assert archived.row_count == baseline_profile.row_count


def test_load_non_object_baseline_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("[1, 2, 3]")
    with pytest.raises(BaselineNotFoundError):
        load_baseline(str(path))
