# RIZAN AUTONOMOUS ADAPTIVE ENGINE V5 — resumable checkpoint

Research branch: `research/rizan-v5-autonomous-20261202`. Frozen V4 and R3 remain untouched.
Parent research: `405c3ea934ece76858ef9127446ba1b0a4ccfa19`.

## Completed, independently reproducible
- CP00 project lock: `ec350c641e33b29fae82f6e151e6e3cdfd1bd5b4`
- CP01 C# risk governor fixtures: `8b87681abde31b5de7eef41ba205c773e019f368`.
- CP02 observed historical concurrency audit: `6c93db3de2850d8e4b40399e5b7658bdcc65998e`.
- CP03 C# capacity planner fixtures: `c939ccb66b798ccc0ff8cd5f07aea7f8ce20870b`.
- Reproduce both C# suites from the branch using:
  `dotnet run --project research/rizan_v5_20261202/RizanV5RiskTests.csproj -c Release`
  Latest successful CI run 46829928459, job 143284165225.
- 50,000 randomized risk fixtures, 20,000 capacity fixtures, 240,818 assertions across the two logged suites on latest run. No native V5 financial replay yet.

## Input provenance
Previous archive: RIZAN_ADAPTIVE_BEAR_P0_P4_CONTINUATION_20261202.zip
SHA256 edb67e3f354748537cb80959c09cb27aac742ab25f67cdac40bcb81928eb3d96.
Private market CSVs are excluded; use the previous four source archives and
the restoration scripts in research/adaptive_bear_integration_20261202.
Verify the canonical input and tape hashes against CP05/CP06; do not substitute new data.
Original replay runtime is pinned separately; compile a NEW isolated build for V5.
Use `capacity_audit.py <previous archive> <output json>` to reproduce historical diagnostic.

## Next work — P0/P1 integration gate
1. Create one order authority in the replay host, with all current positions,
   pending orders, and in-flight reservations counted atomically. Do not block
   protective closes or risk reduction. Reconcile IDs and reservations before
   releasing any risk, especially after unknown submit outcome.
2. Connect the risk core to the capacity planner. Avoid double application of
   the drawdown multiplier. Normalize sizes then independently validate exact
   total risk, margin, volume, and child count before submission.
3. Obtain broker-specific specifications and confirm account type, symbol units,
   FX conversion, tier calculation and stop-out. Use explicitly labelled
   conservative hypothetical specs until verified. No live calls/trades.
4. Consolidate only exact equivalent contracts, with per-child virtual ledger,
   partial close, queue/ACK and protection semantics. Do not assume compatible
   contracts preserve realized prices under changed execution.
5. Compile native replay overlay. Fresh off-mode full B1/B2 parity must be
   demonstrated against original archived reference before active tests.
6. Run paired 2012–2026-11-13, $100 continuous shared wallet, 200x leverage
   nominal upper limit, zero deposits. Measure actual floating DD, margin,
   orders, maximum concurrent positions, stopout, baskets per all calendar months,
   ledger, execution faults and terminal cash. Compare risk-only, capacity-only,
   and joint cases. Carry no future information into strategy choice.
7. Fixed-basket diagnostic, native replay and sampled-equity MC are distinct;
   market-path stress and independent OOS required. No risk or profit promotion
   solely from fixtures or historical curve rescaling.
8. Continue P2–P10 from PROJECT_LOCK.json after the engineering gates pass.

## Known limitations
Only isolated decision/planning components are validated. Existing snapshot
restore has no external durable storage or complete broker order state.
The planner's tier estimator is a modelling assumption and the exhaustive
oracle uses the same estimator; not independent broker margin verification.
Real ticks, stopout, latency, actual FP Markets capacity, production execution,
retrospective Phase A, full adaptive selection and out-of-sample remain open.
The 10-position rule is a research cap, not a stated FP Markets broker cap.
No ongoing job required. No main, LIVE, VPS or frozen branch changes.


