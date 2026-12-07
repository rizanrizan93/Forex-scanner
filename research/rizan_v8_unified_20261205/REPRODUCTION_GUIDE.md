# RIZAN V8 · SOURCE15 native tranche

The branch starts at RIZAN V7 CP19 `1020ad38e2d9748f79520f98da488d53525b0b53`.
The native substrate is CP56, with existing CP52 MARGIN_ONLY mode. Build inputs are pinned by `prepare_cp56.py`. The native project compiles the opt-in overlay alongside its existing portfolio authority. The legacy runner is available with the overlay disabled, and the build script can also produce the unmodified baseline.

Use .NET 8, Python 3.11+, NumPy 2.3.5, pandas 2.2.3 and Numba 0.64.0. Provide the private canonical M1 CSV files from the verified input bundle. Its SHA-256 is `382c8ee10b31ad7e7835993a5c67c5d0ee48fdb0dc87170f9d157287e6690477`. The runner checks the three individual market files and both original SOURCE15 signal files.

```bash
work="$(mktemp -d)"
v8=research/rizan_v8_unified_20261205
git fetch --no-tags origin 46c0a465414748ca221b7886e19253bac311bfc0 5b1579ca6ac87adbbb67691cba4d32ea6ee2cdfe 03e574f523c4bf63ca42520a94472af1dc3130ad 64f4b0a992ec99d2c441b7e804a39bff5e2e3e34
python "$v8/prepare_cp56.py" "$work/native" --dotnet "$(command -v dotnet)"
dotnet "$work/native/build/NovemberReplay.dll" --unified-selftest
python "$v8/restore_source15.py" "$CANONICAL_INPUTS" "$work/source15"
for cost in 1 2; do
  for arm in fixed adaptive persistent concurrent configuration; do
    python "$v8/run_replay.py" "$arm" "$cost" --inputs "$CANONICAL_INPUTS" \
      --source15 "$work/source15/cp17_source" --dotnet "$(command -v dotnet)" \
      --runtime "$work/native/build/NovemberReplay.dll" --output "$work/B$cost/$arm"
  done
done
python "$v8/audit_results.py" --inputs "$CANONICAL_INPUTS" --output "$work/receipts" "$work"/B[12]/*
```

Use one replay process at a time. Two concurrent shells could exhaust the 2.5 GiB managed heap limit during the construction of the XAU or EUR bar arrays. The reruns use a 4 GiB managed heap limit and preserve the strategy and cost flags.

The two modeled MC methods resample sampled equity and daily regime blocks. Both retain their prior seeds, window sizes and path counts. Order ledgers in the raw receipts are reconciled against the same starting $100 wallet. Source15 shadow observations are separate from wallet cash and their results are available only after the two modeled outcomes mature.

This tranche exercises EURUSD/XAUUSD single-entry contracts. The registry records historical family selection, native runtime provenance and the basket strategies awaiting adapters. Broker capacity, independent prospective evidence and controller-in-loop market-path Monte Carlo remain to be validated.

For the two minimum-lot recovery arms, use `fixed-recovery` and `configuration-recovery`. For the paired-mean evidence gate, use `configuration-mean`. The numbered preregistrations detail each isolated change.

For a physical prefix use `--variant prefix`. It truncates all three market inputs and the two SOURCE15 tapes at 2021-01-01 UTC before starting the native process. `--variant shock` perturbs the first seven calendar days of 2021 by multiplying all market OHLC values by 1.1 and holds the independent SOURCE15 signals constant. Give each variant a separate output parent so it has its own native signal cache. Run the `legacy` arm with the original build and with the overlay in separate output parents for the disabled-control comparison. The validator compares filled orders, cash and sampled equity before 2020-12-30 UTC and the complete original and disabled-overlay legacy receipts.

## CP23

Run `xau-basket-fixed` and `xau-basket-concurrent` with costs 1 and 2. Keep their outputs together under a canonical parent for native tape caching. The basket uses existing native XAU origination, staged order lifecycle and shared V5 capacity; both cost arms simulate the existing legacy macro-off fixture.

If a CP20 or CP22 `--variant shock` copy survived but the original market archive is unavailable, `restore_canonical_from_shock.py <shock-run>/inputs <fresh-output>` verifies the exact SHA-256 of each recovered feed. The CP22 shock directory also includes the two unmodified SOURCE15 tapes under `seed`. Copy `base40057_symbol0.bin` and `base40057_symbol1.bin` as `source15_symbol0.bin` and `source15_symbol1.bin`; `run_replay.py` checks their expected hashes. Do not exchange a shock-run cache with a canonical-run cache.

