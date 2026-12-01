"""Command-line interface: ``python -m bearing_life <command> ...``.

Commands
--------
``c10``             Required catalog rating for a known equivalent load (any force units).
``life``            L10 life of a bearing with a given rating and load.
``select-ball``     Pick a deep-groove ball bearing for Fr + Fa (newtons).
``select-tapered``  Pick a tapered-roller pair (newtons).
``run``             Run every position in a TOML design case (see ``examples/``).
``catalog``         List a built-in or user catalog.
"""

from __future__ import annotations

import argparse
import sys

from .case import run_case
from .catalog import load_ball_catalog, load_tapered_catalog
from .life import l10_revolutions, life_exponent, revolutions_from_hours
from .loads import AxialLoadOutOfRange
from .report import Step, format_steps, g
from .selection import NoSuitableBearing, select_ball_bearing, select_tapered_pair
from .weibull import MANUFACTURER_1, TIMKEN, reliability_denominator, reliability_for_rating, required_c10

WEIBULL = {"mfr1": MANUFACTURER_1, "timken": TIMKEN}


def _cmd_c10(ns: argparse.Namespace) -> int:
    params = WEIBULL[ns.weibull]
    a = life_exponent(ns.kind)
    if (ns.life_hours is None) == (ns.life_rev is None):
        raise SystemExit("error: give exactly one of --life-hours (with --rpm) or --life-rev")
    if ns.life_hours is not None:
        if ns.rpm is None:
            raise SystemExit("error: --life-hours needs --rpm")
        life_rev = revolutions_from_hours(ns.life_hours, ns.rpm)
        life_txt = f"L_D = 60 * {g(ns.rpm)} * {g(ns.life_hours)} = {g(life_rev)} rev"
    else:
        life_rev = ns.life_rev
        life_txt = f"L_D = {g(life_rev)} rev"
    x_d = life_rev / params.rating_life_rev
    denom = reliability_denominator(ns.reliability, params, ns.approx)
    c10 = required_c10(ns.load, x_d, ns.reliability, a, params, ns.af, ns.approx)
    term = "(1 - R)" if ns.approx else "(ln 1/R)"
    steps = [
        Step("Weibull basis", params.name),
        Step("Design life", life_txt),
        Step("Life multiple", f"x_D = {g(life_rev)} / {g(params.rating_life_rev)} = {x_d:.4g}"),
        Step("Weibull term", f"x0 + (theta - x0) {term}^(1/b) = {denom:.5f}"),
        Step("Required rating", f"C10 = a_f F_D [x_D / term]^(1/a) = {ns.af:g} * {g(ns.load)} * "
                                f"[{x_d:.4g} / {denom:.5f}]^(1/{a:.4g}) = {c10:.1f}"),
    ]
    print(f"Required catalog rating C10 = {c10:.1f} (same force units as --load)")
    print(format_steps(steps))
    return 0


def _cmd_life(ns: argparse.Namespace) -> int:
    params = WEIBULL[ns.weibull]
    a = life_exponent(ns.kind)
    rev = l10_revolutions(ns.c10, ns.af * ns.load, a, params.rating_life_rev)
    print(f"L10 = L_R (C10 / a_f P)^a = {g(params.rating_life_rev)} * ({g(ns.c10)} / {g(ns.af * ns.load)})^{a:.4g} "
          f"= {g(rev)} rev")
    if ns.rpm:
        print(f"    = {g(rev / (60 * ns.rpm))} h at {g(ns.rpm)} rev/min")
        if ns.life_hours:
            x_d = revolutions_from_hours(ns.life_hours, ns.rpm) / params.rating_life_rev
            r = reliability_for_rating(ns.c10, ns.load, x_d, a, params, ns.af)
            print(f"Reliability for {g(ns.life_hours)} h: R = {r:.4f}")
    return 0


def _cmd_select_ball(ns: argparse.Namespace) -> int:
    cat = load_ball_catalog(ns.catalog)
    sel = select_ball_bearing(ns.fr, ns.fa, ns.life_hours, ns.rpm, ns.reliability, ns.af, ns.v, cat,
                              min_bore_mm=ns.min_bore)
    print(sel.report())
    return 0


def _cmd_select_tapered(ns: argparse.Namespace) -> int:
    cat = load_tapered_catalog(ns.catalog)
    sel = select_tapered_pair(ns.fr_a, ns.fr_b, ns.fae, ns.life_hours, ns.rpm, ns.reliability, ns.af, cat,
                              min_bore_mm=ns.min_bore)
    print(sel.report())
    return 0


