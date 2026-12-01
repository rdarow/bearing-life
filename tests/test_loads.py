import pytest

from bearing_life import AxialLoadOutOfRange, ball_equivalent_load, ball_factors_from_table, tapered_equivalent_loads
from bearing_life.loads import E_TABLE, FA_C0, Y2_TABLE


def test_table_nodes_returned_exactly():
    for f, e, y in zip(FA_C0, E_TABLE, Y2_TABLE):
        e_i, y_i, clamped = ball_factors_from_table(float(f))
        assert (e_i, y_i, clamped) == (pytest.approx(e), pytest.approx(y), False)


def test_table_is_monotonic():
    assert all(a < b for a, b in zip(E_TABLE, E_TABLE[1:]))
    assert all(a > b for a, b in zip(Y2_TABLE, Y2_TABLE[1:]))


def test_below_table_clamps_to_first_row():
    e, y, clamped = ball_factors_from_table(0.001)
    assert clamped and e == 0.19 and y == 2.30


def test_above_table_raises():
    with pytest.raises(AxialLoadOutOfRange):
        ball_factors_from_table(0.6)


def test_small_thrust_uses_x1_y0():
    ld = ball_equivalent_load(fr=1000, fa=100, c0=10_000)
    assert not ld.thrust_governs
    assert (ld.x, ld.y) == (1.0, 0.0)
    assert ld.equivalent_load == 1000


def test_pure_radial_and_pure_thrust():
    assert ball_equivalent_load(1000, 0, 5000, v=1.2).equivalent_load == pytest.approx(1200)
    pure = ball_equivalent_load(0, 1000, 5000)  # Fa/C0 = 0.2
    assert pure.thrust_governs and pure.equivalent_load == pytest.approx(pure.y * 1000)


def test_explain_mentions_branch():
    assert "> e" in ball_equivalent_load(500, 400, 4450).explain()
    assert "<= e" in ball_equivalent_load(1000, 100, 10_000).explain()


@pytest.mark.parametrize("fr,fa,c0", [(-1, 0, 1), (0, 0, 1), (1, 1, 0)])
def test_ball_load_input_validation(fr, fa, c0):
    with pytest.raises(ValueError):
        ball_equivalent_load(fr, fa, c0)


# ---- tapered roller (Timken induced-thrust method) — hand-calculated cases ----


def test_tapered_bearing_a_carries_thrust():
    t = tapered_equivalent_loads(5200, 3100, 2050)
    assert t.fi_a == pytest.approx(0.47 * 5200 / 1.5)
    assert t.fi_b == pytest.approx(0.47 * 3100 / 1.5)
    assert t.loaded_bearing == "A"
    assert t.fe_a == pytest.approx(0.4 * 5200 + 1.5 * (0.47 * 3100 / 1.5 + 2050))  # 6612.0
    assert t.fe_a == pytest.approx(6612.0, abs=0.05)
    assert t.fe_b == 3100


def test_tapered_bearing_b_carries_thrust():
    t = tapered_equivalent_loads(8000, 1000, 500)
    assert t.loaded_bearing == "B"
    assert t.fe_b == pytest.approx(0.4 * 1000 + 1.5 * (0.47 * 8000 / 1.5 - 500))  # 3410
    assert t.fe_a == 8000


def test_tapered_fe_never_below_fr():
    t = tapered_equivalent_loads(1000, 1000, 0)
    # 0.4*1000 + 1.5*313.3 = 870 < 1000 -> Fr governs
    assert t.fe_a == 1000 and t.fe_b == 1000


def test_tapered_negative_thrust_is_mirror_image():
    t = tapered_equivalent_loads(4000, 2500, -1500, k_a=1.4, k_b=1.6)
    m = tapered_equivalent_loads(2500, 4000, 1500, k_a=1.6, k_b=1.4)
    assert (t.fe_a, t.fe_b) == pytest.approx((m.fe_b, m.fe_a))
    assert t.loaded_bearing == "B"
    assert any("resisted by bearing B" in line for line in t.explain())


def test_tapered_explain_lines():
    lines = tapered_equivalent_loads(5200, 3100, 2050).explain()
    assert len(lines) == 3 and "6612.0" in lines[1]
