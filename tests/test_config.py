import pytest

from datadrift.config import Config, load_config
from datadrift.exceptions import DataDriftError


def test_missing_default_config_returns_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = load_config(None)
    assert isinstance(config, Config)
    assert config.thresholds.null_warn == 0.05
    assert config.ignore_columns == []


def test_missing_explicit_config_raises(tmp_path):
    with pytest.raises(DataDriftError, match="not found"):
        load_config(str(tmp_path / "nope.toml"))


def test_config_overrides_thresholds(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text(
        '[thresholds]\n'
        'null_warn = 0.01\n'
        'null_drift_threshold = 0.25\n'
    )
    config = load_config(str(path))
    assert config.thresholds.null_warn == 0.01
    assert config.thresholds.null_drift_threshold == 0.25
    assert config.thresholds.null_critical == 0.20  # untouched default


def test_ignore_columns_parsed(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text('ignore_columns = ["updated_at", "etl_run_id"]\n')
    assert load_config(str(path)).ignore_columns == ["updated_at", "etl_run_id"]


def test_unknown_threshold_key_rejected(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text('[thresholds]\ntypo_threshold = 0.5\n')
    with pytest.raises(DataDriftError, match="typo_threshold"):
        load_config(str(path))


def test_invalid_toml_rejected(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text('not [valid toml')
    with pytest.raises(DataDriftError, match="Invalid TOML"):
        load_config(str(path))


def test_boolean_threshold_rejected(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text('[thresholds]\nnull_warn = true\n')
    with pytest.raises(DataDriftError, match="must be a number"):
        load_config(str(path))


def test_string_threshold_rejected(tmp_path):
    path = tmp_path / "datadrift.toml"
    path.write_text('[thresholds]\nnull_warn = "high"\n')
    with pytest.raises(DataDriftError, match="must be a number"):
        load_config(str(path))
