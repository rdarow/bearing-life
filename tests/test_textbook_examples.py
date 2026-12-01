"""Worked examples from Shigley's Mechanical Engineering Design, ch. 11, checked against published answers.

Example numbers are from the 10th edition; the same problems appear in the
11th edition (example numbers may shift by edition). Units are lbf as in the book.
"""

import pytest

from bearing_life import (
    BALL,
    MANUFACTURER_1,
    ball_equivalent_load,
    l10_revolutions,
    required_c10,
    revolutions_from_hours,
)
from bearing_life.life import c10_for_l10


def test_example_11_1_catalog_rating_at_l10():
    """400 lbf, 5000 h at 1725 rev/min, R = 0.90, L_R = 1e6 rev -> C10 = 3211 lbf (14.3 kN)."""
    life = revolutions_from_hours(5000, 1725)
    c10 = c10_for_l10(400, life, BALL, rating_life_rev=1e6)
    assert c10 == pytest.approx(3211, abs=1)


def test_example_11_3_weibull_c10_published_answer():
    """a_f = 1.2, F_D = 413 lbf, 30 kh at 300 rev/min, R = 0.99, Manufacturer 1 -> C10 = 6696 lbf.

    The book evaluates the (1 - R) approximation of the Weibull term.
    """
    x_d = revolutions_from_hours(30_000, 300) / 1e6
    assert x_d == pytest.approx(540)
    c10 = required_c10(413, x_d, 0.99, BALL, MANUFACTURER_1, af=1.2, approximate=True)
    assert c10 == pytest.approx(6696, abs=2)


def test_example_11_3_exact_log_form_is_within_a_fraction_of_a_percent():
    """The exact ln(1/R) form differs from the published answer by < 0.2 % at R = 0.99."""
    x_d = 540
    exact = required_c10(413, x_d, 0.99, BALL, MANUFACTURER_1, af=1.2)
    assert exact == pytest.approx(6696, rel=2e-3)
    assert exact < 6696  # ln(1/R) > 1 - R, so the exact denominator is larger


def test_example_11_4_equivalent_load_and_life():
    """Fa = 400 lbf, Fr = 500 lbf, C0 = 4450 lbf, C10 = 7900 lbf, 720 rev/min.

    Book: e = 0.285, Y2 = 1.527, Fe = 890.8 lbf, L10 ~= 16 150 h.
    """
    ld = ball_equivalent_load(fr=500, fa=400, c0=4450, v=1.0)
    assert ld.e == pytest.approx(0.285, abs=1e-3)
    assert ld.thrust_governs
    assert ld.x == 0.56
    assert ld.y == pytest.approx(1.527, abs=1e-3)
    assert ld.equivalent_load == pytest.approx(890.8, abs=0.5)
    hours = l10_revolutions(7900, ld.equivalent_load, BALL) / (60 * 720)
    assert hours == pytest.approx(16_150, rel=5e-3)