def _cmd_run(ns: argparse.Namespace) -> int:
    print(run_case(ns.case).report())
    return 0


def _cmd_catalog(ns: argparse.Namespace) -> int:
    if ns.kind == "ball":
        for b in load_ball_catalog(ns.catalog):
            print(b)
    else:
        for t in load_tapered_catalog(ns.catalog):
            print(t)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bearing_life",
        description="Rolling-contact bearing selection (Shigley ch. 11): life, reliability, catalog choice.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("c10", help="required catalog rating for a design load, life and reliability")
    c.add_argument("--load", type=float, required=True, help="design (equivalent radial) load F_D, any units")
    c.add_argument("--life-hours", type=float, help="design life in hours (needs --rpm)")
    c.add_argument("--life-rev", type=float, help="design life in revolutions")
    c.add_argument("--rpm", type=float, help="shaft speed, rev/min")
    c.add_argument("--reliability", type=float, default=0.90, help="reliability goal R (default 0.90)")
    c.add_argument("--kind", choices=["ball", "roller"], default="ball")
    c.add_argument("--af", type=float, default=1.0, help="application factor a_f (default 1.0)")
    c.add_argument("--weibull", choices=sorted(WEIBULL), default="mfr1", help="catalog rating basis")
    c.add_argument("--approx", action="store_true", help="use (1-R) instead of ln(1/R), as textbook examples do")
    c.set_defaults(func=_cmd_c10)

    lf = sub.add_parser("life", help="L10 life (and reliability) of a bearing with a known rating")
    lf.add_argument("--c10", type=float, required=True, help="catalog rating, same units as --load")
    lf.add_argument("--load", type=float, required=True, help="equivalent radial load")
    lf.add_argument("--kind", choices=["ball", "roller"], default="ball")
    lf.add_argument("--af", type=float, default=1.0)
    lf.add_argument("--rpm", type=float)
    lf.add_argument("--life-hours", type=float, help="report reliability of reaching this life (needs --rpm)")
    lf.add_argument("--weibull", choices=sorted(WEIBULL), default="mfr1")
    lf.set_defaults(func=_cmd_life)

    sb = sub.add_parser("select-ball", help="select a deep-groove ball bearing (loads in N)")
    sb.add_argument("--fr", type=float, required=True, help="radial load, N")
    sb.add_argument("--fa", type=float, default=0.0, help="thrust load, N")
    sb.add_argument("--life-hours", type=float, required=True)
    sb.add_argument("--rpm", type=float, required=True)
    sb.add_argument("--reliability", type=float, required=True)
    sb.add_argument("--af", type=float, default=1.0)
    sb.add_argument("--v", type=float, default=1.0, help="rotation factor V (default 1)")
    sb.add_argument("--min-bore", type=float, default=0.0, help="minimum bore, mm")
    sb.add_argument("--catalog", help="CSV catalog (default: Shigley Table 11-2 02-series)")
    sb.set_defaults(func=_cmd_select_ball)

    st = sub.add_parser("select-tapered", help="select a tapered-roller pair (loads in N)")
    st.add_argument("--fr-a", type=float, required=True, help="radial load on bearing A, N")
    st.add_argument("--fr-b", type=float, required=True, help="radial load on bearing B, N")
    st.add_argument("--fae", type=float, required=True, help="external thrust, N (+ = resisted by A)")
    st.add_argument("--life-hours", type=float, required=True)
    st.add_argument("--rpm", type=float, required=True)
    st.add_argument("--reliability", type=float, required=True, help="reliability goal for the pair")
    st.add_argument("--af", type=float, default=1.0)
    st.add_argument("--min-bore", type=float, default=0.0, help="minimum bore, mm")
    st.add_argument("--catalog", help="CSV catalog (default: illustrative built-in list)")
    st.set_defaults(func=_cmd_select_tapered)

    r = sub.add_parser("run", help="run a TOML design case")
    r.add_argument("case", help="path to a .toml case file")
    r.set_defaults(func=_cmd_run)

    cg = sub.add_parser("catalog", help="list a catalog")
    cg.add_argument("kind", choices=["ball", "tapered"])
    cg.add_argument("--catalog", help="CSV file instead of the built-in list")
    cg.set_defaults(func=_cmd_catalog)
    return p


def main(argv: list[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    try:
        return ns.func(ns)
    except (ValueError, NoSuitableBearing, AxialLoadOutOfRange, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
