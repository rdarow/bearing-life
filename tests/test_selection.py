import pytest

from bearing_life import (
    BALL,
    ROLLER,
    TIMKEN,
    BallBearing,
    NoSuitableBearing,
    ball_equivalent_load,
    load_ball_catalog,
    load_tapered_catalog,
    required_c10,
    select_ball_bearing,
    select_tapered_pair,
    tapered_equivalent_loads,
)


def test_ball_catalog_loaded_in_newtons_and_sorted():
    cat = load_ball_catalog()
    assert len(cat) == 20
    assert cat[0].designation == "02-10" and cat[0].c10_n == pytest.approx(5070)
    assert [b.c10_n for b in cat] == sorted(b.c10_n for b in cat)


def test_tapered_catalog_loaded():
    cat = load_tapered_catalog()
    assert all(b.k > 0 and b.c_n > 1000 for b in cat)


def test_ball_selection_picks_smallest_adequate():
    kw = dict(fr=950, fa=480, life_hours=25_000, rpm=1750, reliability=0.95, af=1.2)
    sel = select_ball_bearing(**kw)
    assert sel.bearing.c10_n >= sel.required_c10_n
    assert sel.reliability_achieved >= 0.95
    # the bearing just below it in the catalog must fail its own requirement
    cat = load_ball_catalog()
    prev = cat[cat.index(sel.bearing) - 1]
    fe = ball_equivalent_load(950, 480, prev.c0_n).equivalent_load
    assert prev.c10_n < required_c10(fe, sel.x_d, 0.95, BALL, af=1.2)
    assert sel.rejected and sel.rejected[-1][0] == prev


def test_ball_selection_respects_min_bore():
    sel = select_ball_bearing(100, 0, 1000, 100, 0.9, min_bore_mm=40)
    assert sel.bearing.bore_mm >= 40


def test_ball_selection_report_is_explanatory():
    text = select_ball_bearing(950, 480, 25_000, 1750, 0.95, af=1.2).report()
    for token in ("L_D = 60 n h", "x_D", "Weibull term", "Fe =", "Achieved reliability"):
        assert token in text


def test_ball_selection_raises_when_nothing_fits():
    with pytest.raises(NoSuitableBearing):
        select_ball_bearing(50_000, 0, 50_000, 3000, 0.99)


def test_ball_selection_skips_bearings_with_too_much_thrust():
    tiny = [BallBearing("small", 10, 30, 9, 50_000, 1_000), BallBearing("big", 20, 47, 14, 60_000, 20_000)]
    sel = select_ball_bearing(100, 800, 100, 100, 0.9, catalog=tiny)  # Fa/C0 = 0.8 for "small"
    assert sel.bearing.designation == "big"
    assert "Table 11-1" in sel.rejected[0][1]


def test_tapered_pair_selection_is_self_consistent():
    sel = select_tapered_pair(5200, 3100, 2050, 25_000, 525, 0.98, af=1.2, min_bore_mm=40)
    # loads must have been computed with the K of the bearings actually chosen
    again = tapered_equivalent_loads(5200, 3100, 2050, sel.bearing_a.k, sel.bearing_b.k)
    assert (again.fe_a, again.fe_b) == pytest.approx((sel.loads.fe_a, sel.loads.fe_b))
    r_each = 0.98 ** 0.5
    x_d = 25_000 * 525 * 60 / 90e6
    assert sel.bearing_a.c_n >= required_c10(again.fe_a, x_d, r_each, ROLLER, TIMKEN, af=1.2)
    assert sel.bearing_b.c_n >= required_c10(again.fe_b, x_d, r_each, ROLLER, TIMKEN, af=1.2)
    assert sel.reliability_set >= 0.98
    assert sel.bearing_a.bore_mm >= 40 and sel.bearing_b.bore_mm >= 40


def test_tapered_pair_raises_when_nothing_fits():
    with pytest.raises(NoSuitableBearing):
        select_tapered_pair(200_000, 1000, 0, 50_000, 1000, 0.99)


def test_tapered_pair_rejects_bad_reliability():
    with pytest.raises(ValueError):
        select_tapered_pair(1000, 1000, 0, 1000, 100, 1.0)