## CP05–CP10 continuation (latest)
- CP05 authority compiled: e4196b9b8c56e1b15ce737671eaf7b7b8b2fc7af; 29 assertions and 128 simultaneous contenders, one reservation.
- CP06 native runtime: 5c97d9127f379debc8cde615b9443bcf296d8d96; artifact 15580861295 SHA256 52ccdf2adde0799b93fb57767e0ab76b94005d8963e3ad6835037ef2d8fd76e2.
- CP07 exact canonical inputs: 1a4b639ae28667b5ceeaa151b728d404176ed06b.
- CP08 six actual native pilot receipts: 4feccda7c505a28b82b72b5cc15bb7c69428ecab. Physically truncated Jan–Jun 2012 XAU/EUR, BTC helper nonoverlap. Exact off-mode parity both costs. Active reject-only $107.62/$109.99, DD 9.22/5.27%, 14/12 baskets. Control $232.31/$176.55, DD 26.53/26.24%, 106/97 baskets. No full history result.
- CP09 MC: bc7082d7f446cc21929d354a9ea4b7a1fc7f03ee; 64,000 sampled-equity paths, sparse active sample, no promotion.
- CP10 evidence index: 94d42cc7f768cf3e1207d69f22ab79a9f8abba40. Download ZIP RIZAN_V5_CP09_NATIVE_PILOT_20261202.zip, SHA256 e11a868ca1b59272e711771c265b649379ba0920d3991e8fbf8bd5e4d05189a9. Contains both pinned runtimes, six raw receipts, configs, scripts and exact pilot manifests; private feed data excluded. Full input attempt timed out; no jobs remain.

### Resume HERE (supersedes earlier immediate next steps)
Implement seed-aware sizing before submission with a risk-budget envelope, min-volume affordability and exact absolute protection/risk/fee recomputation. No double scaling; independent post-normalization and post-fill checks; maintain off parity. Do not silently change fixed growth child contracts. Test both costs on predeclared longer separate windows, then growth consolidated virtual subledger and 10-position capacity pilot. Obtain broker specs, full 2012–2026 control/risk-only/capacity-only/joint and MC. No promotion from small bounded sample. P0/P1 remain incomplete; keep P2–P10 roadmap and frozen incumbents untouched.


## CP11–CP15 continuation — latest (2026-12-02)
Research checkpoint label: **RIZAN_V5_BALANCED40_FULL_DIAGNOSTIC_20261202**. No promotion or change to frozen baselines, main, VPS or live cBots.
- Evidence index commit: eb884a46ae33e1861857522f773489e8a6edcf31. Archive `RIZAN_V5_CP11_CP15_20261202.zip`, SHA256 467c1207f8cdc757f95123ab8ae1e311043d3b8b737f4f37e89f4e911bfd41b1 (122037110 bytes, 371 entries verified). Includes native runtimes, raw receipts, logs, manifests, scripts, and actual SDK read-only DEMO probe; private M1 CSVs excluded. Keep CP10 and earlier continuation archives for exact feed restoration and controls.
- CP11 seed resize fix: 02aded5e7b7f9789d1de47b8d95eb9c07c1d22b7. Eight valid pilot replays, off-mode exact bounded parity, 96k MC, no profile passed both-cost H1 frequency. Fixed inverted free-margin inequality; no silent growth resizing. CP11 full reject/resize attempt stopped after quarantine in 2019; no terminal receipt.
- CP12 capacity: 800d7240cb83d24691d8c75c2d04477bfd2a0bc5. Native pre-intent slot/risk envelope, 20k fixtures; independent virtual subledger 2a435a8cbf6ef687c3caee47eb4ef62a3b9e543a (5k scenarios). Full run retains original virtual-child accounting; new ledger not integrated. Exact merging alone cannot preserve archived large notional under 10 physical slots.
- CP13 training 9f7be724fdf7ee047a4d5f7d562a700947dfae03: all 8 arms terminal, 128k MC, zero qualifying profiles (169–171 baskets vs 180 gate). Non-promotional 2021 reference 1ee3712419cd4bd92e4b6e3c38a8fc5f7ef42f02: 145 baskets both costs, 32k MC, no selection. Invalid outer-year attempt excluded, correct 2021 rerun. Separate $1m diagnostics never enter continuous wallet.
- CP11 and CP13 physical prefix: e55aff73a2d1069b00bbde582f284147bd6d9ff7 and 54f8bc5e6c402eca645deb74d05717eeaad60f5a. Exactly 684 order and 1768 equity records matched on fixed parameters. Does not prove causal retrospective Seed/D1_756 selection.
- CP14 3fa7efb8ee35b424490c23f7f08f4fe7c7387989: actual cTrader.Automate SDK 1.0.21 probe compiled, DEMO-only no trading. Broker certification blocked until actual account metadata and execution/stopout verification. User runs `RizanV5BrokerProbe.algo` on FP Markets DEMO and returns redacted `RIZAN_V5_BROKER_PROBE` log; never ask credentials.
- CP15 full paired terminal 8cd52540ce858a42933debf5be65dfcc3ae6dbe5: $100 continuous no deposits from 2012 to 2026-11-13 03:00 UTC. B1 $25,813,486.10 DD28.89% MC P95 49.20% margin49.01% 2853 baskets; B2 $20,269,383.30 DD32.09% MC P95 54.69% margin48.65% 2818 baskets. Max 10 positions and all full numerical gates pass both. 32k sampled-equity paths, not market-path simulation; nonzero >60% tail breaches. No quarantine, errors, open positions or unresolved. Growth-only 2020 onward ~12.2/12.16 baskets/mo, not 15. $10B research aspiration not achieved; V4 baseline comparison archival, no new full off-mode run.

