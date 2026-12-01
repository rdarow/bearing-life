"""bearing_life — rolling-contact bearing selection for a required life and reliability.

Implements the catalog-selection procedure of Budynas & Nisbett, *Shigley's
Mechanical Engineering Design*, chapter 11 ("Rolling-Contact Bearings"):

* basic life relation      L10 = (C10 / P)^a,  a = 3 (ball), 10/3 (roller)
* equivalent radial load   P = X V Fr + Y Fa   (Table 11-1 e / X / Y factors)
* tapered-roller pairs     induced thrust 0.47 Fr / K  (Timken method)
* Weibull reliability      C10 = a_f F_D [x_D / (x0 + (theta - x0)(ln 1/R)^(1/b))]^(1/a)

Every public calculation returns its result together with a list of
human-readable :class:`~bearing_life.report.Step` objects explaining how the
number was obtained, so the output can be checked by hand.
"""

from .catalog import BallBearing, TaperedBearing, load_ball_catalog, load_tapered_catalog
from .life import BALL, ROLLER, l10_revolutions, life_exponent, revolutions_from_hours
from .loads import (
    AxialLoadOutOfRange,
    BallLoadFactors,
    TaperedPairLoads,
    ball_equivalent_load,
    ball_factors_from_table,
    tapered_equivalent_loads,
)
from .selection import (
    BallSelection,
    NoSuitableBearing,
    TaperedPairSelection,
    select_ball_bearing,
    select_tapered_pair,
)
from .weibull import (
    MANUFACTURER_1,
    TIMKEN,
    WeibullParams,
    reliability_for_rating,
    required_c10,
)

__version__ = "0.1.0"

__all__ = [
    "BALL",
    "ROLLER",
    "MANUFACTURER_1",
    "TIMKEN",
    "AxialLoadOutOfRange",
    "BallBearing",
    "BallLoadFactors",
    "BallSelection",
    "NoSuitableBearing",
    "TaperedBearing",
    "TaperedPairLoads",
    "TaperedPairSelection",
    "WeibullParams",
    "ball_equivalent_load",
    "ball_factors_from_table",
    "l10_revolutions",
    "life_exponent",
    "load_ball_catalog",
    "load_tapered_catalog",
    "reliability_for_rating",
    "required_c10",
    "revolutions_from_hours",
    "select_ball_bearing",
    "select_tapered_pair",
    "tapered_equivalent_loads",
]
