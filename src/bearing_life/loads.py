"""Equivalent radial load for combined radial + thrust loading (Shigley 11th ed., sec. 11-6, 11-9).

Deep-groove ball bearings
-------------------------
Shigley eq. (11-12)::

    Fe = X_i V Fr + Y_i Fa

where V is the rotation factor (1 when the inner ring rotates; Shigley's
11th edition drops V by setting it to 1, older editions use 1.2 for a rotating
outer ring). The factors come from Table 11-1 (after ISO 281 / ANSI-ABMA 9),
indexed by Fa / C0:

* if ``Fa / (V Fr) <= e``: X1 = 1,    Y1 = 0
* if ``Fa / (V Fr) >  e``: X2 = 0.56, Y2 from the table

Values between table rows are linearly interpolated, which is how the book's
Example 11-4 handles them.

Tapered-roller pairs (Timken method)
------------------------------------
A radial load on a tapered-roller bearing induces a thrust ``Fi = 0.47 Fr / K``
(Shigley eq. 11-15) where K is the ratio of radial to thrust rating (~1.5 for
radial bearings, ~0.75 for steep-angle bearings). For an indirect- or
direct-mounted pair with external thrust Fae acting so that bearing A resists
it (Shigley eq. 11-19)::

    if  0.47 FrA / KA  <=  0.47 FrB / KB + Fae:
        FeA = 0.4 FrA + KA (0.47 FrB / KB + Fae),   FeB = FrB
    else:
        FeB = 0.4 FrB + KB (0.47 FrA / KA - Fae),   FeA = FrA

and if either Fe comes out smaller than that bearing's Fr, Fr is used.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# Shigley Table 11-1: equivalent radial load factors for ball bearings.
FA_C0 = np.array([0.014, 0.021, 0.028, 0.042, 0.056, 0.070, 0.084, 0.110, 0.17, 0.28, 0.42, 0.56])
E_TABLE = np.array([0.19, 0.21, 0.22, 0.24, 0.26, 0.27, 0.28, 0.30, 0.34, 0.38, 0.42, 0.44])
Y2_TABLE = np.array([2.30, 2.15, 1.99, 1.85, 1.71, 1.63, 1.55, 1.45, 1.31, 1.15, 1.04, 1.00])
X2 = 0.56

TAPERED_INDUCED_COEFF = 0.47
TAPERED_RADIAL_COEFF = 0.4


class AxialLoadOutOfRange(ValueError):
    """Fa / C0 exceeds the last row of Table 11-1 — thrust too large for this bearing."""


@dataclass(frozen=True)
class BallLoadFactors:
    """Result of an equivalent-load calculation for a deep-groove ball bearing."""

    fr: float
    fa: float
    c0: float
    v: float
    fa_c0: float
    e: float
    x: float
    y: float
    equivalent_load: float
    thrust_governs: bool
    clamped_low: bool

    def explain(self) -> str:
        """One-line explanation of which branch of Table 11-1 was used."""
        ratio = self.fa / (self.v * self.fr) if self.fr > 0 else float("inf")
        note = " (Fa/C0 below table; first row used)" if self.clamped_low else ""
        if self.fa == 0:
            return f"Fa = 0 -> X = 1, Y = 0, Fe = V Fr = {self.equivalent_load:.1f}"
        cmp = ">" if self.thrust_governs else "<="
        return (
            f"Fa/C0 = {self.fa_c0:.4f}{note} -> e = {self.e:.3f}; "
            f"Fa/(V Fr) = {ratio:.3f} {cmp} e -> X = {self.x:.2f}, Y = {self.y:.3f}; "
            f"Fe = {self.x:.2f}*{self.v:g}*{self.fr:.1f} + {self.y:.3f}*{self.fa:.1f} = {self.equivalent_load:.1f}"
        )


def ball_factors_from_table(fa_c0: float) -> tuple[float, float, bool]:
    """Interpolate Table 11-1: return ``(e, Y2, clamped_low)`` for a given Fa/C0.

    Below the first row (Fa/C0 < 0.014) the first row is used, which is
    conservative (largest Y2). Above the last row (0.56) the table gives no
    data; :class:`AxialLoadOutOfRange` is raised.
    """
    if fa_c0 < 0:
        raise ValueError("Fa/C0 must be non-negative")
    if fa_c0 > FA_C0[-1] + 1e-12:
        raise AxialLoadOutOfRange(
            f"Fa/C0 = {fa_c0:.3f} exceeds the Table 11-1 limit of {FA_C0[-1]:.2f}; "
            "the thrust is too large for this bearing"
        )
    clamped = fa_c0 < FA_C0[0]
    x = max(fa_c0, FA_C0[0])
    return float(np.interp(x, FA_C0, E_TABLE)), float(np.interp(x, FA_C0, Y2_TABLE)), clamped


def ball_equivalent_load(fr: float, fa: float, c0: float, v: float = 1.0) -> BallLoadFactors:
    """Equivalent radial load ``Fe = X V Fr + Y Fa`` for a deep-groove ball bearing.

    Parameters
    ----------
    fr, fa:
        Radial and axial (thrust) loads, same units as ``c0``.
    c0:
        Static load rating of the candidate bearing (Fa/C0 indexes Table 11-1,
        so the equivalent load depends on which bearing is being considered).
    v:
        Rotation factor; 1.0 for rotating inner ring.
    """
    if fr < 0 or fa < 0:
        raise ValueError("loads must be non-negative")
    if fr == 0 and fa == 0:
        raise ValueError("at least one of fr, fa must be positive")
    if c0 <= 0 or v <= 0:
        raise ValueError("c0 and v must be positive")

    fa_c0 = fa / c0
    if fa == 0:
        e, _, clamped = ball_factors_from_table(FA_C0[0])
        return BallLoadFactors(fr, fa, c0, v, 0.0, e, 1.0, 0.0, v * fr, False, False)

    e, y2, clamped = ball_factors_from_table(fa_c0)
    thrust_governs = fr == 0 or fa / (v * fr) > e
    x, y = (X2, y2) if thrust_governs else (1.0, 0.0)
    fe = x * v * fr + y * fa
    return BallLoadFactors(fr, fa, c0, v, fa_c0, e, x, y, fe, thrust_governs, clamped)


@dataclass(frozen=True)
class TaperedPairLoads:
    """Equivalent radial loads for a pair of tapered-roller bearings (Timken method)."""

    fr_a: float
    fr_b: float
    fae: float
    k_a: float
    k_b: float
    fi_a: float
    fi_b: float
    fe_a: float
    fe_b: float
    loaded_bearing: str  # "A" or "B": which bearing carries the net thrust

    def explain(self) -> list[str]:
        """Lines showing the induced thrusts, the governing case, and both Fe values."""
        # R = bearing that resists the external thrust, O = the other one.
        if self.fae >= 0:
            r, o = ("A", self.fr_a, self.k_a, self.fi_a), ("B", self.fr_b, self.k_b, self.fi_b)
        else:
            r, o = ("B", self.fr_b, self.k_b, self.fi_b), ("A", self.fr_a, self.k_a, self.fi_a)
        fae = abs(self.fae)
        (rn, frr, kr, fir), (on, fro, ko, fio) = r, o
        lines = [
            f"Induced thrusts Fi = 0.47 Fr / K: FiA = 0.47*{self.fr_a:.1f}/{self.k_a:.2f} = "
            f"{self.fi_a:.1f}, FiB = 0.47*{self.fr_b:.1f}/{self.k_b:.2f} = {self.fi_b:.1f}; "
            f"external thrust |Fae| = {fae:.1f} resisted by bearing {rn}",
        ]
        if self.loaded_bearing == rn:
            lines.append(
                f"Fi{rn} = {fir:.1f} <= Fi{on} + Fae = {fio + fae:.1f} -> bearing {rn} carries the thrust: "
                f"Fe{rn} = 0.4*{frr:.1f} + {kr:.2f}*{fio + fae:.1f} = "
                f"{TAPERED_RADIAL_COEFF * frr + kr * (fio + fae):.1f}, Fe{on} = Fr{on}"
            )
        else:
            lines.append(
                f"Fi{rn} = {fir:.1f} > Fi{on} + Fae = {fio + fae:.1f} -> bearing {on} carries the thrust: "
                f"Fe{on} = 0.4*{fro:.1f} + {ko:.2f}*{fir - fae:.1f} = "
                f"{TAPERED_RADIAL_COEFF * fro + ko * (fir - fae):.1f}, Fe{rn} = Fr{rn}"
            )
        lines.append(f"Apply Fe >= Fr: FeA = {self.fe_a:.1f}, FeB = {self.fe_b:.1f}")
        return lines


def tapered_equivalent_loads(
    fr_a: float, fr_b: float, fae: float, k_a: float = 1.5, k_b: float = 1.5
) -> TaperedPairLoads:
    """Equivalent radial loads on a tapered-roller pair (Shigley eq. 11-19).

    Label the bearings so that a *positive* ``fae`` is resisted by bearing A.
    A negative ``fae`` is handled by swapping the roles of A and B internally;
    the returned values always refer to the caller's A and B.
    """
    if fr_a < 0 or fr_b < 0:
        raise ValueError("radial loads must be non-negative")
    if k_a <= 0 or k_b <= 0:
        raise ValueError("K factors must be positive")

    if fae < 0:
        swapped = tapered_equivalent_loads(fr_b, fr_a, -fae, k_b, k_a)
        return TaperedPairLoads(
            fr_a=fr_a, fr_b=fr_b, fae=fae, k_a=k_a, k_b=k_b,
            fi_a=swapped.fi_b, fi_b=swapped.fi_a,
            fe_a=swapped.fe_b, fe_b=swapped.fe_a,
            loaded_bearing="A" if swapped.loaded_bearing == "B" else "B",
        )

    fi_a = TAPERED_INDUCED_COEFF * fr_a / k_a
    fi_b = TAPERED_INDUCED_COEFF * fr_b / k_b
    if fi_a <= fi_b + fae:
        fe_a = TAPERED_RADIAL_COEFF * fr_a + k_a * (fi_b + fae)
        fe_b = fr_b
        loaded = "A"
    else:
        fe_b = TAPERED_RADIAL_COEFF * fr_b + k_b * (fi_a - fae)
        fe_a = fr_a
        loaded = "B"
    return TaperedPairLoads(
        fr_a=fr_a, fr_b=fr_b, fae=fae, k_a=k_a, k_b=k_b,
        fi_a=fi_a, fi_b=fi_b,
        fe_a=max(fe_a, fr_a), fe_b=max(fe_b, fr_b),
        loaded_bearing=loaded,
    )
