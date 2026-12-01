import math

import pytest

from bearing_life import (
    BALL,
    MANUFACTURER_1,
    ROLLER,
    TIMKEN,
    WeibullParams,
    l10_revolutions,
    life_exponent,
    reliability_for_rating,
    required_c10,
    revolutions_from_hours,
)
from bearing_life.life import c10_for_l10
from bearing_life.weibull import reliability_denominator


def test_life_exponents():
    assert life_exponent("ball") == 3
    assert life_exponent("Roller") == pytest.approx(10 / 3)
    assert life_exponent("tapered") == ROLLER
    with pytest.raises(ValueError):
        life_exponent("plain")


def test_l10_and_inverse_round_trip():
    c = c10_for_l10(1000, 5e8, ROLLER, rating_life_rev=90e6)
    assert l10_revolutions(c, 1000, ROLLER, 90e6) == pytest.approx(5e8)


def test_l10_doubling_load_cuts_ball_life_by_eight():
    assert l10_revolutions(10, 1, BALL) / l10_revolutions(10, 2, BALL) == pytest.approx(8)


def test_revolutions_from_hours_rejects_nonpositive():
    assert revolutions_from_hours(1, 1) == 60
    with pytest.raises(ValueError):
        revolutions_from_hours(0, 100)


@pytest.mark.parametrize("params", [MANUFACTURER_1, TIMKEN])
def test_weibull_at_r_090_reproduces_rating_life(params):
    """At R = 0.90 the Weibull term should be ~1 (the catalog's L10 definition)."""
    assert reliability_denominator(0.90, params) == pytest.approx(1.0, abs=0.01)


def test_required_c10_matches_l10_shortcut_at_r_090():
    x_d = 500
    weibull = required_c10(1000, x_d, 0.90, BALL, MANUFACTURER_1)
    shortcut = c10_for_l10(1000, x_d * 1e6, BALL)
    assert weibull == pytest.approx(shortcut, rel=0.01)


@pytest.mark.parametrize("r", [0.5, 0.9, 0.95, 0.99, 0.999])
@pytest.mark.parametrize("params,a", [(MANUFACTURER_1, BALL), (TIMKEN, ROLLER)])
def test_reliability_round_trip(r, params, a):
    c = required_c10(2500, 123.0, r, a, params, af=1.3)
    assert reliability_for_rating(c, 2500, 123.0, a, params, af=1.3) == pytest.approx(r, abs=1e-12)


def test_higher_reliability_needs_bigger_bearing():
    cs = [required_c10(1000, 100, r, BALL) for r in (0.9, 0.95, 0.99, 0.999)]
    assert cs == sorted(cs)


def test_application_factor_scales_linearly():
    assert required_c10(1000, 100, 0.95, BALL, af=1.5) == pytest.approx(1.5 * required_c10(1000, 100, 0.95, BALL))


def test_oversized_bearing_has_reliability_one():
    # needed life multiple below x0 = 0.02 -> inside guaranteed life
    assert reliability_for_rating(1e9, 1.0, 1.0, BALL, MANUFACTURER_1) == 1.0


@pytest.mark.parametrize("bad", [0.0, 1.0, -0.1, 1.5])
def test_reliability_must_be_open_interval(bad):
    with pytest.raises(ValueError):
        required_c10(1000, 100, bad, BALL)


def test_weibull_params_validation():
    with pytest.raises(ValueError):
        WeibullParams(x0=1.0, theta=0.5, b=1.5, rating_life_rev=1e6)
    with pytest.raises(ValueError):
        WeibullParams(x0=0.0, theta=4.0, b=0.0, rating_life_rev=1e6)


def test_approximation_close_for_high_reliability_only():
    exact = reliability_denominator(0.99, MANUFACTURER_1)
    approx = reliability_denominator(0.99, MANUFACTURER_1, approximate=True)
    assert math.isclose(exact, approx, rel_tol=0.01)
    exact50 = reliability_denominator(0.5, MANUFACTURER_1)
    approx50 = reliability_denominator(0.5, MANUFACTURER_1, approximate=True)
    assert not math.isclose(exact50, approx50, rel_tol=0.1)
