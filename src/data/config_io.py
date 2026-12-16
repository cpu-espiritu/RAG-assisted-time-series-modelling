"""Write one calibrated value back into a YAML config, keeping every other line and comment.

Used by notebooks/threshold_checks.ipynb so each threshold carries the reason it was chosen:
    set_config_value("configs/data/bdg2_robin.yaml", "cleaning", "flatline_hours", 30,
                     "shortest run with clean-site flag rate <= 0.1%")
"""

from __future__ import annotations

import re
from pathlib import Path


def _format(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def set_config_value(path: str | Path, section: str, key: str, value, reason: str) -> str:
    """Set `section.key: value  # reason` in place. The key must appear exactly once in the section.

    Only top-level sections with two-space-indented keys are supported (the layout of configs/data).
    Returns the new line.
    """
    if "\n" in reason or "#" in reason:
        raise ValueError("reason must be one line without '#'")
    path = Path(path)
    lines = path.read_text().splitlines(keepends=True)

    start = next((i for i, l in enumerate(lines) if re.fullmatch(rf"{re.escape(section)}:\s*(#.*)?\n?", l)), None)
    if start is None:
        raise KeyError(f"section {section!r} not found in {path}")
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"\S", lines[i])), len(lines))

    pattern = re.compile(rf"  {re.escape(key)}:(\s|$)")
    hits = [i for i in range(start + 1, end) if pattern.match(lines[i])]
    if len(hits) != 1:
        raise KeyError(f"{section}.{key} found {len(hits)} times in {path}, expected once")

    new = f"  {key}: {_format(value)}  # {reason}\n"
    lines[hits[0]] = new
    path.write_text("".join(lines))
    return new.rstrip("\n")