### Resume HERE (supersedes prior resume instructions)
Do NOT promote BALANCED40. P0/P1 engineering and full-history numeric pilot advanced but not production complete. (1) Obtain actual DEMO metadata via probe; model verified dynamic leverage, commissions, stopout and volume limits. (2) Integrate virtual subledger into actual order/restart lifecycle and broker ACK/fill reconciliation. (3) Run full fresh off parity plus risk-only/capacity-only paired ablations. (4) Replace retrospective Seed selection/D1 handoff with predeclared causal model, walk-forward and untouched OOS; improve Growth opportunity rate without raising risk caps post hoc. (5) True tick / execution stress / broker capacity verification, then actual production algo certification. Preserve Frozen V4/R3, main and LIVE. All work remains in research branch; no running replay process.


## CP16 — user-authorized uncapped position policy (latest)
Policy checkpoint: b1b81799f66c4d8604b6156fc9dbf76ad1c33452. New research default **UNCAPPED40**, no artificial maximum positions and no static per-symbol slot quotas. Optional explicit verified broker limit remains supported. Symbol stressed risk 4%, portfolio stressed risk 10%, margin 50%, DD guards unchanged. Historical BALANCED40 capped profile/CP15 receipts are retained, not overwritten. Actual native build 46843778197, risk CI 46843778106 passed 12 new assertions incl 100 open positions; artifact 15585443711 SHA256 9733f86957188a2db6d5dd28436e348faef5fe3ea64b75cb21819f623554fdd1. No new financial replay yet.
**Resume next:** run paired 2012–2026 native replay UNCAPPED40 using exact CP15 inputs, $100 shared continuous wallet, seed stress cap .06, costs 1x/2x. Unset RESEARCH_MAX_POSITIONS and RESEARCH_V5_BROKER_MAX_POSITIONS for this research-only comparison; do not infer actual broker unlimited capacity. Position counts now diagnostic, not a fixed ten-position gate. Recompute MC and all original numerical gates except position count; report max positions and gross notional. Compare CP15 archival capped reference; retain all pending broker/causality/execution certification. Do not promote or modify LIVE, VPS, main, Frozen V4/R3.