CP24 enables `three-asset-basket`. CP25 enables `fixed-headroom` and `three-asset-headroom`. Use the same prepared build and canonical cache rules. The V5 authority preserves the high-water mark. CP25 sizes to a fraction of projected stressed room before the existing 45% freeze. See the preregistrations and terminal receipts for the exact policy, source pins, random seeds, and replay outputs.

CP26 adds `three-asset-regime` using the existing completed-day market kernel. CP27 adds `three-asset-sizing`, which changes SOURCE15 risk selection using settled paired evidence without changing entry ordering. CP28 screen is a separate proxy run with `screen_contract_geometry.py`; it does not simulate a shared wallet.

Use `three-asset-compound` for the bounded upward sizing trial and `three-asset-eur` for the F0245 adapter ablation. Both compare with `three-asset-sizing` using the same market and tape hashes. Use separate cache parents for any physical prefix or perturbed market run.

CP31 uses `three-asset-persistence` and compares with CP27 on path B at both cost levels. Use `--path A` with `three-asset-sizing` for the legacy deterministic alternate intraminute path. Keep its receipt out of the paired path B leaderboard.

## CP31 recovery and CP32 native recipes

CP31's two original raw replays were recovered as terminal. The JSON receipts were regenerated with the pinned sampled-equity and daily-regime bootstrap seeds. Do not rerun those native replays to reconstruct the leaderboard. Use `growth-static08` and `growth-fast10` for paired CP32 runs on path B and compare with the CP31 receipts. These use the original CP33/CP39 formula kernels with unified CP31 activation and shared portfolio risk.

The independently hashed input archive `RIZAN_V8_CANONICAL_CACHE_CP31.zip` contains canonical feeds, SOURCE15 tapes, native tape cache, two compiled runtime snapshots and their manifests. Its SHA-256 and recovery routes are in the resume file. Check the archive hash, then the entry hashes, before use. Put the two verified native caches beside the new run directories, never with different input hashes or a perturbed replay. Use the previous private original input bundle or the versioned recovery script if the workspace cache is absent.

## CP32–CP34

The six CP32–CP33 paired native receipts and checksums are indexed by `CP32_CP33_TERMINAL.json`. CP33 exposes `btc-recovered-low`, reusing the pinned original CP34B LOW router and lifecycle on the CP31 wallet. Its signal attribution is captured in the native `receipt.json.cp34b_recovered.json` sidecar. The terminal audit preserves family counts and the sidecar SHA-256.

Run `xau-matured-edge` for CP34. The optional XAU selector uses the same signal tape, contract geometry, sizing and V5 risk authority as CP31. The shadow builder uses modeled within-tape M1 outcomes. A pair enters the decision state only strictly after both scenarios have closed. The selector self-tests cover prefix equality and reversibility.

To reproduce prior binary identities, check out the source checkpoint for the experiment rather than building a later overlay. A terminal entry's `raw_receipt_sha256` binds the original native gzip artifact. The per-run JSON files include the annual wallet, Monte Carlo seed variants, symbol contribution, ownership, and cash reconciliation, and can be verified independently of the raw artifacts.

## CP34 terminal, CP35 and CP36

CP34 receipts show that XAU paired evidence restores trades in otherwise excluded regimes. It still suffers a material stop in compounded activity after the last orders recorded in the terminal audit. CP35 tests common paired geometric ranking with `cross-module-rank`. CP36 isolates an earlier headroom throttle in `drawdown-headroom`; it inherits CP34's fixed proposal priority and preserves the original drawdown and margin limits. Use paired costs for both. See the preregistrations for their isolated changes.

CP34 passed the normal-cost physical input prefix and the original future-market perturbation before 2020-12-30 UTC. See `CP34_NATIVE_CAUSAL_VALIDATION.json` for input and receipt SHA-256. The next validation pass uses `--shock-start 2016-01-01` to perturb a period when the candidate still trades.

For CP37 use `--path-seed` with the listed preregistered unsigned seeds and distinct output directories. Reuse the canonical raw market and SOURCE15 tapes; the original native path A/B is selected when the flag is omitted. A simulation made with this flag exercises the original controller and modeled fill process under changed high/low order within each candle. Two seeds per cost are a sensitivity pilot.

CP38 `rank-with-headroom` combines the exact tested CP35 ranking and CP36 projected headroom policies. Its paired cost receipts and CP36 controls are indexed by `CP36_CP38_TERMINALS.json`.

CP39 `r8-causal-sweep` uses the pinned R8 generator on one unbroken EURUSD warmup, preserving the original H1 sweep length, native geometry and directional contract as a module. Run `python prepare_r8_sweep.py --inputs ... --source15 ... --out ...`. Verify the generated manifest against `CP39_R8_SWEEP_SIGNAL_AUDIT.json`. Point `run_replay.py --r8-tape` at the generated directory. The original SOURCE15 tape remains unchanged and the runner records a separate hash for the augmented native input.

