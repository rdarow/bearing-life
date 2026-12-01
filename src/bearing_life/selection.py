"""Catalog selection procedures (Shigley 11th ed., sec. 11-5 to 11-9).

Deep-groove ball bearing under combined load
--------------------------------------------
The equivalent load depends on the bearing through Fa/C0, so selection is a
scan of the catalog in order of increasing C10 (Shigley Example 11-5 style):

1. ``L_D = 60 n h``; ``x_D = L_D / L_R``.
2. For each candidate: ``Fe = X V Fr + Y Fa`` using *its* C0 (Table 11-1).
3. Required ``C10 = a_f Fe [x_D / (x0 + (theta - x0)(ln 1/R)^(1/b))]^(1/3)``.
4. The first candidate whose catalog C10 meets its own requirement is chosen.

Tapered-roller pair
-------------------
1. Assume K = 1.5 for both bearings, get FeA / FeB from the Timken induced-
   thrust equations.
2. Each bearing gets reliability ``sqrt(R_set)`` so the pair meets R_set
   (independent failures: R_set = R_A R_B).
3. Pick the smallest bearing meeting each requirement (a = 10/3, Timken
   Weibull parameters, L_R = 90e6 rev).
4. If the chosen bearings' K differ from the assumed values, repeat with the
   actual K until the selection no longer changes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .catalog import BallBearing, TaperedBearing, load_ball_catalog, load_tapered_catalog
from .life import BALL, ROLLER, l10_revolutions, revolutions_from_hours
from .loads import AxialLoadOutOfRange, BallLoadFactors, TaperedPairLoads, ball_equivalent_load, tapered_equivalent_loads
from .report import Step, format_steps, g
from .weibull import MANUFACTURER_1, TIMKEN, WeibullParams, reliability_denominator, reliability_for_rating, required_c10


class NoSuitableBearing(RuntimeError):
    """No bearing in the catalog satisfies the requirement."""


def _design_life_steps(life_hours: float, rpm: float, params: WeibullParams, reliability: float,
                       approximate: bool) -> tuple[float, float, float, list[Step]]:
    life_rev = revolutions_from_hours(life_hours, rpm)
    x_d = life_rev / params.rating_life_rev
    denom = reliability_denominator(reliability, params, approximate)
    term = "(1 - R)" if approximate else "(ln 1/R)"
    steps = [
        Step("Design life", f"L_D = 60 n h = 60 * {g(rpm)} * {g(life_hours)} = {g(life_rev)} rev"),
        Step("Life multiple", f"x_D = L_D / L_R = {g(life_rev)} / {g(params.rating_life_rev)} = {x_d:.4g}"),
        Step(
            "Weibull term",
            f"x0 + (theta - x0) {term}^(1/b) = {params.x0:g} + {params.theta - params.x0:.4g} * "
            f"{term.replace('R', f'{reliability:.6g}')}^(1/{params.b:g}) = {denom:.5f}",
        ),
    ]
    return life_rev, x_d, denom, steps


@dataclass
class BallSelection:
    """Result of :func:`select_ball_bearing`. Forces in newtons."""

    bearing: BallBearing
    load: BallLoadFactors
    life_rev: float
    x_d: float
    application_factor: float
    required_c10_n: float
    reliability_goal: float
    reliability_achieved: float
    l10_hours: float
    rejected: list[tuple[BallBearing, str]] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)

    def report(self) -> str:
        """Multi-line human-readable report."""
        head = f"Selected deep-groove ball bearing: {self.bearing}"
        return f"{head}\n{format_steps(self.steps)}"


def select_ball_bearing(
    fr: float,
    fa: float,
    life_hours: float,
    rpm: float,
    reliability: float,
    af: float = 1.0,
    v: float = 1.0,
    catalog: list[BallBearing] | None = None,
    params: WeibullParams = MANUFACTURER_1,
    min_bore_mm: float = 0.0,
    approximate: bool = False,
) -> BallSelection:
    """Select the smallest-rated deep-groove ball bearing for a combined load.

    Parameters
    ----------
    fr, fa:
        Radial and thrust loads in newtons.
    life_hours, rpm:
        Design life and shaft speed.
    reliability:
        Reliability goal for this bearing.
    af:
        Application factor (Shigley Table 11-5 gives typical values 1.0-3.0).
    v:
        Rotation factor (1.0 inner ring rotating).
    catalog:
        Candidate bearings; defaults to the Shigley Table 11-2 02-series.
    params:
        Weibull parameters matching the catalog's rating basis.
    min_bore_mm:
        Skip bearings with a smaller bore (e.g. the shaft diameter at the seat).
    approximate:
        Use Shigley's ``(1 - R)`` approximation in the Weibull term.
    """
    if catalog is None:
        catalog = load_ball_catalog()
    life_rev, x_d, denom, steps = _design_life_steps(life_hours, rpm, params, reliability, approximate)
    factor = (x_d / denom) ** (1.0 / BALL)
    steps.append(Step("Life/reliability multiplier", f"[x_D / term]^(1/a) = [{x_d:.4g} / {denom:.5f}]^(1/3) = {factor:.4f}"))

    rejected: list[tuple[BallBearing, str]] = []
    candidates = sorted((b for b in catalog if b.bore_mm >= min_bore_mm), key=lambda b: (b.c10_n, b.bore_mm))
    if not candidates:
        raise NoSuitableBearing(f"no catalog bearing has bore >= {min_bore_mm} mm")

    for b in candidates:
        try:
            ld = ball_equivalent_load(fr, fa, b.c0_n, v)
        except AxialLoadOutOfRange as exc:
            rejected.append((b, str(exc)))
            steps.append(Step(f"Try {b.designation}", f"rejected: {exc}"))
            continue
        req = required_c10(ld.equivalent_load, x_d, reliability, BALL, params, af, approximate)
        if b.c10_n >= req:
            r_ach = reliability_for_rating(b.c10_n, ld.equivalent_load, x_d, BALL, params, af)
            l10_h = l10_revolutions(b.c10_n, af * ld.equivalent_load, BALL, params.rating_life_rev) / (60.0 * rpm)
            steps.append(Step(f"Try {b.designation}", ld.explain()))
            steps.append(Step(
                "Required rating",
                f"C10 = a_f Fe * multiplier = {af:g} * {ld.equivalent_load:.1f} * {factor:.4f} = {req / 1000:.2f} kN "
                f"<= catalog {b.c10_n / 1000:.2f} kN  -> OK",
            ))
            steps.append(Step("Achieved reliability", f"R = {r_ach:.4f} (goal {reliability:g})"))
            steps.append(Step("L10 life at a_f Fe", f"(C10 / a_f Fe)^3 * L_R / (60 n) = {g(l10_h)} h"))
            return BallSelection(
                bearing=b, load=ld, life_rev=life_rev, x_d=x_d, application_factor=af,
                required_c10_n=req, reliability_goal=reliability, reliability_achieved=r_ach,
                l10_hours=l10_h, rejected=rejected, steps=steps,
            )
        reason = f"needs C10 = {req / 1000:.2f} kN > catalog {b.c10_n / 1000:.2f} kN (Fe = {ld.equivalent_load:.1f} N)"
        rejected.append((b, reason))
        steps.append(Step(f"Try {b.designation}", f"rejected: {reason}"))

    raise NoSuitableBearing(
        "no bearing in the catalog is large enough; consider a heavier series, a roller bearing, "
        "or relaxing life/reliability"
    )


@dataclass
class TaperedPairSelection:
    """Result of :func:`select_tapered_pair`. Forces in newtons."""

    bearing_a: TaperedBearing
    bearing_b: TaperedBearing
    loads: TaperedPairLoads
    life_rev: float
    x_d: float
    application_factor: float
    reliability_each_goal: float
    required_a_n: float
    required_b_n: float
    reliability_a: float
    reliability_b: float
    iterations: int
    steps: list[Step] = field(default_factory=list)

    @property
    def reliability_set(self) -> float:
        """Reliability of the pair, R_A * R_B (independent failures)."""
        return self.reliability_a * self.reliability_b

    def report(self) -> str:
        head = f"Selected tapered-roller pair:\n  A: {self.bearing_a}\n  B: {self.bearing_b}"
        return f"{head}\n{format_steps(self.steps)}"


def _smallest(catalog: list[TaperedBearing], need: float, min_bore_mm: float) -> TaperedBearing | None:
    for b in catalog:
        if b.bore_mm >= min_bore_mm and b.c_n >= need:
            return b
    return None


def select_tapered_pair(
    fr_a: float,
    fr_b: float,
    fae: float,
    life_hours: float,
    rpm: float,
    reliability_set: float,
    af: float = 1.0,
    catalog: list[TaperedBearing] | None = None,
    params: WeibullParams = TIMKEN,
    k_initial: float = 1.5,
    min_bore_mm: float = 0.0,
    max_iter: int = 10,
) -> TaperedPairSelection:
    """Select a pair of tapered-roller bearings A and B (Timken method, Shigley sec. 11-9).

    Label the bearings so that a positive ``fae`` (external thrust, N) is
    resisted by bearing A. ``reliability_set`` is the goal for the *pair*; each
    bearing is designed for ``sqrt(reliability_set)``.
    """
    if catalog is None:
        catalog = load_tapered_catalog()
    catalog = sorted(catalog, key=lambda b: (b.c_n, b.bore_mm))
    if not 0.0 < reliability_set < 1.0:
        raise ValueError("reliability_set must be strictly between 0 and 1")
    r_each = math.sqrt(reliability_set)

    life_rev, x_d, denom, steps = _design_life_steps(life_hours, rpm, params, r_each, approximate=False)
    steps.insert(0, Step("Reliability split", f"R_each = sqrt(R_set) = sqrt({g(reliability_set)}) = {r_each:.5f}"))
    factor = (x_d / denom) ** (1.0 / ROLLER)
    steps.append(Step("Life/reliability multiplier", f"[x_D / term]^(3/10) = [{x_d:.4g} / {denom:.5f}]^0.3 = {factor:.4f}"))

    k_a = k_b = k_initial
    for it in range(1, max_iter + 1):
        loads = tapered_equivalent_loads(fr_a, fr_b, fae, k_a, k_b)
        req_a = required_c10(loads.fe_a, x_d, r_each, ROLLER, params, af)
        req_b = required_c10(loads.fe_b, x_d, r_each, ROLLER, params, af)
        steps.append(Step(f"Iteration {it}", f"K_A = {k_a:.2f}, K_B = {k_b:.2f}"))
        steps.extend(Step("  loads", line) for line in loads.explain())
        steps.append(Step(
            "  required ratings",
            f"C_A = {af:g}*{loads.fe_a:.1f}*{factor:.4f} = {req_a / 1000:.2f} kN, "
            f"C_B = {af:g}*{loads.fe_b:.1f}*{factor:.4f} = {req_b / 1000:.2f} kN",
        ))
        bear_a = _smallest(catalog, req_a, min_bore_mm)
        bear_b = _smallest(catalog, req_b, min_bore_mm)
        if bear_a is None or bear_b is None:
            which = "A" if bear_a is None else "B"
            raise NoSuitableBearing(f"no tapered bearing in the catalog is large enough for bearing {which}")
        steps.append(Step("  smallest adequate", f"A -> {bear_a.designation}, B -> {bear_b.designation}"))
        if math.isclose(bear_a.k, k_a) and math.isclose(bear_b.k, k_b):
            ra = reliability_for_rating(bear_a.c_n, loads.fe_a, x_d, ROLLER, params, af)
            rb = reliability_for_rating(bear_b.c_n, loads.fe_b, x_d, ROLLER, params, af)
            steps.append(Step("Converged", "selected bearings' K equal the K used for the loads"))
            steps.append(Step("Achieved reliability", f"R_A = {ra:.4f}, R_B = {rb:.4f}, R_set = {ra * rb:.4f} "
                              f"(goal {g(reliability_set)})"))
            return TaperedPairSelection(
                bearing_a=bear_a, bearing_b=bear_b, loads=loads, life_rev=life_rev, x_d=x_d,
                application_factor=af, reliability_each_goal=r_each, required_a_n=req_a, required_b_n=req_b,
                reliability_a=ra, reliability_b=rb, iterations=it, steps=steps,
            )
        k_a, k_b = bear_a.k, bear_b.k

    raise NoSuitableBearing(f"tapered selection did not converge in {max_iter} iterations (K values oscillating)")