## CP17 — UNCAPPED40 full paired replay (latest)
Research evidence label **RIZAN_V5_UNCAPPED40_FULL_DIAGNOSTIC_20261202**, index 5f17e71854865ca23f42b0b702fdd310ad80dc84, terminal 5b1579ca6ac87adbbb67691cba4d32ea6ee2cdfe. Two actual native terminal runs, exact 14,943,348 M1 inputs, continuous $100, nominal leverage 200, 2012–2026-11-13T03:00Z, no deposits. B1 $804,627,299.36, DD31.64%, MC P95 50.87%, margin49.01%, 2844 baskets, 1151 peak positions, 145996 filled orders. B2 $292,860,841.65, DD35.58%, MC P95 55.72%, margin49.62%, 2814 baskets, 1097 peak positions, 68215 filled orders. 32k sampled-equity bootstrap paths; both full numeric gates PASS. Pre-handoff exact parity against archived CP15 (3482 orders, 12416 equity marks), not lookahead certification. Growth 2020 onward only 12.08/12.11 baskets/month. Gross entry notional $7.22B/$3.64B, actual broker capacity unknown; $10B not achieved. Archive RIZAN_V5_CP17_UNCAPPED40_20261202.zip SHA256 83cd048ca19c1e5b47fb7e41c7da346682fbee147027791249cf41a76da52e6a, 52237744 bytes, 38 verified manifest entries + manifest; private feeds excluded. No replay jobs running.
**Next:** preserve uncapped research policy, CP15 and CP17 frozen evidence. Pursue causal growth opportunity expansion, risk-adjusted capital efficiency, prospective Seed/handoff and verified broker constraints. Compare actual paired outcomes to CP17; do not restore artificial 10-slot cap or loosen risk post hoc. Still no promotion, LIVE, VPS, main or frozen baseline edits.


## CP18–CP22 continuation — latest
Evidence index 08574d9b8db3f66ab0c9c96bf5f46ac9c8a285fa. Archive RIZAN_V5_CP18_CP22_20261202.zip, SHA256 eec7c5d5d83ce754322f00bc91bd2248de8f86aafcb3e37c53969ceac0f96d94, 79957229 bytes; 206 verified files plus manifest. Contains both native runtimes, 14 terminal raw receipts, scripts/configs and audits; private M1 CSVs excluded. CP17 remains benchmark $804.627m/$292.861m, no promotion. 10 one-year isolated growth diagnostics ($1m initial), two origin audit and two prefix cases. 160k sampled-equity bootstrap evaluations (128k on distinct receipts; R1 exact duplicate). 2 invalid configuration attempts rejected by pinned V8 bounds, no receipt. Grid b26b26c31191f00f82faf84cc04d10ee83fc741b; exit-release 47f4f0e2a8ba71471f01886c733886195c152c13. No qualifying profile: 168–174 baskets vs 180 annual gate. R1 exact neutral, opportunity router bypass increases balance/frequency but fails gate and not promotable, GrowthBrain inferior, exit-release lower balance. Origin audit 1be45a28bab7d4de463287de2070ff5e308e39b3: actual XAU origin missing from old ledger; audit-only fix RESEARCH_V5_ORIGIN_AUDIT=1 yields exact financial parity 2442 orders, 3328 equity marks, 48/49 added-family baskets in 2020. Old CP17 XAU origin attribution is unreliable, not evidence of no addon fills. BTC bull compression loss aggregate CP17 but positive 2020; never disable from hindsight alone. Adaptive prefix 6133424085c5c8365b9129a685a4a96c25b3fabb exact 1104 orders, 1502 equity marks, 18624 daily features, 246 admission rows before cutoff; not causal parameter selection or independent OOS. CP22 audit 0aa59792246dd0b99d3a6d68d6b8c4a8b9b581af shows 1048/1060 recorded open-close events in 1s, not necessarily client requests; actual broker capacity/stopout unverified.
**Resume next:** preserve CP17 uncapped policy. Build new causal family-level opportunity/selection engine with genuine bull/bear/sideways/recovery strategy modules and prospective mature-outcome scoring. Restore corrected full-history origin attribution, train then lock and validate on physically separated windows. No retrospective rule choice, no loosened risk caps or artificial ten-position cap. Full continuous $100 paired native+MC only after candidate screening. CP22 requires actual FP Markets DEMO read-only probe metadata (CP14) and controlled broker execution tests; do not request credentials or alter LIVE/VPS. No jobs running. No new full historical saldo or promotion.


