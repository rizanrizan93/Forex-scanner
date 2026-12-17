# F3M-A2: verified global state on the native replay path

Reconstructed Medium source locally from CP205C source artifact 16684711102 (ZIP SHA-256 99f6a0848136d990bd1cecad89a32430b9ef123589968d34cdb84e1da7f3c4e8), with 48/48 original manifest entries verified, and all nine patches from [the frozen rebuild workflow](https://github.com/rizanrizan93/Forex-scanner/blob/a03060d7edae529abb9c517280d3a5c2a54a9314/.github/workflows/rizan-cp220-f3-episode-resume.yml) applied successfully. This was source reconstruction, not a runtime build or broker test.

| Scope | Verified coupling in reconstructed source | Port handling |
|---|---|---|
| BTC admission | `Replay.cs:35,211`: each profile configures one static `BtcResearchFilter`, and BTC admission reads that shared filter. Feature maps, thresholds and counters are static. | Inject thresholds and counters per arm. Share features only if immutable and keyed by feed, session and availability. |
| Early sizing | `Replay.cs:35,165` configures the static `EarlyRiskPolicy` and records settlements. Its history is keyed by symbol, not arm; configuring the next arm clears the shared history. Mask 0 is inert on writes. | Give each enabled arm its own state. Verify active profiles and flags before migrating optional modules. |
| Year/session | Mutable `Period.StartYear` and `BrokerCalendar.CloseHour` are read inside `SeedController.cs` and `XauAddonController.cs`. | Pass replay window and session clocks explicitly; shared immutable calendar only where compatible. |
| Wallet and optional overlays | `Cp220ShadowCapital.Initial` re-reads process environment. `AdaptiveGrowthBrain` and `Cp220Execution` also hold static state. | Instance-owned config, wallet, and required state only; optional paths must be disabled or isolated, not assumed active. |

A source-derived no-feature BTC fixture produces PASS for profile A at thresholds (100,.2,30), then FAIL for the *same* A signal if B overwrites those shared thresholds with (80,.2,30). Reverse the initialization order and the process-wide outcome changes again. This is a concrete regression test for the port, not proof that the archived independent-process receipts were contaminated or that either current locked donor uses the restrictive setting.

Recommended next test: run each of three pinned donors under its original process boundary as an oracle, then interleave actual C# arms and reverse order. Change only one arm's BTC settings and restart it; require the other arms' intent/admission/ledger/mark hashes to remain unchanged. Validate both fee arms. No change to frozen engines, no order or LIVE operation.
