import subprocess
import sys
from pathlib import Path

import pytest

from bearing_life.case import run_case
from bearing_life.catalog import load_ball_catalog
from bearing_life.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "helical_reducer.toml"


def test_cli_c10_reproduces_example_11_3(capsys):
    rc = main(["c10", "--load", "413", "--af", "1.2", "--life-hours", "30000", "--rpm", "300",
               "--reliability", "0.99", "--approx"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "C10 = 6696" in out.splitlines()[0]


def test_cli_c10_requires_one_life_spec(capsys):
    with pytest.raises(SystemExit):
        main(["c10", "--load", "1"])


def test_cli_life(capsys):
    assert main(["life", "--c10", "7900", "--load", "890.8", "--rpm", "720", "--life-hours", "16150"]) == 0
    out = capsys.readouterr().out
    assert "h at 720 rev/min" in out
    # Running exactly to L10 -> ~90 % (Manufacturer 1's Weibull fit gives 0.899, not exactly 0.900).
    r = float(out.rsplit("R = ", 1)[1].split()[0])
    assert r == pytest.approx(0.90, abs=0.002)


def test_cli_select_ball_and_tapered(capsys):
    assert main(["select-ball", "--fr", "950", "--fa", "480", "--life-hours", "25000", "--rpm", "1750",
                 "--reliability", "0.95", "--af", "1.2"]) == 0
    assert "Selected deep-groove" in capsys.readouterr().out
    assert main(["select-tapered", "--fr-a", "5200", "--fr-b", "3100", "--fae", "2050", "--life-hours", "25000",
                 "--rpm", "525", "--reliability", "0.98"]) == 0
    assert "Selected tapered-roller pair" in capsys.readouterr().out


def test_cli_reports_errors_cleanly(capsys):
    rc = main(["select-ball", "--fr", "1e6", "--life-hours", "1e5", "--rpm", "3000", "--reliability", "0.99"])
    assert rc == 2
    assert capsys.readouterr().err.startswith("error:")


def test_cli_catalog(capsys):
    assert main(["catalog", "ball"]) == 0
    assert "02-10" in capsys.readouterr().out


def test_python_dash_m_entry_point():
    proc = subprocess.run([sys.executable, "-m", "bearing_life", "run", str(EXAMPLE)],
                          capture_output=True, text=True, check=True)
    assert "Helical reducer" in proc.stdout


def test_example_case_runs():
    res = run_case(EXAMPLE)
    assert len(res.ball) == 1 and len(res.tapered) == 1
    _, ball = res.ball[0]
    assert ball.bearing.bore_mm >= 25 and ball.reliability_achieved >= 0.95
    _, pair = res.tapered[0]
    assert pair.reliability_set >= 0.98


def test_case_rejects_unknown_and_missing_keys(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text('[[ball]]\nfr = 1\nlife_hours = 1\nrpm = 1\nreliability = 0.9\ntypo = 3\n')
    with pytest.raises(ValueError, match="unknown key"):
        run_case(bad)
    bad.write_text('[[ball]]\nfr = 1\n')
    with pytest.raises(ValueError, match="missing required"):
        run_case(bad)
    bad.write_text('name = "empty"\n')
    with pytest.raises(ValueError, match="no \\[\\[ball\\]\\]"):
        run_case(bad)


def test_case_with_custom_catalog_relative_path(tmp_path):
    (tmp_path / "cat.csv").write_text(
        "# my catalog\ndesignation,bore_mm,od_mm,width_mm,C10_kN,C0_kN\nX1,20,47,14,99,50\n"
    )
    (tmp_path / "c.toml").write_text(
        '[[ball]]\nfr = 1000\nlife_hours = 1000\nrpm = 100\nreliability = 0.9\ncatalog = "cat.csv"\n'
    )
    assert run_case(tmp_path / "c.toml").ball[0][1].bearing.designation == "X1"


def test_bad_catalog_columns(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("designation,bore\nA,1\n")
    with pytest.raises(ValueError, match="missing column"):
        load_ball_catalog(p)
