# A9 artifact identity: F3M native research engine vs cTrader host

Compared ordered source recipe statements from three pinned GitHub workflows. The frozen reference `f2878471425b6371b384c1f88ba43677a5a83a83` and unarmed SDK host `eafd058200c4b79022daff8d020ad925b21b93f1` match across 20 reconstruction statements (some are loops), through `apply_warm_recovery.py`. The later A9 replay workflow at `433527c27bcafd2d53e14f9f6f4449348be11477` adds one reconstruction statement: `apply_broker_wallet.py`. This is source-recipe comparison, not binary equivalence.

| Artifact | Verified purpose | Important limitation |
|---|---|---|
| [Frozen research runtime](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50401069552/artifacts/17273281118) | Self-contained Linux x64 historical `NovemberReplay`, built with REPLAY | Not a cTrader package. CI build and measured 2023 replay DLL have different SHA-256. |
| [SDK unarmed host](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50449085942/artifacts/17293624190) | cTrader SDK compatibility | Stops on LIVE; stops with trading requested; broker-to-selector loop absent. |
| [DEMO continuity observer](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50444365994/artifacts/17292071132) | Read-only continuity fixtures, packaged for cTrader | No portfolio strategy or order handling. |
| [Pinned base source](https://github.com/rizanrizan93/Forex-scanner/actions/runs/49133708353/artifacts/16684711102) | CP205C source consumed by both build recipes | Retention ends 2027-01-12T16:23:50Z; a Git branch alone is not a self-contained source archive. |

Use the frozen commit plus the base-source artifact if the goal is a reproducible **research engine** handoff; preserve that source dependency before expiry and keep the replay and cTrader artifacts separately labeled. The research run still needs matching historical inputs, and complete broker operation is not established. This check only read code and artifact metadata; it performed no broker action or binary delivery.
