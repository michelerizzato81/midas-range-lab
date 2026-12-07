# MIDAS | RangeLab
Local candidate v0.1 — 6 December 2026.

RangeLab is a distinct Trading & Financial Markets research tool for exploring the mark-to-market risk of hypothetical, fixed concentrated-liquidity ranges on Solana. It compares model LP value with a passive benchmark formed from exactly the same initial base and quote holdings. It is not a DEX execution engine, an actual position reconstruction or a recommendation about which range to choose.

## Public demonstration

- [Interactive synthetic demo](https://michelerizzato81.github.io/midas-range-lab/docs/)
- [52-second demonstration video](https://michelerizzato81.github.io/midas-range-lab/video/MIDAS_RangeLab_Demo.mp4)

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

The inputs determine the entire risk replay. Pair metadata must match both sources. CoinGecko data attribution is included in the demo; all demo values are synthetic. Request execution, live credentials and shared-gateway activation remain pending organizer confirmation. No real API call has been made by this candidate.

## How Solana is used
The provider-bundle validator requires matching pool metadata and a finalized getAccountInfo response:
- https://solana.com/docs/rpc/http/getaccountinfo

The response must contain a non-executable account with a valid owner and a valid context slot. This is account evidence, not proof of DEX type, historical account existence or the accuracy of the price series.

## Imported evidence
A local bundle with the same schema as fixture() can be analyzed:

    python3 range_lab.py --input BUNDLE.json --capital 10000 --lower 90 --upper 110

Imported data are labeled imported_unverified unless explicitly synthetic. A local file cannot prove provider provenance or authentication. Neither live retrieval nor transaction execution is enabled by this release.

## Validation
33 unit tests passed on EFESTO. All three interactive scenarios were tested in Chrome at 1280 × 1000 and 390 × 844; displayed values matched the actual engine output and no horizontal overflow was measured. Browser evidence is recorded in BROWSER_TEST_SUMMARY.json. The release includes the actual simulation engine, test suite and generated synthetic browser demo. Separate live integration checks are outstanding. No claim of contest acceptance. No purchase, signing, transfer, trading or funds at risk. Built independently during the hackathon, starting 6 December 2026.

## Screenshots

![Desktop](screenshots/desktop.png)

![Mobile](screenshots/mobile.png)

## Demonstration video

The included 52-second H.264 video at video/MIDAS_RangeLab_Demo.mp4 shows a tested browser screenshot and figures calculated by the synthetic engine. Full video decoding completed without errors. The MP4 is publicly hosted and checksum-verified; contest-platform video publication remains pending. See VIDEO_TEST_SUMMARY.json.