Audit the four complete CP37 native path runs with `python audit_controller_path.py --output CP37_CONTROLLER_PATH_PILOT_TERMINAL.json <four run directories>`. The audit checks the two preregistered seeds at both costs and verifies financial reconciliation. The result does not provide a P95 estimate.

The paired fee arm follows the pinned CP56 `RESEARCH_COST` convention. The modeled bid/ask spreads still come from the canonical quote model: XAU uses its CSV spread, EUR a fixed modeled spread, and BTC a price-relative modeled spread. Do not equate the paired fee results with a run where the quote spread itself was widened.

CP40 uses the same hashed R8 tape with `r8-qualified-rank`. It admits R8 only after the preregistered settled paired-cost requirement, and then uses the common CP38 proposal priority.

CP38 has two completed native causal diagnostics at normal cost. Use a physically truncated `--variant prefix` run and a separate `--variant shock --shock-start 2016-01-01` run under the original CP38 DLL. Compare closed orders, cash and sampled equity strictly before the documented dates. The 2016 shock changes the ending balance while preserving its incoming financial history. Use `CP38_NATIVE_CAUSAL_VALIDATION.json` for exact counts and hashes.

CP40 is terminal at both costs. Its source-pinned R8 tape generates positive direct R8 P&L inside both tested wallets, while the shared-wallet results regress against CP38. The receipt archive listed in the resume file includes manifest-verified raw replays and pilot metadata for the current research session.

## CP41 and CP42

Run `python audit_edge_recovery.py --runs <original run parent> --out CP41_EDGE_RECOVERY_AUDIT.json` against the original CP35/36/38/40 raw ledgers. It verifies each raw receipt SHA-256 first. Legacy benchmarks use the archived evidence already retained by the project. Treat unique or overlapping fills as observed outcomes of different bankroll paths.

Use `rank-minlot-recovery` and `rank-defensive-edge` under the same canonical work parent as CP38. Run both costs with the ordinary CP56 runner. CP42 admits only an exactly normalized minimum lot under a fully flat book and a conservative validation of the original CP13B budget. It separately tests a prospective-evidence filter for ordinary SOURCE15 trades once defensive drawdown is reached. Verify the complete replay with `audit_results.py`.

## CP43 to CP48

CP43 tests original native XAU staged basket restart under the CP13B minimum-child room rule. A restart uses the matured 32-observation XAU score for the signal minute. The authority counter records approved admissions. CP44 evaluates joint sizing and occupancy priority. Inspect both paired terminals before promotion.

Use the original pinned CP51 allocator via `rank-cp51-compound`. Use `rank-occupancy-only` for occupancy priority on the CP38 sizing control. The opt-in `--wider-spread` cost-2 run doubles the native XAU, EUR and BTC bid-ask widths. Put its summary in a separate directory from the default fee pair.

CP48 uses `--regenerate-source15` on a separate physical prefix or shock run. The fixed archived filter flags first reproduced both canonical SOURCE15 tapes byte-for-byte. The 2016 market shock regenerates them and lets the original C# routers rebuild their signal caches from the physical market variant. This tests the modeled generator and admission pipeline in the historical dataset.

To reproduce the completed CP48 diagnostic, use `audit_regenerated_source15.py` with the original CP38 canonical run, the verified original SOURCE15 directory, and the two newly regenerated physical variants. It checks the tape prefixes, the three financial sequences, and that the shock changes the terminal wallet.

To test the CP46 sparse regime prior use `rank-pooled-regime` with both ordinary fees. CP46 uses exact-bucket precedence and can fall back to the same family and side only while exact-bucket evidence is sparse.

CP49 `rank-xau-downside-guard` is a dedicated reversible cap for native XAU baskets during deterioration. Run on the canonical tapes with both ordinary fees. Its hypothesis was preregistered after the original CP38 settled order ledger was attributed by instrument in the 95 days following the actual high-water mark. The 95-day interval is for research reporting. The entry rule uses the current governor mark and strictly settled basket outcomes.

The CP47 doubled-width receipts are recorded under `receipts/wide-spread`. Keep them separate from canonical paired costs when comparing or reproducing the result.

CP50 uses the source-aligned overlapping family contracts in `CP50_ORIGINAL_V4_CONTRACTS.json`. Use `rank-v4-contract` to isolate original bracket geometry and holding duration. Use `rank-v4-contract-risk` to add the original nominal risk indices under the identical hard authority. Both use exactly the canonical SOURCE15 tape and data hashes.

