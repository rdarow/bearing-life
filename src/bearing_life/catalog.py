"""Bearing catalogs.

Two catalogs ship with the package (CSV, ratings in kN, converted to N on load):

* ``deep_groove_02.csv`` — 02-series deep-groove ball bearings from Shigley
  Table 11-2, rated at L_R = 1e6 rev.
* ``tapered_illustrative.csv`` — an **illustrative** tapered-roller list rated at
  L_R = 90e6 rev (Timken convention). It is for exercising the method only and
  is not any manufacturer's data.

Pass your own CSV path (same columns; ``#`` lines are comments) to use a real
manufacturer catalog.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

BALL_COLUMNS = ("designation", "bore_mm", "od_mm", "width_mm", "C10_kN", "C0_kN")
TAPERED_COLUMNS = ("designation", "bore_mm", "od_mm", "width_mm", "C90_kN", "K")


@dataclass(frozen=True)
class BallBearing:
    """A deep-groove ball bearing. Ratings in newtons."""

    designation: str
    bore_mm: float
    od_mm: float
    width_mm: float
    c10_n: float
    c0_n: float

    def __str__(self) -> str:
        return (
            f"{self.designation} ({self.bore_mm:g}x{self.od_mm:g}x{self.width_mm:g} mm, "
            f"C10 = {self.c10_n / 1000:.2f} kN, C0 = {self.c0_n / 1000:.2f} kN)"
        )


@dataclass(frozen=True)
class TaperedBearing:
    """A single-row tapered-roller bearing. Rating (at the catalog L_R) in newtons."""

    designation: str
    bore_mm: float
    od_mm: float
    width_mm: float
    c_n: float
    k: float

    def __str__(self) -> str:
        return (
            f"{self.designation} ({self.bore_mm:g}x{self.od_mm:g}x{self.width_mm:g} mm, "
            f"C90 = {self.c_n / 1000:.2f} kN, K = {self.k:.2f})"
        )


def _read_rows(text: str, required: tuple[str, ...], source: str) -> list[dict[str, str]]:
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    missing = [c for c in required if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"{source}: missing column(s) {missing}; expected {list(required)}")
    rows = list(reader)
    if not rows:
        raise ValueError(f"{source}: catalog is empty")
    return rows


def _text(path: str | Path | None, default: str) -> tuple[str, str]:
    if path is None:
        return resources.files("bearing_life").joinpath("data", default).read_text(encoding="utf-8"), default
    p = Path(path)
    return p.read_text(encoding="utf-8"), str(p)


def _positive(row: dict[str, str], key: str, source: str) -> float:
    try:
        v = float(row[key])
    except (TypeError, ValueError):
        raise ValueError(f"{source}: {row.get('designation')!r} has non-numeric {key}={row.get(key)!r}") from None
    if v <= 0:
        raise ValueError(f"{source}: {row.get('designation')!r} has non-positive {key}={v}")
    return v


def load_ball_catalog(path: str | Path | None = None) -> list[BallBearing]:
    """Load a deep-groove catalog, sorted by ascending C10 (then bore)."""
    text, src = _text(path, "deep_groove_02.csv")
    out = [
        BallBearing(
            designation=r["designation"].strip(),
            bore_mm=_positive(r, "bore_mm", src),
            od_mm=_positive(r, "od_mm", src),
            width_mm=_positive(r, "width_mm", src),
            c10_n=1000.0 * _positive(r, "C10_kN", src),
            c0_n=1000.0 * _positive(r, "C0_kN", src),
        )
        for r in _read_rows(text, BALL_COLUMNS, src)
    ]
    return sorted(out, key=lambda b: (b.c10_n, b.bore_mm))


def load_tapered_catalog(path: str | Path | None = None) -> list[TaperedBearing]:
    """Load a tapered-roller catalog, sorted by ascending rating (then bore)."""
    text, src = _text(path, "tapered_illustrative.csv")
    out = [
        TaperedBearing(
            designation=r["designation"].strip(),
            bore_mm=_positive(r, "bore_mm", src),
            od_mm=_positive(r, "od_mm", src),
            width_mm=_positive(r, "width_mm", src),
            c_n=1000.0 * _positive(r, "C90_kN", src),
            k=_positive(r, "K", src),
        )
        for r in _read_rows(text, TAPERED_COLUMNS, src)
    ]
    return sorted(out, key=lambda b: (b.c_n, b.bore_mm))
