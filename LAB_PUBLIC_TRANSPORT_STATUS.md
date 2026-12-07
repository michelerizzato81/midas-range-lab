# RangeLab public-data integration candidate

Laboratory branch based on 6a0ae20721789656dafd5391e859e960cdcf4cb2. The mathematical engine is unchanged.

## Reproduce the offline regression
```sh
python3 -m unittest -v
```

## Explicit opt-in public diagnostic
```sh
python3 range_live_candidate.py --provider public
```

The public diagnostic queries GeckoTerminal and finalized Solana RPC. It uses a bounded request sequence, rejects redirects, and validates metadata and completed hourly candles using the existing RangeLab engine. It does not execute swaps, trades, signatures, or other write operations.

## Evidence recorded on 7 December 2026
- 48 offline tests passed against the pinned repository code.
- Four public API requests succeeded, with 11 completed hourly candles and finalized Solana slot 478595918.
- The model labels externally acquired evidence imported_unverified. No raw market snapshots, credentials or personal account data are included.
- Authenticated Analyst integration remains unverified. Any Pro use requires a separately confirmed project-specific authorization. The key must never be embedded in the code or transmitted to Solana RPC.

This branch is for review, not a released feature or a submitted contest entry. The existing main branch, public demo and video are unchanged. No claim of organizer approval, contest readiness or acceptance.