CP49 is the canonical V8 stress leader. CP51 validates its wider-spread robustness, regenerated pipeline and repeatable seeded native execution. Use `run_cp51_paths.py --runs <canonical run parent> --inputs ... --source15 ... --runtime ... --dotnet ... --output ... --batch 2` for the first two paired seed indices. Increase `--batch` to the intended cumulative index count to continue. The driver verifies existing exact seeds, receipts and control pins before starting missing pairs. Keep the conditional execution distribution, wider-quote stress and independent market-data validation distinct.

CP51 uses the same CP49 runtime, verifies identical modeled financial prefixes after regenerating both signal families, and separately runs doubled quoted widths. The CP51 wide stress result fails the two resampling gates. The path manifest records conditional intraminute results independently from this additional spread scenario.

CP52 `rank-xau-intermarket` adds strict completed EURUSD daily direction confirmation only for otherwise rejected sparse native XAU signals. The CP49 modeled risk authority and no-reset controller are retained. Run both ordinary cost arms before proposing promotion.

CP53 `rank-friction-aware` isolates a causal defense conditional on observed quote friction relative to stop distance and current drawdown. Compare both ordinary costs and a separately stored cost-2 widened-spread scenario against CP49.

Run `python audit_rolling_selection.py --receipts receipts --output CP54_ROLLING_SELECTION_DIAGNOSTIC.json` to reproduce the chronological held-forward checks of independently continued native wallets. Each fold reports the continuation of its own native wallet. No concatenated terminal wealth or new production switching policy is created.

## V9 CP55

V9 port uses an opt-in native recovery sizing path with the existing order authority. Verify canonical input and SOURCE15 hashes before building. The five arm names in `V9_CP55_STRUCTURAL_ABLATION_PREREG.json` each accept normal and cost-2 replay. Run the native self-test first. The CP49 financial receipts serve as the already-reconciled control. The native V5 gate records approved structural admissions by symbol and counts those after the original freeze. Its one-budget request uses the existing budget envelope explicitly before revalidating immediate costs and risk on the normalized request. CP53's previously interrupted receipts were found terminal and verified without rerunning.

For CP56, run `prepare_v9_cp17b.py --inputs ... --source15 ... --output ...` against verified canonical data. Validate the two hashes and 3,321 risk annotations in the committed manifest before invoking `v9-cp17b-donor` and `v9-cp17b-native` with `--cp17b-tape <generated output>`. The old handoff marker is not used.

CP76 uses the same verified CP17B tapes and canonical M1 cutoff. Build `prepare_cp56.py <original build directory> --dotnet <dotnet> --baseline` for the historical attribution control and `prepare_cp56.py <unified build directory> --dotnet <dotnet>` for the challengers. The tested CP76 source is pinned in commit `758d2d3a5dc9f1871c6c16ae24b7bce96a05ccf9`. Invoke `run_replay.py legacy 1` and `legacy 2` with `--cp17b-tape` and the original build DLL. The runner checks the hash of the reconstructed legacy profile. This control retains the original irreversible handoff for attribution. The unified challenger uses `run_replay.py v9-cp17b-donor <1 or 2> --cp17b-tape <verified tape directory> --cp17b-native-budget <headroom or full>` with the unified DLL. Each run also needs `--inputs`, `--source15`, `--dotnet`, `--runtime`, and `--output`. Use `headroom-B1`, `headroom-B2`, `full-B1`, and `full-B2` as challenger directory names and `B1` and `B2` for the original. Repeat B1 with the challenger flag omitted in `control-B1`. Run at most two full replays concurrently on a 10 GB worker. Generate the six audit receipts with `audit_results.py` and then run `audit_cp17b_recovery.py --legacy <legacy output parent> --runs <challenger output parent> --control-runs <CP56 output parent> --receipts <new audit outputs> --runtime <unified DLL> --output V9_CP76_CP17B_NATIVE_BUDGET_TERMINAL.json`. The control reference must contain `v9-cp17b-donor-B1` and `v9-cp17b-donor-B2` raw outputs.

For CP77, build the unified DLL with the paired-loss source from commit `c21cb064e4f14057ddc4014312fb1f90c99c7038`, run the native self-test, and use the same CP56 donor control inputs. Add `--cp17b-xau-paired-loss` instead of the CP76 budget modifier and use `B1` and `B2` directories. Generate the two audit receipts with `audit_results.py`. Run `audit_cp17b_paired_loss.py --runs <CP77 output parent> --legacy <CP76 rebuilt legacy parent> --controls <CP56 output parent> --receipts <new audit outputs> --runtime <CP77 DLL> --output V9_CP77_CP17B_PAIRED_LOSS_TERMINAL.json` to check provenance and join actual growth fill sizes to the compared wallets.

