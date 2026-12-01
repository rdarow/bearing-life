# Bearing Life Selector

Selects **deep-groove ball bearings** and **tapered-roller bearing pairs** from a catalog for a required
life and reliability, following the method in Budynas & Nisbett, *Shigley's Mechanical Engineering
Design*, chapter 11 (Rolling-Contact Bearings). Every result comes with a numbered list of steps, with
the numbers substituted into each equation, so you can check it by hand the same way you'd check a
homework solution.

This is the ME 367 HW6 (rolling-contact bearings) workflow turned into a small, tested Python package.
It's also the kind of catalog sizing you're expected to talk through in a machine-design interview
(Caterpillar, Deere and similar).

## The engineering

### 1. Load-life relation

The catalog rating **C10** is the radial load at which 90 % of bearings survive the rating life
**L_R** (10^6 rev for most ball-bearing catalogs, 90×10^6 rev for Timken). For any other load P:

    L10 = L_R · (C10 / P)^a        a = 3 (ball),  a = 10/3 (roller)

### 2. Equivalent radial load (combined Fr + Fa)

Deep-groove ball bearings (Shigley eq. 11-12, Table 11-1):

    Fe = X·V·Fr + Y·Fa

| condition         | X    | Y                              |
|-------------------|------|--------------------------------|
| Fa / (V·Fr) ≤ e   | 1    | 0                              |
| Fa / (V·Fr) > e   | 0.56 | Y2 (from Table 11-1 at Fa/C0)  |

`e` and `Y2` are read from Table 11-1 against **Fa/C0** (0.014 … 0.56), with linear interpolation
between rows, as the book does in Example 11-4. Because C0 belongs to the bearing, **Fe depends on
which bearing you're checking**, so the selection walks through the catalog one bearing at a time.
V is the rotation factor (1 for a rotating inner ring).

Tapered rollers, Timken method (Shigley eqs. 11-15, 11-19). Each bearing's radial load induces a thrust
`Fi = 0.47·Fr / K`. Label as **A** the bearing that resists the external thrust Fae:

    if  0.47·FrA/KA ≤ 0.47·FrB/KB + Fae:   FeA = 0.4·FrA + KA·(0.47·FrB/KB + Fae),   FeB = FrB
    else:                                   FeB = 0.4·FrB + KB·(0.47·FrA/KA − Fae),   FeA = FrA
    and if any Fe < Fr, use Fr.

### 3. Reliability (three-parameter Weibull)

Life is expressed as the dimensionless multiple `x = L / L_R`, which follows

    R = exp( −[ (x − x0) / (θ − x0) ]^b )

