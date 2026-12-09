# MIDAS | RangeLab
Review candidate v0.2 — 7 December 2026.

RangeLab is a distinct Trading & Financial Markets research tool for exploring the mark-to-market risk of hypothetical, fixed concentrated-liquidity ranges on Solana. It compares model LP value with a passive benchmark formed from exactly the same initial base and quote holdings. It is not a DEX execution engine, an actual position reconstruction or a recommendation about which range to choose.

## v0.3 — supplemental risk surface and reproducibility review (9 December 2026)

### Interactive browser laboratory

**[Open RangeLab Interactive](https://michelerizzato81.github.io/midas-range-lab/docs/interactive.html)** — self-contained offline synthetic demonstration; no setup, API key, wallet or network request.

Choose one of five synthetic paths, capital, the chronological split, and either fixed initial base exposure/entry efficiency or independent lower/upper offsets. The page calculates matched LP/passive value charts, a clickable calibration risk map (99 exposure-controlled or 289 offset combinations), a projected three-objective Pareto front, and a training-only low-shortfall rule replayed at a fresh entry on the strictly later closes. For fixed exposure, compare efficiencies within one exposure row. Offset-mode candidates can have different starting exposure. Manual adjustments are exploratory, not out-of-sample selection.

The browser implementation is a bounded double-precision approximation, not a replacement for the Decimal engine. [Numeric audit](INTERACTIVE_NUMERIC_AUDIT.json): 7,960 evaluations, 105,640 metric checks, 440 selection/Pareto/no-lookahead checks and nine invalid-input checks across five synthetic paths, two capital values and two chronological splits. Maximum absolute observed metric error approximately 5.013e-9, tolerance 1e-7. [Browser audit](INTERACTIVE_BROWSER_AUDIT.json): 44 interaction/layout checks across measured 1440 × 1000 and 390 × 844 content viewports, no horizontal page overflow or network resources.

```sh
python3 build_interactive.py
node test_interactive_engine.js
python3 test_interactive_browser.py --chrome /path/to/chrome
```

The interactive page and its tests require no live data; the existing gateway and its authorization limits are unchanged. The new browser audit and numerical comparison ran on macOS with Python 3.9 for the offline Decimal core and Node 24. The complete gateway regression suite requires Python 3.10+ and was not repeated under Python 3.9. The original 90-test supported-runtime result is historical and remains separate. No live performance, fee forecast, or trading recommendation.


### One-shot operational v0.3 review

The new runner connects both parametric surfaces to one explicitly authorized, bounded data acquisition and independently checks the piecewise LP value formula at 100-digit decimal precision. It makes no financial decision or trade.

```sh
python3 range_surface_run.py --demo
python3 -m unittest discover -v
```

90 offline tests passed (75 existing + 15 integration tests). [Synthetic operational report](RANGE_SURFACE_RUN_DEMO.json): 289 offset cases and 99 exposure-controlled cases, plus 12 holdout evaluations, for 400 evaluations and 4,108 numerical/count checks. The injected integration test with 27 synthetic decimal-price candles also passes. The earlier independent synthetic audit remains byte-for-byte reproducible. Different geometries may overlap, so evaluation counts are not counts of unique positions.

For a separate authorized live review, use an **already running approved private gateway and its existing cumulative ledger**, the exact pool, and a new private report in an existing operator-owned 0700 directory:

```sh
python3 range_surface_run.py --gateway-socket /path/to/private-state/gateway.sock --pool PUBLIC_POOL_ADDRESS --private-output /path/to/private-state/range-surface.json
```

For a privately retained provider bundle, use `--input PRIVATE_BUNDLE.json --private-output /path/to/private-state/range-surface.json` instead. Imported evidence remains unverified. No more than two gateway market requests and one fixed finalized read-only RPC request are required for an acquisition, irrespective of the grid size. No automatic retry or fallback; paused gateway, invalid scope, local cutoff, malformed candle sequence and orientation mismatch fail closed. No changes to the gateway limits, credentials, cumulative ledger or cutoff (31 December 2026, 00:00 in Italy). Private reports contain calculated values and must not be published without redistribution rights.

**The new path has been tested with injected sources, not newly executed against the live provider.** The 27 completed real candles recorded on 7 December belong to the earlier v0.2 integration; the raw data were not recovered for the v0.3 audit. No live performance, independently verified pool type, fee forecast or production execution claim.


**[Updated 64-second demonstration on X](https://x.com/michelerizzato_/status/2130581724463763948)** — edited captures of the actual public browser demonstrations and reproducible synthetic audit results. Earlier live evidence is identified separately; not a continuous screen recording or a new live test. The local Full HD source video was decoded in full before upload.

This additive research extension preserves the v0.2 simulator and the original demo. It introduces two parameterizations: a grid of 289 lower/upper offsets and a 99-point exposure-controlled grid. At fixed initial base-value exposure, the passive benchmark holdings are identical across efficiency levels. The chronological holdout reopens the preselected relative rule at the calibration anchor; it is not a continuation of an existing absolute range.

- [Exposure-controlled risk surface (synthetic)](https://michelerizzato81.github.io/midas-range-lab/docs/risk-surface.html)
- [Method and limitations](EXPERIMENTAL_REVIEW.md)
- [Independent numerical validation](VALIDATION_ADDENDUM.md) · [machine-readable report](INDEPENDENT_VALIDATION.json)

Run from a clean checkout, Python 3 standard library:

```sh
python3 -m unittest discover -v
python3 risk_surface.py --demo
python3 exposure_surface.py --demo
python3 independent_validation.py
```

Recorded on 9 December: 75 tests passed (51 original plus 24 new). The independent synthetic oracle checked 7,760 evaluations across ten price paths, two capital values and both geometries, yielding 87,340 scalar agreements. Maximum reported-metric absolute error was below 5e-9 in the respective units. These are evaluation counts, not distinct strategies; the two geometries may overlap. The new validation is synthetic, not a claim of market performance, earned fees, actual LP reconstruction or investment advice. The separate v0.2 live authenticated CoinGecko/Solana integration evidence remains applicable only to its recorded run.

## Public demonstration

- [Interactive synthetic demo](https://michelerizzato81.github.io/midas-range-lab/docs/)
- [52-second demonstration video (MP4)](https://michelerizzato81.github.io/midas-range-lab/video/MIDAS_RangeLab_Demo.mp4)
- [52-second submitted demo video on X](https://x.com/michelerizzato_/status/2129806231779037191)

## Run
Python 3 standard library:

    python3 -m unittest -v
    python3 range_lab.py --demo > demo.json
    python3 render_demo.py

Open docs/index.html for three interactive synthetic range scenarios. No network, credential or wallet is needed.

## Analytical method
For price P in quote units per base unit and range [a,b], let z=sqrt(clamp(P,a,b)).
For liquidity L, base quantity is L(1/z - 1/sqrt(b)); quote quantity is L(z - sqrt(a)).
L is calibrated to the initial capital at the first completed candle close. The passive benchmark retains these initial token quantities. Subsequent LP and passive values are computed at completed closes. The fee hurdle is max(0, passive value - LP value), a mathematical break-even difference. The model excludes fees, incentives, gas, ticks, slippage and rebalancing. It does not predict returns or measure actual fee earnings. Quote-token units are not necessarily USD.

Boundary touches use high/low data of complete intervals after entry; they do not measure duration spent out of range. Drawdown uses closes only. Missing, duplicate, inconsistent or unfinished hourly bars are rejected without interpolation. The entry must be strictly inside the range.

## How CoinGecko API is used
The candidate validates a provider bundle containing hourly pool OHLCV in quote-token units, oriented to the base mint, and pool metadata. The request_specs() function defines the documented read-only endpoints and bounded query parameters:
- https://docs.coingecko.com/reference/pool-ohlcv-contract-address
- https://docs.coingecko.com/reference/pool-address

The inputs determine the entire risk replay. Pair metadata must match both sources. CoinGecko data attribution is included in the demo; all demo values are synthetic. A bounded public transport and an authenticated private gateway adapter are now implemented and tested. The latter uses an operator-provided authorized key only on the backend, never in the browser or repository. See the integration instructions below.

## How Solana is used
The provider-bundle validator requires matching pool metadata and a finalized getAccountInfo response:
- https://solana.com/docs/rpc/http/getaccountinfo

The response must contain a non-executable account with a valid owner and a valid context slot. This is account evidence, not proof of DEX type, historical account existence or the accuracy of the price series.

## Imported evidence
A local bundle with the same schema as fixture() can be analyzed:

    python3 range_lab.py --input BUNDLE.json --capital 10000 --lower 90 --upper 110

Imported data are labeled imported_unverified unless explicitly synthetic. A local file cannot prove provider provenance or authentication. Live retrieval is now available through the explicitly selected local adapters. Transaction execution is not implemented.

## Validation
51 unit tests passed on EFESTO on 7 December (33 original, 15 public transport, 3 gateway adapter). All three interactive scenarios were tested in Chrome at 1280 × 1000 and 390 × 844; displayed values matched the actual engine output and no horizontal overflow was measured. Browser evidence is recorded in BROWSER_TEST_SUMMARY.json. The release includes the actual simulation engine, test suite and generated synthetic browser demo. A real authenticated gateway replay passed with 27 complete hourly bars, finalized slot 478645629, and equal initial capital. See REVIEW_RANGE_LIVE_TEST.json; model evidence remains imported_unverified. No claim of contest acceptance. No purchase, signing, transfer, trading or funds at risk. Built independently during the hackathon, starting 6 December 2026.

## Screenshots

![Desktop](screenshots/desktop.png)

![Mobile](screenshots/mobile.png)

## Demonstration video

The included 52-second H.264 video at video/MIDAS_RangeLab_Demo.mp4 shows a tested browser screenshot and figures calculated by the synthetic engine. Full video decoding completed without errors. The MP4 is publicly hosted and checksum-verified. The public X post is listed above; its embed, the interactive demo and the MP4 all returned HTTP 200 on 7 December 2026. The existing entry was submitted that day, and Superteam Earn confirmed receipt. Judging is pending; receipt is not a prize or eligibility decision. See VIDEO_TEST_SUMMARY.json.


## Authenticated gateway replay

Python 3.10+ standard library. Use only a key independently authorized for your project, stored in a mode-0600 file. No credential is distributed with this code. Data by CoinGecko API. The common gateway is private, with a persistent local quota ledger and a bounded session; it is not a public HTTP proxy.

In one terminal:
```sh
python3 backend/run_gateway.py --authorized-key-file /path/to/private-key --state-dir /path/to/private-state --confirm-authorized
```

In another, provide a valid public Solana pool address from the relevant pool listing:
```sh
python3 range_gateway_run.py --gateway-socket /path/to/private-state/gateway.sock --pool PUBLIC_POOL_ADDRESS
```

By default the replay is hypothetical, using 10,000 quote-token units and a range of ±10% around the first completed close. Supply both --lower and --upper to change the bounds. No fee prediction or financial recommendation. An optional --private-output NEW_FILE.json writes the full local replay; don't publish raw provider data without checking redistribution rights. The synthetic browser demo remains offline and distinct from live evidence.

A real authenticated test on 7 December passed with 27 completed candles and equal entry capital. This is not a claim that the specific subscription tier was independently verified. The entry was submitted on 7 December 2026; the authenticated test remains a separately recorded integration result.