For CP78, build at `1422352dbfd795d6dcaaed03472289cc90af69f2` and run canonical CP56 donor costs 1 and 2 with `--cp78-xau-trace` in `B1` and `B2` directories. The native run emits a `receipt.json.cp78_xau.json` sidecar. From the checkpoint containing the audit script, use `audit_cp78_xau_funnel.py --legacy <CP76 legacy output parent> --traces <CP78 trace output parent> --output V9_CP78_XAU_MATCHED_ROUTING_TERMINAL.json`. It requires exact financial hashes for each historical and traced control replay.

For CP79, build at `37106b0ca503e84f4ff87bde2d30dd679a44b6e9` and run the native self-test. Run the same canonical pair with `--cp79-xau-direction` in place of the trace switch. Use `audit_results.py` to generate the paired receipts, then `audit_cp79_volatile_direction.py --runs <CP79 output parent> --controls <CP78 trace output parent> --receipts <CP79 audited receipts> --runtime <CP79 DLL> --output V9_CP79_XAU_VOLATILE_DIRECTION_TERMINAL.json`.

CP80 runs four independent modifiers against the same CP56 donor. For the paired shadow policies build at `490d54c45aeb9f36689c86f669f94b6768ae6e4e` and use `--cp80-seed-policy rank` or `--cp80-seed-policy veto`. For realized-loss budget variants build the integrated source at `0affe62112dce7eaf1382470d24228995237808e` and use `--cp80-loss-budget seed` or `--cp80-loss-budget shared`. The two flags are mutually exclusive. The tested loss-budget DLL was built from the CP79 overlay plus that exact isolated loss-budget patch before integrating the separate dormant rank/veto flag. Keep outputs in `<mode>-B<cost>` directories, with cost 1 and 2, and repeat B1 with both flags omitted for financial control parity.

Generate compact receipts with `audit_results.py`. Run `audit_cp80_loss_budget.py --runs <batch parent> --controls <CP78 trace parent> --receipts <audit output parent> --runtime <tested DLL> --disabled-control <matching runtime's control-B1> --output <terminal JSON>`. The upstream rank/veto batch uses `--source15-policy` and requires its own upstream DLL and exact disabled control. The annual figures and drawdown intervals come from each continuous wallet. CP80 settlement and shadow rules only use available past outcomes. Independent prospective validation of the historical donor catalog remains open.

For CP81, build at `e61f5d1a092912c0997276c8aad5b5825ace380a` and run the native self-test. Use the same CP17B donor tapes with `--cp81-xau-opportunity route` or `--cp81-xau-opportunity route-minimum`; each modifier automatically enables the CP80 SOURCE15 veto baseline. Use `<mode>-B<cost>` directories and repeat B1 with only `--cp80-seed-policy veto` in `control-B1`. Generate the four compact receipts using `audit_results.py`, then run `audit_cp81_xau_opportunity.py --runs <CP81 output parent> --controls <CP80 upstream rank/veto output parent> --receipts <CP81 audit receipts> --runtime <CP81 DLL> --output V9_CP81_XAU_OPPORTUNITY_TERMINAL.json`. Count restored opportunities at the next eligible event and join resulting fills by native ownership label. The minimum-lot adjustment acts within the original outer authority and does not alter high-water state. Independent prospective validation of the historical catalog remains open.

For CP82, build at `bf52687fdfbaee8198b65d24d5ac110cdc4bd14d` and use `--cp82-vintage-reroute --xau-vintage-context <verified CP68 context.csv>` with the same CP17B donor. Retain the adjacent context manifest. Use `vintage-B1` and `vintage-B2`, plus a disabled `control-B2` with only `--cp80-seed-policy veto` for parity. Audit with the CP81 script using `--vintage-context <same CSV>` and the CP82 DLL. The fallback uses archived yield observations on the subset of declined incumbent intents and keeps the CP80 SOURCE15 veto. Historical release-calendar validation remains incomplete.

For CP83, build the unified runtime at `d80ad7cbd68b46694f54b39a3141d7aabd5e4547` with `prepare_cp56.py` and run `--unified-selftest`. Use canonical `v9-cp17b-donor` path B and the verified CP17B donor tape for both costs. Pass `--cp83-daily-quota fills` or `--cp83-daily-quota off` into `run_replay.py`, using `fills-B1`, `fills-B2`, `off-B1` and `off-B2` as the run directories. Replay both controls as `control-B1` and `control-B2` with `--cp80-seed-policy veto`. Produce four candidate receipts with `audit_results.py`, then run `audit_cp83_daily_quota.py --runs <run parent> --receipts <audit directory> --output <terminal JSON>`. The audit checks exact raw control hashes at both costs and compares filled SOURCE15 signals across whole-wallet paths.

