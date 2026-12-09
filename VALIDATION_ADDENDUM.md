# Independent numerical validation — 9 December 2026

Run `python3 independent_validation.py` from the directory containing the modules.
The deterministic synthetic audit exercises 10 price paths, two capital values,
289 offset pairs and 99 exposure-controlled pairs per path and capital.
The 7,760 evaluations yielded 87,340 scalar agreements with an independent
tangent-gap oracle. Exact Fraction arithmetic is used for the exposure geometry;
a separate 90-digit Decimal model is used for offset geometry. Maximum absolute
error of the reported metrics is below 5e-9 in their respective units.
The result is recorded in INDEPENDENT_VALIDATION.json and bound to source hashes.

The inputs are synthetic and the two geometries may overlap. This audit validates
the idealized continuous concentrated-liquidity mathematics, not market data,
actual fee earnings, forecasting ability, or live trading performance.
The original simulator and demonstration remain available; the supplemental modules do not replace them.
