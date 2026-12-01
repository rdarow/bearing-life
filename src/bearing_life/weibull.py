"""Three-parameter Weibull reliability model for bearing life (Shigley 11th ed., sec. 11-4/11-5).

Bearing life measured as the dimensionless multiple ``x = L / L_R`` of the
rating life follows a three-parameter Weibull distribution::

    R = exp( -[ (x - x0) / (theta - x0) ]^b )                       (Shigley eq. 11-5)

Combining this with the load-life relation gives the catalog rating that must
be sought for a design load F_D, design life multiple x_D = L_D / L_R and
reliability goal R_D (the brief's "eq. 11-10"; the exact-log form is eq. 11-9
in the 10th edition)::

    C10 = a_f F_D [ x_D / (x0 + (theta - x0) (ln 1/R_D)^(1/b)) ]^(1/a)

For R_D close to 1, ``ln(1/R) ~= 1 - R`` and Shigley gives the approximate form
with ``(1 - R_D)^(1/b)`` (eq. 11-10 in the 10th edition), which is what the
book's worked examples evaluate. Both are available here via ``approximate``.

Note on equation numbers: they shift between editions. The equations, not the
numbers, are what this module implements.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WeibullParams:
    """Weibull life-distribution parameters for one manufacturer's catalog.

    Attributes
    ----------
    x0:
        Guaranteed (minimum) life multiple.
    theta:
        Characteristic life multiple (63.2 % failed).
    b:
        Shape parameter.
    rating_life_rev:
        Catalog rating life L_R in revolutions at which C10 is quoted.
    name:
        Label used in reports.
    """

    x0: float
    theta: float
    b: float
    rating_life_rev: float
    name: str = "custom"

    def __post_init__(self) -> None:
        if self.x0 < 0:
            raise ValueError("x0 must be >= 0")
        if self.theta <= self.x0:
            raise ValueError("theta must exceed x0")
        if self.b <= 0:
            raise ValueError("b must be > 0")
        if self.rating_life_rev <= 0:
            raise ValueError("rating_life_rev must be > 0")


MANUFACTURER_1 = WeibullParams(
    x0=0.02,
    theta=4.459,
    b=1.483,
    rating_life_rev=1e6,
    name="Shigley 'Manufacturer 1' (L_R = 1e6 rev; x0=0.02, theta-x0=4.439, b=1.483)",
)
"""Parameters Shigley uses for ball-bearing examples (e.g. Example 11-3)."""

TIMKEN = WeibullParams(
    x0=0.0,
    theta=4.48,
    b=1.5,
    rating_life_rev=90e6,
    name="Timken-style (L_R = 90e6 rev; x0=0, theta=4.48, b=1.5)",
)
"""Parameters Shigley quotes for Timken tapered-roller ratings (3000 h at 500 rev/min)."""


def _check_reliability(r: float) -> None:
    if not 0.0 < r < 1.0:
        raise ValueError(f"reliability must be strictly between 0 and 1, got {r}")


def reliability_denominator(reliability: float, params: WeibullParams, approximate: bool = False) -> float:
    """The bracketed Weibull term ``x0 + (theta - x0) (ln 1/R)^(1/b)``.

    This is the life multiple a bearing survives with probability ``R``. With
    ``approximate=True`` ``ln(1/R)`` is replaced by ``1 - R`` (Shigley's
    approximation, valid for R >= ~0.90).
    """
    _check_reliability(reliability)
    t = (1.0 - reliability) if approximate else math.log(1.0 / reliability)
    return params.x0 + (params.theta - params.x0) * t ** (1.0 / params.b)


def required_c10(
    design_load: float,
    x_d: float,
    reliability: float,
    a: float,
    params: WeibullParams = MANUFACTURER_1,
    af: float = 1.0,
    approximate: bool = False,
) -> float:
    """Catalog rating C10 to seek for a design point (Shigley eq. 11-9/11-10).

    ``C10 = a_f F_D [ x_D / (x0 + (theta - x0)(ln 1/R_D)^(1/b)) ]^(1/a)``

    Parameters
    ----------
    design_load:
        Design (equivalent radial) load F_D. Result is in the same units.
    x_d:
        Design life multiple ``L_D / L_R`` (dimensionless).
    reliability:
        Reliability goal R_D for this single bearing, 0 < R < 1.
    a:
        Load-life exponent (3 ball, 10/3 roller).
    params:
        Weibull parameters of the catalog being searched.
    af:
        Application (load) factor a_f >= 1.
    approximate:
        Use ``(1 - R)`` in place of ``ln(1/R)`` to reproduce textbook answers.
    """
    if design_load <= 0 or x_d <= 0:
        raise ValueError("design_load and x_d must be positive")
    if af <= 0:
        raise ValueError("application factor must be positive")
    denom = reliability_denominator(reliability, params, approximate)
    return af * design_load * (x_d / denom) ** (1.0 / a)


def reliability_for_rating(
    c10: float,
    design_load: float,
    x_d: float,
    a: float,
    params: WeibullParams = MANUFACTURER_1,
    af: float = 1.0,
) -> float:
    """Reliability actually achieved by a bearing of rating ``c10`` (inverse of :func:`required_c10`).

    Solving the C10 equation above for R::

        R = exp( -[ (x_D (a_f F_D / C10)^a - x0) / (theta - x0) ]^b )

    Returns 1.0 when the bearing is so oversized that the required life lies
    inside the guaranteed life x0.
    """
    if c10 <= 0 or design_load <= 0 or x_d <= 0:
        raise ValueError("c10, design_load and x_d must be positive")
    life_needed = x_d * (af * design_load / c10) ** a
    if life_needed <= params.x0:
        return 1.0
    return math.exp(-(((life_needed - params.x0) / (params.theta - params.x0)) ** params.b))