For CP84, build from `a66e04c6cecda64570873ebea142827222ddc46b` and use the same CP17B donor inputs. Run `--cp84-directional-veto` as `directional-B1` and `directional-B2`. Replay the same-runtime controls as `control-B1` and `control-B2` with `--cp80-seed-policy veto`. Use `audit_results.py` for the two candidate receipts and `audit_cp84_directional_veto.py` with the same arguments as the CP83 audit. The native labels identify actually restored fills. The audit reports their realized P&L separately from whole-wallet growth.

CP87 evaluates maximum growth on the recovered 8962 donor. Extract Actions artifact `15432300301`, SHA-256 `37d68d958b7e8301f4cdaebe2386e5d7a4096cc4d074d20578d40826bc068117`, to use as `--donor`. `prepare_max_growth_replay.py` verifies the original C# tree and rebuilds the V4 speed runtime. Use `--control` to rebuild the original runtime, or omit it to add the diagnostic. Use `run_max_growth_replay.py <control|full|growth|expand|full-regime> <1|2> --inputs <canonical inputs> --donor <extracted artifact> --dotnet <dotnet> --runtime <DLL> --output <new run directory>`. The parent directory must already contain the pinned full-period signal caches. `growth --growth-scale 1.25` holds the original bootstrap and increases its successor's nominal XAU and EUR risk sizing by 25%. `full-regime` drops the USD 5000 capital condition at the original completed-day D1 handoff. The original diagnostic build is pinned at `90cf5ef22763b2750131c270fddd83bf775c971d`. Build `7288bb97e9862f764256aa3cf0fb1def4bee1182` to distinguish a confirmed modeled margin refusal with zero executed volume from an uncertain broker result. Run `audit_max_growth_replay.py` on the finished output directories. It checks actual ledger cash, requests versus fills, continuity and quarantine status before reporting the simulated results.

For CP57, run `prepare_v9_10512.py --inputs ... --source15 ... --output ...` and compare the committed manifest. The archive's verified restore code maps each expanded identifier to an economic family and original bracket variant. No stored admission code is imported. Use `v9-10512-causal --archived-geometry <generated output>` on both costs. Regenerated input prefixes of both donors were checked before native financial execution.

## V9 CP58 native XAU attribution

Run `v9-xau-off-control` and `v9-xau-qualified` at cost 1 and cost 2 with the same canonical inputs, SOURCE15 tapes, and common CP49 authority. Use the native self-test to check strict outcome maturity, sparse-regime pooling and reversal before the paired runs. The first arm is a factorial control. The second arm applies its paired evidence rule only to native XAU basket admission. SOURCE15 XAU and BTC remain in both.

Run `audit_v9_growth.py --runs <run parent> --canonical-xau <verified canonical XAU CSV> --base-xau-tape <canonical run parent's fresh_xau_tape.json> --out <file>` against verified JSON summaries and the matching raw receipt archives. Add `--include-cp58` once both pairs are terminal. The CSV direction flags are read by this audit only. The historical macro recipe and availability limits are in `CP33B_XAU_MACRO_PROVENANCE_ACTUAL_20261203.json` at the pinned donor commit. Replay eligibility still excludes those flags.

The private `RIZAN_V9_CP55_CP58_NATIVE_RECEIPTS.zip` contains the twenty native terminal receipts, exact compiled C# inputs and binaries, profiles and derived tape manifests. Verify the SHA-256 in the resume state and the included `SHA256SUMS`. If the workspace archive has expired, use the pinned donor and base source, research overlays and verified inputs to rebuild. Compiler paths may affect binary hashes on a different machine, so reconcile wallet ledgers as well. The raw modeled market files remain in the independent canonical input bundle.

## V9 CP59 original V4 swing source recovery

Build from this checkpoint using the ordinary CP56 overlay. Run `v9-v4-swing-calendar-free` and `v9-v4-swing-original-router` at costs 1 and 2. Their XAU routing receipts are under each run's `router-audit/xau_router.json`. Their financially prepared baskets are tagged via the tick-to-origin map in the unified receipt. The canonical minute data, CP49 limits and ranked competition are identical. Use a separate output parent and `--variant prefix --regenerate-source15` on the original-router arm for the physical source and native prefix diagnostic.

## V9 CP60 original SMC250 compression donor

Run `prepare_v9_smc250.py --inputs <canonical> --source15 <verified SOURCE15> --output <new directory>`. It extracts the original aggregation and generator from the pinned donor commit. The raw tape must match the frozen 531-row SHA-256 and the 271-row physical 2019 prefix. Run `v9-smc250 --smc250-tape <generated directory>` with both costs. The dedicated donor keeps its own original daily attempt limit and uses shared CP49 capacity, original SOURCE15 modules, ranked admission, and no historical $250 handoff rule.

