"""set_config_value rewrites one line and keeps the rest of the YAML, comments included."""

import shutil

import pytest
import yaml

from src.data.config_io import set_config_value
from src.data.loader import ROOT


@pytest.fixture
def cfg_path(tmp_path):
    p = tmp_path / "data.yaml"
    shutil.copy(ROOT / "configs/data/bdg2_robin.yaml", p)
    return p


def test_sets_value_and_reason_keeps_everything_else(cfg_path):
    before = cfg_path.read_text().splitlines()
    line = set_config_value(cfg_path, "cleaning", "flatline_hours", 30, "clean-site flag rate <= 0.1%")
    after = cfg_path.read_text().splitlines()
    assert line == "  flatline_hours: 30  # clean-site flag rate <= 0.1%"
    assert yaml.safe_load(cfg_path.read_text())["cleaning"]["flatline_hours"] == 30
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    assert len(before) == len(after) and len(changed) == 1


def test_value_formats(cfg_path):
    set_config_value(cfg_path, "checks", "heatwave_threshold_c", 27.35, "95th pct of memory-period daily max")
    set_config_value(cfg_path, "cleaning", "min_present_frac", 0.9, "keeps 51 of 52 meters")
    cfg = yaml.safe_load(cfg_path.read_text())
    assert cfg["checks"]["heatwave_threshold_c"] == 27.35 and cfg["cleaning"]["min_present_frac"] == 0.9


def test_missing_key_or_section_raises(cfg_path):
    with pytest.raises(KeyError):
        set_config_value(cfg_path, "cleaning", "no_such_key", 1, "x")
    with pytest.raises(KeyError):
        set_config_value(cfg_path, "no_such_section", "flatline_hours", 1, "x")
    with pytest.raises(KeyError):  # key exists, but in another section
        set_config_value(cfg_path, "window", "flatline_hours", 1, "x")


def test_reason_must_be_one_line(cfg_path):
    with pytest.raises(ValueError):
        set_config_value(cfg_path, "cleaning", "flatline_hours", 30, "two\nlines")
