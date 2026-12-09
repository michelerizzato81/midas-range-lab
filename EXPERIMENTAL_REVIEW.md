# RangeLab v0.3 — supplemental research extension (9 December 2026)

Original candidate unchanged. Offline demonstration only.

## Reproduce

    python3 -m unittest discover -v
    python3 risk_surface.py --demo > RISK_SURFACE_DEMO.json
    python3 exposure_surface.py --demo > EXPOSURE_SURFACE_DEMO.json

The recorded full run passed 75 tests (51 original + 24 new). The two grids
contain 289 offset combinations and 99 exposure-controlled combinations.
These are different parameterizations; do not describe them as 388 unique positions.

## Analytical method

For entry price P0 and bounds a,b, the unit-liquidity entry holdings are
x = 1/sqrt(P0) - 1/sqrt(b), y = sqrt(P0) - sqrt(a).
Set w = x P0 / (x P0 + y) and E = 2 sqrt(P0) / (x P0 + y).
Solving gives a = P0*(1-2*(1-w)/E)^2 and
b = P0/(1-2*w/E)^2; E must exceed 2 max(w,1-w).
At fixed capital and w, x_actual=w*C/P0 and y_actual=(1-w)*C,
independent of E. This controls the passive portfolio comparison.
At w=0.5 the product of the bounds is P0^2.

Inside the active interval, the idealized position value is
L*(2 sqrt(P) - P/sqrt(b) - sqrt(a)).
Its initial passive benchmark is the tangent at P0, so the interior
shortfall equals L*(sqrt(P)-sqrt(P0))^2/sqrt(P0), nonnegative.
This identity is an analytical consequence of the model, not an additional
independently executed regression test.

## Interpretation

Calibration and later closes are separated; holdout reopens the same
relative rule at the calibration anchor, with the original synthetic
initial capital. It is not a continuation of the original absolute range.
Report entry efficiency as theoretical unit liquidity per capital, not
yield, fee revenue or trading performance. No fees, tick rounding,
slippage, gas, rebalancing or prediction are modeled. No live market
data or credentials were accessed. This extension is additive; the original simulator and demonstration remain unchanged.

Open RISK_SURFACE_REVIEW.html locally for the synthetic heatmaps.