Combining that with the load-life relation gives the rating to look for in the catalog
(the brief's "Shigley 11th ed. eq. 11-10"):

    x_D = L_D / L_R ,   L_D = 60 · n · hours
    C10 = a_f · F_D · [ x_D / ( x0 + (θ − x0)·(ln 1/R_D)^(1/b) ) ]^(1/a)

* `a_f`: application factor (Shigley Table 11-5, 1.0 to 3.0)
* Manufacturer 1 (ball): x0 = 0.02, θ − x0 = 4.439, b = 1.483, L_R = 10^6 rev
* Timken (tapered): x0 = 0, θ = 4.48, b = 1.5, L_R = 90×10^6 rev
* For a pair of bearings, each one gets `R = sqrt(R_set)`, so that `R_A·R_B = R_set`.

The book's worked examples swap `ln(1/R)` for `(1 − R)`, which is fine for R ≥ 0.9. The code uses the
exact log form by default; `approximate=True` / `--approx` reproduces the textbook numbers.
(Equation numbers change between editions. The code implements the equations above, not a particular
numbering.)

### 4. Selection algorithm

* **Ball:** sort the catalog by C10. For each bearing (with bore ≥ `min_bore_mm`), compute Fe using its
  C0, then the required C10. The first bearing whose catalog C10 is at least its own required C10 is
  chosen. The report also shows the reliability it actually achieves and its L10 life.
* **Tapered pair:** start with K = 1.5 on both bearings, compute FeA and FeB, then pick the smallest
  adequate bearing for each. If the chosen bearings' K values differ from the assumed ones, recompute
  with the real K values and repeat until nothing changes. When it finishes, the loads have been
  computed with the K values of the bearings actually chosen.

## Install

Requires [uv](https://docs.astral.sh/uv/) (Python ≥ 3.11 is fetched automatically).

```bash
uv sync                                   # creates .venv with numpy
uv run --with pytest pytest -q            # run the tests
```

## Usage

```bash
uv run python -m bearing_life c10 --load 413 --af 1.2 --life-hours 30000 --rpm 300 --reliability 0.99
uv run python -m bearing_life life --c10 7900 --load 890.8 --rpm 720 --life-hours 16000
uv run python -m bearing_life select-ball --fr 950 --fa 480 --life-hours 25000 --rpm 1750 --reliability 0.95 --af 1.2
uv run python -m bearing_life select-tapered --fr-a 5200 --fr-b 3100 --fae 2050 --life-hours 25000 --rpm 525 --reliability 0.98
uv run python -m bearing_life run examples/helical_reducer.toml
uv run python -m bearing_life catalog ball
```

`c10` and `life` work in any force units, as long as you're consistent. `select-*` and `run` use
**newtons**, because the catalogs are stored in kN. You can pass your own catalog with `--catalog my.csv`,
using the same columns as the files in `src/bearing_life/data/`.

As a library:

```python
from bearing_life import select_ball_bearing
sel = select_ball_bearing(fr=950, fa=480, life_hours=25_000, rpm=1750, reliability=0.95, af=1.2)
print(sel.bearing, sel.reliability_achieved)
print(sel.report())
```

### Textbook check: Shigley Example 11-3

a_f = 1.2, F_D = 413 lbf, 30 kh at 300 rev/min, R = 0.99. **Published answer: C10 = 6696 lbf.**

```
$ uv run python -m bearing_life c10 --load 413 --af 1.2 --life-hours 30000 --rpm 300 --reliability 0.99 --approx
Required catalog rating C10 = 6696.3 (same force units as --load)
  1. Weibull basis: Shigley 'Manufacturer 1' (L_R = 1e6 rev; x0=0.02, theta-x0=4.439, b=1.483)
  2. Design life: L_D = 60 * 300 * 30,000 = 5.400e+08 rev
  3. Life multiple: x_D = 5.400e+08 / 1,000,000 = 540
  4. Weibull term: x0 + (theta - x0) (1 - R)^(1/b) = 0.21891
  5. Required rating: C10 = a_f F_D [x_D / term]^(1/a) = 1.2 * 413 * [540 / 0.21891]^(1/3) = 6696.3
```

Without `--approx` (exact `ln 1/R`), the result is 6689.5 lbf, 0.1 % lower. The tests also check
Example 11-1 (C10 = 3211 lbf) and Example 11-4 (e = 0.285, Y2 = 1.527, Fe = 890.8 lbf, L10 ≈ 16 150 h).

### Example run: `examples/helical_reducer.toml`

A single-stage helical reducer (7.5 kW, 1750 → 525 rev/min) with a deep-groove ball bearing at the
locating end of the input shaft and a direct-mounted tapered pair on the output shaft:

```
$ uv run python -m bearing_life run examples/helical_reducer.toml
=== Helical reducer, 7.5 kW, 1750 -> 525 rev/min ===

[ball] Input shaft, motor-side bearing (locating)
Selected deep-groove ball bearing: 02-40 (40x80x18 mm, C10 = 30.70 kN, C0 = 16.60 kN)
   1. Design life: L_D = 60 n h = 60 * 1750 * 25,000 = 2.625e+09 rev
   2. Life multiple: x_D = L_D / L_R = 2.625e+09 / 1,000,000 = 2625
   3. Weibull term: x0 + (theta - x0) (ln 1/R)^(1/b) = 0.02 + 4.439 * (ln 1/0.95)^(1/1.483) = 0.61906
   4. Life/reliability multiplier: [x_D / term]^(1/a) = [2625 / 0.61906]^(1/3) = 16.1858
   5. Try 02-25: rejected: needs C10 = 25.58 kN > catalog 14.00 kN (Fe = 1317.0 N)
   6. Try 02-30: rejected: needs C10 = 27.02 kN > catalog 19.50 kN (Fe = 1391.2 N)
   7. Try 02-35: rejected: needs C10 = 28.23 kN > catalog 25.50 kN (Fe = 1453.4 N)
   8. Try 02-40: Fa/C0 = 0.0289 -> e = 0.221; Fa/(V Fr) = 0.505 > e -> X = 0.56, Y = 1.981; Fe = 0.56*1*950.0 + 1.981*480.0 = 1482.8
   9. Required rating: C10 = a_f Fe * multiplier = 1.2 * 1482.8 * 16.1858 = 28.80 kN <= catalog 30.70 kN  -> OK
  10. Achieved reliability: R = 0.9625 (goal 0.95)
  11. L10 life at a_f Fe: (C10 / a_f Fe)^3 * L_R / (60 n) = 48,914 h

[tapered] Output shaft, direct-mounted pair
Selected tapered-roller pair:
  A: TR-60x110 (60x110x23.75 mm, C90 = 26.40 kN, K = 1.48)
  B: TR-40x80 (40x80x19.75 mm, C90 = 16.30 kN, K = 1.60)
   1. Reliability split: R_each = sqrt(R_set) = sqrt(0.98) = 0.98995
   2. Design life: L_D = 60 n h = 60 * 525 * 25,000 = 7.875e+08 rev
   3. Life multiple: x_D = L_D / L_R = 7.875e+08 / 9.000e+07 = 8.75
   4. Weibull term: x0 + (theta - x0) (ln 1/R)^(1/b) = 0 + 4.48 * (ln 1/0.989949)^(1/1.5) = 0.20935
   5. Life/reliability multiplier: [x_D / term]^(3/10) = [8.75 / 0.20935]^0.3 = 3.0644
   6. Iteration 1: K_A = 1.50, K_B = 1.50
   7.   loads: Induced thrusts Fi = 0.47 Fr / K: FiA = 0.47*5200.0/1.50 = 1629.3, FiB = 0.47*3100.0/1.50 = 971.3; external thrust |Fae| = 2050.0 resisted by bearing A
   8.   loads: FiA = 1629.3 <= FiB + Fae = 3021.3 -> bearing A carries the thrust: FeA = 0.4*5200.0 + 1.50*3021.3 = 6612.0, FeB = FrB
   9.   loads: Apply Fe >= Fr: FeA = 6612.0, FeB = 3100.0
  10.   required ratings: C_A = 1.2*6612.0*3.0644 = 24.31 kN, C_B = 1.2*3100.0*3.0644 = 11.40 kN
  11.   smallest adequate: A -> TR-60x110, B -> TR-40x80
  12. Iteration 2: K_A = 1.48, K_B = 1.60
  13.   loads: Induced thrusts Fi = 0.47 Fr / K: FiA = 0.47*5200.0/1.48 = 1651.4, FiB = 0.47*3100.0/1.60 = 910.6; external thrust |Fae| = 2050.0 resisted by bearing A
  14.   loads: FiA = 1651.4 <= FiB + Fae = 2960.6 -> bearing A carries the thrust: FeA = 0.4*5200.0 + 1.48*2960.6 = 6461.7, FeB = FrB
  15.   loads: Apply Fe >= Fr: FeA = 6461.7, FeB = 3100.0
  16.   required ratings: C_A = 1.2*6461.7*3.0644 = 23.76 kN, C_B = 1.2*3100.0*3.0644 = 11.40 kN
  17.   smallest adequate: A -> TR-60x110, B -> TR-40x80
  18. Converged: selected bearings' K equal the K used for the loads
  19. Achieved reliability: R_A = 0.9941, R_B = 0.9983, R_set = 0.9924 (goal 0.98)
```

Two things to notice. First, a high reliability goal costs a lot: at R = 0.95 the multiplier is 16.19,
compared with (2625)^(1/3) = 13.80 at R = 0.90, so the bearing needs about 17 % more rating. Second,
the external thrust makes A the critical bearing, with FeA about 2× FeB.

## Project layout

```
src/bearing_life/
  life.py       L10 relation, exponents, hours <-> revolutions
  weibull.py    Weibull parameters, required C10, achieved reliability
  loads.py      Table 11-1 X/Y/e interpolation, Timken tapered-pair loads
  catalog.py    CSV catalog loading (ratings kN -> N)
  selection.py  ball and tapered-pair selection with step-by-step reports
  case.py       TOML design-case runner
  cli.py        argparse CLI (python -m bearing_life)
  data/         deep_groove_02.csv (Shigley Table 11-2), tapered_illustrative.csv
tests/          pytest: textbook examples, unit tests, CLI/case tests
examples/       helical_reducer.toml
```

## Limitations

* **The tapered-roller catalog is illustrative, not real data.** The ratings are approximate ISO 302-series
  values rescaled to a 90×10^6 rev basis. Use a real Timken/SKF catalog (`--catalog`) before making any
  design decision. The deep-groove data was transcribed from Shigley Table 11-2; check it against your edition.
* Loads are constant. There's no load/speed duty cycle (Shigley sec. 11-7, the cubic mean load).
* There's no static check (P0 against C0), no limiting-speed check, and no lubrication/contamination
  life adjustment (ISO 281 a_ISO, or the a1·a2·a3 factors).
* Table 11-1 covers deep-groove ball bearings only. Angular-contact, cylindrical-roller and thrust
  bearings would each need their own X/Y data.
* Below Fa/C0 = 0.014 the first table row is used, which is conservative. Above 0.56 the bearing is
  rejected.
* The tapered pair is assumed to be a single row each, mounted direct or indirect, with Fae positive
  toward A. There's no preload or shaft-deflection model. The same `min_bore_mm` applies to both bearings.
* Failures are treated as independent when combining reliabilities (R_set = R_A·R_B).

## Your turn

Four challenges to extend this yourself, roughly in order of difficulty:

1. **★ Static check.** Add `P0 = max(Fr, 0.6·Fr + 0.5·Fa)` for deep-groove bearings (ISO 76), and reject
   any candidate with `C0 / P0 < s0`, where s0 is a user-chosen static safety factor (default 1.0). Add a
   test that builds a case where the static check, not the life, decides the selection.
2. **★★ Duty cycle.** Shigley sec. 11-7: support a list of `(Fe_i, n_i, fraction_of_time_i)` load steps.
   Compute the equivalent constant load `F_eq = [Σ f_i·n_i·Fe_i^a / Σ f_i·n_i]^(1/a)`, use it in the
   selection, and add a `[[ball.duty]]` table to the TOML format. Check your result against the variable-load
   worked example in Shigley sec. 11-7 (or a HW6 variable-load problem).
3. **★★★ Shaft-level reliability.** A gearbox has more than two bearings. Write `allocate_reliability(goal,
   n_bearings)`, then improve on an equal split: for a given set of loads, find the per-bearing R_i that
   satisfies Π R_i = R_goal and minimizes total catalog rating (or total bearing mass using OD × width).
   You could use `scipy.optimize` here, but explain in the README why it's worth adding the dependency.
4. **★★★★ ISO 281 modified life.** Implement `L_nm = a1 · a_ISO · L10`, where a1 is the reliability factor
   (ISO 281 table) and a_ISO depends on the viscosity ratio κ, the contamination factor e_C, and C_u/P.
   Compare its bearing choices with the Shigley/Weibull method for the example reducer at R = 0.95 and
   0.99, and write up in the README where and why the two methods disagree.

## License

MIT © Robert Arowojolu. See [LICENSE](LICENSE).
