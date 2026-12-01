"""Design-case files (TOML) describing one or more bearing positions.

Format (all forces in newtons)::

    name = "Two-stage reducer"

    [[ball]]                      # zero or more deep-groove positions
    label = "input shaft, fan end"
    fr = 2400.0                   # radial load, N
    fa = 600.0                    # thrust load, N (default 0)
    life_hours = 20000
    rpm = 1750
    reliability = 0.95
    application_factor = 1.2      # default 1.0
    rotation_factor = 1.0         # V, default 1.0
    min_bore_mm = 25              # default 0
    catalog = "my_catalog.csv"    # optional, relative to the case file

    [[tapered]]                   # zero or more tapered-roller pairs
    label = "countershaft"
    fr_a = 4000.0
    fr_b = 2500.0
    fae = 1500.0                  # + means resisted by bearing A
    life_hours = 5000
    rpm = 1050
    reliability = 0.99            # for the PAIR
    application_factor = 1.0
    min_bore_mm = 0
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .catalog import load_ball_catalog, load_tapered_catalog
from .selection import BallSelection, TaperedPairSelection, select_ball_bearing, select_tapered_pair

_BALL_KEYS = {"label", "fr", "fa", "life_hours", "rpm", "reliability", "application_factor",
              "rotation_factor", "min_bore_mm", "catalog"}
_TAPERED_KEYS = {"label", "fr_a", "fr_b", "fae", "life_hours", "rpm", "reliability", "application_factor",
                 "min_bore_mm", "catalog", "k_initial"}


@dataclass
class CaseResult:
    """Selections for every position in a design case."""

    name: str
    ball: list[tuple[str, BallSelection]] = field(default_factory=list)
    tapered: list[tuple[str, TaperedPairSelection]] = field(default_factory=list)

    def report(self) -> str:
        parts = [f"=== {self.name} ==="]
        for label, sel in self.ball:
            parts.append(f"\n[ball] {label}\n{sel.report()}")
        for label, sel in self.tapered:
            parts.append(f"\n[tapered] {label}\n{sel.report()}")
        return "\n".join(parts)


def _require(tbl: dict[str, Any], keys: tuple[str, ...], where: str) -> None:
    missing = [k for k in keys if k not in tbl]
    if missing:
        raise ValueError(f"{where}: missing required key(s) {missing}")


def _check_unknown(tbl: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(tbl) - allowed)
    if unknown:
        raise ValueError(f"{where}: unknown key(s) {unknown}; allowed: {sorted(allowed)}")


def run_case(path: str | Path) -> CaseResult:
    """Parse a TOML design case and run every selection in it."""
    path = Path(path)
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    unknown_top = sorted(set(data) - {"name", "ball", "tapered"})
    if unknown_top:
        raise ValueError(f"{path}: unknown top-level key(s) {unknown_top}")
    result = CaseResult(name=str(data.get("name", path.stem)))

    for i, tbl in enumerate(data.get("ball", []), start=1):
        where = f"{path} [[ball]] #{i}"
        _check_unknown(tbl, _BALL_KEYS, where)
        _require(tbl, ("fr", "life_hours", "rpm", "reliability"), where)
        cat = load_ball_catalog(path.parent / tbl["catalog"]) if "catalog" in tbl else None
        sel = select_ball_bearing(
            fr=float(tbl["fr"]), fa=float(tbl.get("fa", 0.0)),
            life_hours=float(tbl["life_hours"]), rpm=float(tbl["rpm"]),
            reliability=float(tbl["reliability"]), af=float(tbl.get("application_factor", 1.0)),
            v=float(tbl.get("rotation_factor", 1.0)), catalog=cat,
            min_bore_mm=float(tbl.get("min_bore_mm", 0.0)),
        )
        result.ball.append((str(tbl.get("label", f"ball #{i}")), sel))

    for i, tbl in enumerate(data.get("tapered", []), start=1):
        where = f"{path} [[tapered]] #{i}"
        _check_unknown(tbl, _TAPERED_KEYS, where)
        _require(tbl, ("fr_a", "fr_b", "fae", "life_hours", "rpm", "reliability"), where)
        cat = load_tapered_catalog(path.parent / tbl["catalog"]) if "catalog" in tbl else None
        sel = select_tapered_pair(
            fr_a=float(tbl["fr_a"]), fr_b=float(tbl["fr_b"]), fae=float(tbl["fae"]),
            life_hours=float(tbl["life_hours"]), rpm=float(tbl["rpm"]),
            reliability_set=float(tbl["reliability"]), af=float(tbl.get("application_factor", 1.0)),
            catalog=cat, k_initial=float(tbl.get("k_initial", 1.5)),
            min_bore_mm=float(tbl.get("min_bore_mm", 0.0)),
        )
        result.tapered.append((str(tbl.get("label", f"tapered #{i}")), sel))

    if not result.ball and not result.tapered:
        raise ValueError(f"{path}: no [[ball]] or [[tapered]] positions defined")
    return result