Run `audit_v9_donors.py CP59 --runs <canonical runs> --prefix <physical prefix run> --output <receipt>` against the audited native receipts to reconcile V4 routing, fills and the financial prefix. Run the same audit with `CP60` and the SMC250 pair to attribute donor fills.

## V9 CP61 original R12 native growth settings

Run `audit_v9_donors.py R12_HISTORY --output <attribution>` to verify and attribute the pinned original SMC250/R12 ledger. Run `v9-r12-growth` with the CP61 build and both costs against the same canonical/source15 inputs. Verify the independent `--early-risk-selftest` and `--unified-selftest` before replay. After auditable terminal receipts are generated, use `audit_v9_donors.py CP61 --runs <canonical runs> --output <terminal>` to compare with the calendar-free CP59 control and the existing CP49 paired benchmark.

## V9 CP62–CP65 XAU native duration, source continuity and regime

Run `v9-xau-swing-hold`, `v9-xau-displacement-full` or `v9-xau-d1-756-regime` under the canonical paired-cost configuration with the current research overlay. The first tests the original multi-day holding windows with native rollover and an aligned secondary evidence horizon. The second changes the source activation of the original H1 displacement family. The third imports the exact frozen V4 closed-day D1_756 kernel and applies it reversibly to the native XAU incumbent only. The unified self-test checks the warmup, prefix consistency and expiry of its availability window. Run `audit_v9_donors.py CP62`, `CP63` or `CP65` to reconcile the corresponding pair. Hold deadlines execute against the next available modeled quote when a market gap prevents a timely execution.

For independent alpha screening, run `screen_v9_xau_swing_alpha.py --input <canonical XAU CSV> --output <diagnostic>` with NumPy, pandas and Numba. The online selector requires fully matured costs 1×, 2×, and 2× with widened quotes before training. The raw signal and selection prefixes are recomputed from truncated data. The receipt contains shadow outcomes only.

## V9 CP66–CP68 native incumbent XAU admission

For CP66–CP67 run `screen_v9_xau_incumbent.py --xau <canonical XAU CSV> --eur <canonical EUR CSV> --tape <CP59 fresh_xau_tape.json> --output <diagnostic>`. The terminal pins the native candidate cache and both market files. Read the historical cohorts as per-opportunity returns in initial-risk units. The legacy direction flags never enter either online classifier. Keep the canonical raw candidate tape in chronological order at ingestion and verify the two market prefixes. One original cached block starts in 2019 after a preceding block ending in 2026. The provisional results with that ordering failed prefix validation and were discarded.

For CP68 obtain complete DFII10 and DGS10 archived observations by real-time period from ALFRED. The public route is `python fetch_v9_alfred_form.py --output <source directory>`. It verifies each ZIP's archive records and selected vintage dates, reuses the downloaded batches and builds a SHA-256 manifest. The authenticated route is `python fetch_v9_alfred.py --output <new source directory>` using `FRED_API_KEY` from the execution environment. The source interval includes warmup from November 2011 to the canonical cutoff month. Retain the raw exports and their manifest. Run `python prepare_v9_xau_point_in_time.py --real <DFII10.json> --nominal <DGS10.json> --tape <verified raw CP59 XAU cache> --output <context.csv>`. Pass both the context and its adjacent manifest to the runner via `--xau-vintage-context <context.csv>` and use `v9-xau-vintage-yield` at costs 1 and 2 in separately cached output directories. Verify timestamps and source coverage before native replay.

For `v9-xau-vintage-yield-news`, also provide `--news <calendar.csv> --news-coverage-from <UTC> --news-coverage-to <UTC>` to the preparer. The CSV columns are `event_id,publication_utc,event_utc,status`. Use one stable event identifier, strictly observable timestamps for each revision and explicit `scheduled` or `cancelled` status. Confirm coverage extends beyond both ends of the selection window. The native runner rejects unknown news state in that arm.

The CP68 validation receipt records 37 native self-test successes, data availability tests and exact replay parity with the disabled CP59 control at ordinary cost. The small H.15 availability fixture is excluded from canonical replay. The full yield-only financial pair and separate `--wider-spread` cost-2 run are terminal. Run at most two full replays together on the observed host. The source and context manifests pin the production-free research inputs. Use `audit_results.py` with distinct destinations for the ordinary and widened cost-2 outputs. Use `audit_v9_vintage_context.py --alfred <official form output> --tape <verified raw CP59 XAU cache> --output <receipt>` to reproduce the physical vintage prefix and future revision perturbation. The scope holds the raw incumbent candidate tape fixed. Use `audit_v9_vintage_filter_cost.py --xau <canonical XAU CSV> --tape <same candidate tape> --context <context.csv> --output <receipt>` to reproduce matched raw opportunities in initial-risk units.

