"""Basic rating-life relations (Shigley 11th ed., sec. 11-3).

The catalog load rating C10 is the radial load at which 90 % of a group of
bearings survive the manufacturer's rating life L_R. For any other constant
load P the L10 life follows the empirical load-life relation (Shigley eq. 11-1
/ 11-3)::

    L10 = L_R * (C10 / P)^a

with ``a = 3`` for ball bearings and ``a = 10/3`` for roller bearings.
"""

from __future__ import annotations

BALL = 3.0
"""Load-life exponent for ball bearings."""

ROLLER = 10.0 / 3.0
"""Load-life exponent for roller (cylindrical, tapered) bearings."""


def life_exponent(kind: str) -> float:
    """Return the load-life exponent ``a`` for ``kind`` = ``"ball"`` or ``"roller"``.

    ``"tapered"`` and ``"cylindrical"`` are accepted as aliases for ``"roller"``.
    """
    k = kind.strip().lower()
    if k == "ball":
        return BALL
    if k in {"roller", "tapered", "cylindrical", "tapered-roller"}:
        return ROLLER
    raise ValueError(f"unknown bearing kind {kind!r}; expected 'ball' or 'roller'")


def revolutions_from_hours(hours: float, rpm: float) -> float:
    """Convert a life in hours at ``rpm`` rev/min into revolutions: L = 60 * n * hours."""
    if hours <= 0 or rpm <= 0:
        raise ValueError("hours and rpm must both be positive")
    return 60.0 * rpm * hours


def l10_revolutions(c10: float, load: float, a: float, rating_life_rev: float = 1e6) -> float:
    """L10 life in revolutions for a bearing of rating ``c10`` under equivalent load ``load``.

    Shigley eq. (11-3): ``L10 = L_R (C10 / P)^a``. ``c10`` and ``load`` must be in
    the same force units; ``rating_life_rev`` is the catalog rating life L_R
    (1e6 rev for most ball-bearing makers, 90e6 rev for Timken).
    """
    if c10 <= 0 or load <= 0:
        raise ValueError("c10 and load must be positive")
    return rating_life_rev * (c10 / load) ** a


def c10_for_l10(load: float, life_rev: float, a: float, rating_life_rev: float = 1e6) -> float:
    """Catalog rating needed for an L10 (90 % reliability) life of ``life_rev`` revolutions.

    Inverse of :func:`l10_revolutions`: ``C10 = P (L / L_R)^(1/a)`` (Shigley eq. 11-3).
    This is the textbook "R = 0.90" shortcut; use
    :func:`bearing_life.weibull.required_c10` for any other reliability.
    """
    if load <= 0 or life_rev <= 0:
        raise ValueError("load and life_rev must be positive")
    return load * (life_rev / rating_life_rev) ** (1.0 / a)