## CP23–CP32 terminal research cycle (latest)
Evidence index 9639608f5a67118da78f493b528a1b3a16a3a710; full paired terminal 52566f5dd8001cec47be434fcbf5f497fc6f2e6a. Archive RIZAN_V5_CP23_CP32_20261202.zip, SHA256 3f684d65e1e966169035463eee5aca34295d18eddd429a4427be936acdc07a28, 178284311 bytes, 602 verified manifest files plus manifest. Raw receipts and four runtime ZIPs included; private M1 CSVs excluded. 38 terminal receipts, 34 valid; four initial CP29/30 inactive evidence wiring cases invalidated and rerun. 480000 MC evaluations total, 416000 valid, 336000 distinct equity-series evaluations (21 series), sampled-equity bootstrap only. Causal core 10197 assertions, phase/cap 20014 assertions, D1 synthetic fixture 133 assertions; exact bounded all-asset prefix 1161 orders,1516 equity,2576 regime,1802 decisions. Registry ten families; not full legacy module registry. CP28 training failed paired frequency/balance. Two chronological fallback folds retained UNCAPPED40; not independent OOS or rolling parameter refit. CP29 native one-way readiness checks found no qualified handoff through 2014, cost2 MC60.38%; native reversible lifecycle incomplete. CP30 actual dynamic caps reduced DD but lower balances/frequency. CP32 12 synthetic 2027–2037 daily paths passed regime/prefix fixtures; two one-year native bear M1 stress scenarios lost capital and MC>60%, not full eleven-year wallet simulation.
Full CP31 CHAMPION_REBUILT with unchanged incumbent Seed/handoff, adaptive caps and prospective handoff OFF: B1 $779153816.0664943 DD31.58565699 MC50.31514627 margin49.01065996 2876 baskets 1148 max positions; B2 $270052198.2797614 DD35.62465351 MC56.16023271 margin49.62144861 2846 baskets 1094 max positions. $100 continuous no deposits 2012–2026-11-13. Both main full-period numeric checks pass, but growth freq12.47/12.49, balances -3.17/-7.79% relative CP17; no promotion. Exact pre-handoff parity 3482 orders/12416 equity marks against archived CP17, not prospective seed certification. Gross notional billions remains unverified by broker. 
**Resume next:** keep CP17 UNCAPPED40 benchmark $804.627m/$292.861m and uncapped research policy. Prioritize exact Bear R3 integration using its frozen source and genuine causal family-level shadow evaluation; generic XAU Bear24 is NOT R3. Generate prospective seed signals/config selection without hindsight, complete reversible phase lifecycle and broker-certified execution. Improve EUR/BTC opportunities without loosening caps; native actual paired tests, forward folds, real tick/stopout, independent OOS and full future stress before promotion. No research processes running. Frozen V4/R3, CP17, main, VPS and LIVE protected.


