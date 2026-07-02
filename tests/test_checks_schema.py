from datadrift.checks.schema import check_schema, check_schema_drift
from datadrift.config import Thresholds
from datadrift.models import LogicalType, Severity

from conftest import make_column, make_profile

CFG = Thresholds()


def _prof(*cols):
    return make_profile(list(cols))


def test_clean_schema_no_findings(baseline_profile):
    assert check_schema(baseline_profile, CFG) == []


def test_unnamed_column_flagged():
    prof = _prof(make_column(name="Unnamed: 1"))
    findings = check_schema(prof, CFG)
    assert [f.check for f in findings] == ["schema.unnamed_column"]


def test_duplicate_header_flagged():
    # pandas renames a repeated header "a" to "a.1"
    prof = _prof(make_column(name="a"), make_column(name="a.1"))
    findings = check_schema(prof, CFG)
    assert [f.check for f in findings] == ["schema.duplicate_column_name"]


def test_column_removed_is_critical():
    base = _prof(make_column(name="a"), make_column(name="b"))
    cur = _prof(make_column(name="a"))
    findings = check_schema_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["schema_drift.column_removed"]
    assert findings[0].severity == Severity.CRITICAL
    assert findings[0].column == "b"


def test_column_added_is_warning():
    base = _prof(make_column(name="a"))
    cur = _prof(make_column(name="a"), make_column(name="b"))
    findings = check_schema_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["schema_drift.column_added"]
    assert findings[0].severity == Severity.WARNING


def test_rename_reports_removed_and_added():
    base = _prof(make_column(name="customer_email"))
    cur = _prof(make_column(name="email"))
    checks = {f.check for f in check_schema_drift(base, cur, CFG)}
    assert checks == {"schema_drift.column_removed", "schema_drift.column_added"}


def test_reorder_flagged():
    base = _prof(make_column(name="a"), make_column(name="b"))
    cur = _prof(make_column(name="b"), make_column(name="a"))
    findings = check_schema_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["schema_drift.columns_reordered"]


def test_type_change_is_critical():
    base = _prof(make_column(name="a", logical_type=LogicalType.INTEGER))
    cur = _prof(make_column(name="a", logical_type=LogicalType.STRING))
    findings = check_schema_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["schema_drift.type_changed"]
    assert findings[0].severity == Severity.CRITICAL
    assert findings[0].details == {"baseline_type": "integer", "current_type": "string"}


def test_identical_schema_no_findings():
    base = _prof(make_column(name="a"), make_column(name="b"))
    cur = _prof(make_column(name="a"), make_column(name="b"))
    assert check_schema_drift(base, cur, CFG) == []