CP69 tests the original two-US-federal-business-day floor using `--legacy-observation-floor` in the context preparer and vintage context audit. Apply the same matched raw opportunity audit to the resulting context. The screen and transform receipts record its failure to reach the preregistered late-window widened-stress qualification. The news arm remains pending verified calendar coverage and complete end-to-end validation.

## V9 CP70 BLS and FOMC calendar evidence

Run `audit_v9_news_archive_scope.py --cache <annual schedule cache> --tape <verified raw CP59 XAU cache> --context <CP68 context.csv> --output <search index>`. It uses the final annual BLS schedule only to locate source documents for the 105 event windows that overlap a yield-eligible incumbent proposal. Then run `verify_v9_bls_preannouncements.py --schedule-cache <annual schedule cache> --release-cache <dated archive cache> --scope <search index> --output <source audit>`. It compares each event timestamp to the next-release date announced in its prior archived official release and records missing or divergent dates. The resulting file is a source audit. Building the native calendar input requires the broader timeline of original announcements, revisions and cancellations, including FOMC release times and known coverage. A final published date is insufficient to infer what was known before an order decision.

## V9 CP71 XAU–EUR relative pricing

Run `screen_v9_xau_eur_residual.py --xau <canonical XAU CSV> --eur <canonical EUR CSV> --output <terminal>`. The script reads only priced fields, tests 64 contracts under the fixed CP64 three-cost execution model, and verifies full raw and decision prefixes against truncated market files. The terminal is a paired shadow screen. To reproduce the separate historical target audit, run `audit_v9_target_receipts.py --checkpoint <CP70 branch head> --output <audit>`. This reads tracked research JSON and the legacy companion CSV without rewriting archived sources.

## V9 CP72 verified yield as an extra confirmation

Compile through `prepare_cp56.py` and repeat `--unified-selftest`. Use `run_replay.py v9-xau-vintage-confirm <cost>` with the verified CP68 `--xau-vintage-context` and original market and SOURCE15 inputs. Audit the paired cost receipts with `audit_results.py`. The confirmation mode records `XauVintageConfirmedByPrice` and `XauVintageRejectedByPrice` telemetry for incumbent XAU proposals.

The CP73 source audit corrected the CP72 control attribution. In the executed CP72 build, three mode-specific flags outside `UnifiedSeedReplay.cs` did not include `v9-xau-vintage-confirm`. The archived CP72 balances reconcile for the code as run. Its differences from CP59 cannot isolate the effect of yield confirmation alone. See the correction recorded in the CP72 terminal. CP73 and CP75 pass their experimental switches separately to the same CP63 runtime arm.

## V9 CP73 initial XAU child capacity

Build the opt-in overlay with `prepare_cp56.py` and run `--unified-selftest`. Run `run_replay.py v9-xau-displacement-full <cost> --xau-child-scaling capacity` and again with `--xau-child-scaling paired`. Use result folders `capacity-B1`, `capacity-B2`, `paired-B1` and `paired-B2`, plus `control-B1` with no modifier. Leave all risk inputs as defined by CP63. Generate paired Monte Carlo receipts with `audit_results.py`, then run `audit_v9_child_capacity.py --runs <CP73 parent> --control-runs <original CP63 parent> --receipts receipts --runtime <CP73 DLL> --output <terminal>`. The research receipt reports virtual children inferred from actual filled XAU volume, original basket counts, post-cost profitable baskets and both capital trajectories through 2018.

## V9 CP74 range reclaims

Run `screen_v9_range_reclaim.py --xau <canonical XAU CSV> --output <terminal>`. The study compares fixed completed-bar range-reclaim geometry, causal online selection and three cost levels with non-overlapping shadow fills. Consult the two physical prefixes and the report for actual early-window profitability.

## V9 CP75 protected continuation

Run `run_replay.py v9-xau-displacement-full <cost> --xau-protected-add protect` followed by `--xau-protected-add scale`. Use `protect-B1`, `protect-B2`, `scale-B1`, `scale-B2`, and `control-B1` without the modifier. Build an isolated CP75 runtime and run the unified self-test. The same `audit_results.py` and `audit_v9_child_capacity.py --experiment cp75` commands verify native accounting and compare both variants. Keep the triggered protection acknowledgements, additional orders, accepted virtual children and realized basket results distinct.

The CP75 routing correction records the discarded timer-based implementation. For the financial physical prefix, run the normal-fee scale variant with `--variant prefix --regenerate-source15` under a fresh output parent without the full-run XAU or EUR tape caches. Pass the resulting directory as `--physical-prefix` to the child-capacity audit. The audit checks the three truncated market hashes, the regenerated SOURCE15 manifest and the native financial records before December 30, 2020 UTC.