## CP33A–CP33B partial checkpoint — Growth Recovery Engine
Audit commit 91d341ac4181795738e5a54c7f7db9923a0495f4; file CP33A_CP33B_RUNTIME_AND_ARCHIVAL_AUDIT_20261202.json. Actual local execution: downloaded pinned self-contained V4 artifact 15477320101 and CP17 artifact 15585443711, verified 187 manifest hashes each, ran early-risk/adaptive-growth/V3 selftests (six PASS outputs per runtime, includes V4 capacity and speed bitwise fixture). No fresh historical trading replay, no new MC, no raw receipt restoration. CP17 runtime ZIP SHA256 matches prior lock; V4 downloaded ZIP SHA256 recorded. Source of prior receipts: V4 B1 16e13b98decb2576658bf1809d0a603fc04a49ea, B2 812f54b9595eb26fd3e633397fdf079b41f9a0dd. V4 MC P95 68.335%/74.174%; both fail. CP17 remains incumbent. Archival B1 handoff V4 $1.228798m vs CP17 $1.077104m, subsequent growth multiples 2351.18x vs 747.03x; 89.69% of log terminal gap lies after handoff (accounting, not causal effect). B1 basket count 2846 vs 2844, V4 orders 492013 vs CP17 fills 145996, requires ledger comparability. V5 cost2 retention 36.40% vs V4 84.50%. Both growth rates below 15 baskets/month. No new candidate promoted.
**Resume HERE:** restore exact RIZAN_V4_VERIFIED_NATIVE_INPUTS_20261201.tar.zst (SHA256 8fd47b71a5deb93e0d1956467d8296e8e11ab272895fdb65b4bf247aaa74f09a) or canonical source archives + extensions; restore raw receipts from RIZAN_V4_FULL_B1_TERMINAL_CHECKPOINT_20261201.zip, RIZAN_V5_CP17_UNCAPPED40_20261202.zip and prior archives. Current runtime lacks private M1 feeds, profile/seed/tapes and dotnet SDK, but downloaded native executables run. Use run_native_v4_speed_verified.sh with exact pinned hash inputs; execute fresh V4 both costs and CP17 both costs, then full V5 gate-off parity. Follow locked ablation protocol in CP33 audit, add binding-constraint telemetry before optimization. Retain hard margin<=50%, floating DD<60%, MC P95<60%, full AND Growth frequency>=15, no artificial position cap, no deposits. CP33A financial replication and CP33B causal ablations remain OPEN. CP33C-F and CP34-36 not started. No jobs running, no changes to strategy sources, frozen refs, main, VPS or LIVE. No synthetic substitute data.


## CP33A canonical recovery COMPLETE; fresh financial B1 partial (latest)
Input checkpoint b4abf37ec59699a72c3e23ec8d08a2f562f1aa68, runner a9bb47e914bfe88ba9981c76458038531890f7a8, partial execution e469eea5c094c446b4fe5a8c7bd8b39a275d9d80. All 14,943,348 canonical M1 rows, exact frozen profile, both seed files, D1_756 gate, macro off and both tapes recovered with exact SHA256 parity. XAU tape regenerated natively. Private downloadable bundle RIZAN_CP33_CANONICAL_INPUTS_20261202.tar.zst, 183987326 bytes, SHA256 5d7852b1b4541d5ca126f8a07cf6ac203437f0a98af5fceed67831d40616c090, compressed integrity PASS; includes CANONICAL_SHA256SUMS. Recovery evidence RIZAN_CP33A_RECOVERY_EVIDENCE_20261202.zip SHA256 5321e92ebe38e683b7d79691d69a4a20a58a1ba08e4dec2eaf692aae7df57ce4, 10 files including raw partial native.log, restoration helpers and control runner. Actual V4 B1 run requested full 2012-2026 but per-attempt timeout 210 seconds stopped it at 2020-04-01 ($6,091,297.375756186, 6044 requests, 0 open positions at that mark); exit 124, 100 monthly marks, log SHA256 fa797061a56b96140c9edb9f2f104afb7c7a29222ecb2bc51383e70c92be8d02. This is NOT a terminal receipt or successful fresh full replication. No new MC, no new candidate, no running job. The previous missing-input blocker is resolved. 
**Resume HERE:** extract the canonical bundle into isolated research root, download pinned runtime artifacts 15477320101 (V4) and 15585443711 (CP17) into runtime_v4/ and runtime_v5/. Copy run_cp33_control.sh into root, run `bash run_cp33_control.sh VERIFY` (already passed locally), then run each of V4_B1, V4_B2, CP17_B1, CP17_B2, V5_OFF_B1, V5_OFF_B2 sequentially, allowing sufficient per-case compute instead of 210s timeout. Never overwrite evidence; no jobs left at end. If any receipt hash differs, investigate before ablation. Proceed with the previously locked CP33B one-factor ablation and CP33C-F only after full financial controls. CP34-36 remain open. CP17 incumbent and all protected refs/LIVE/VPS unchanged.
