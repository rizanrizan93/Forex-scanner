# RIZAN_8962_INCUMBENT_INTELLIGENCE_FULL_B1_20261201
Research only. Parent original $2,742,460,110.3876724 freeze 99f79dd58f46392f4ccde11fb423085eec986d27 unchanged. Full B1 actual synthetic M1 Native C# replay completed with exit 0, 2012 through 2026-11-13T03:00:00Z. $100 continuous wallet, 1:200, no deposits, no errors/quarantine/accounting block, terminal open positions 0. No changes to main/LIVE/VPS.
## Full result
Balance 2889121804.3127027 USD (+146661693.9250303 USD, approx +5.35%). Floating DD 51.939758844627946%; closed DD 46.58753906644403%; max margin 48.73842030538444%; PF 1.9314165647619312; baskets 2846 (15.899441340782124/month over 179 touched months), 1318 XAU/1351 EUR/177 BTC; 492013 orders. All 15 annual balances positive. Ledger residual -0.0003113746643066406 USD. Min equity 85.5895. Handoff 2019-06-20T07:15:00Z, balance 1228797.5634998141. Phase A 1760 baskets through handoff; growth 1086 baskets, approx 12.2/month (calendar months touched June2019–November2026=90). Thus overall 15/month passes but growth-only frequency remains below target. Max simultaneous positions 2069, gross entry notional 17280631321.249546 USD, missing active instrument minutes 10768, stopout not implemented, no real-tick or broker capacity certification. MC 4000 moving-block sampled equity paths (24 log-increment blocks): DD P95 67.59259975518016%, DD>=60 762/4000=19.05%; still fails risk robustness. MC seed 20261201, not same random draws as earlier baseline MC. No production promotion.
## Annual end balance / annual floating DD / baskets
2012 4421.068 /28.61881445 /236
2013 76429.2115 /31.15844899 /224
2014 367750.4935 /31.01018193 /185
2015 728164.3145 /7.64967797 /228
2016 985467.1285 /5.12121026 /280
2017 1126907.8785 /4.16239438 /197
2018 1239039.2285 /4.72948492 /291
2019 4718805.370850431 /39.38837219 /202
2020 27911439.425173026 /47.21732627 /167
2021 37221690.64107631 /49.03010459 /143
2022 256665873.14401904 /35.28987335 /130
2023 467717921.42983377 /15.29644915 /122
2024 861714890.2427611 /14.48194661 /172
2025 1616516316.2788942 /26.42455859 /161
2026 2889121804.3127027 /14.95501924 /108
Annual local-peak DD differs from full-series maximum.
## Five audited native results
|Case|Cutoff year|Balance|Floating DD %|Margin %|Baskets|MC DD P95 %|MC >=60/4000|
|---|---:|---:|---:|---:|---:|---:|---:|
|Overlay B1|2020|27911439.425173026|51.939758844627946|48.73842030538444|2010|65.45709525383594|582|
|Overlay B2|2020|8171010.353622917|58.893400931121555|49.5491016400921|2001|71.7813038073242|1142|
|Settlement adaptive XAU B1|2020|12552423.334442979|53.78951359698449|49.337563227992334|1990|66.32243725771644|581|
|Contract router v2 B1|2020|12512293.205553928|54.00441135709596|49.3386930278629|1990|66.36872696076317|584|
|Overlay full B1|2026|2889121804.3127027|51.939758844627946|48.73842030538444|2846|67.59259975518016|762|
All 5 receipt cutoff/ledger/terminal audit checks pass, 20,000 sampled-equity MC paths. Contract v1 exited 134 on active-position safety check; v2 defers mutation until flat, applied 4 alternative XAU preparations among 248 decisions, unchanged financial result vs original B1 through 2020. Not active in full overlay. Contract selector 2967 full decisions, 316 alternative XAU selections and all EUR incumbent; 1279 decisions through 2019,1533 through 2020 exact physical-cutoff prefix equality. Paired shadow regret 2023–26 -5.366R stress; 2048 meta-gates screened, 284 dev eligible, shortlisted validation remains negative. Do not promote configuration selector. Growth overlay XAU 753 candidates/272 selected, BTC 69/45. All 227 decisions through 2020 identical with full feed and bounded B1/B2. Original Phase A admissions retrospectively selected; incumbent configurations unchanged, no full causality certification. New BTC compression family net loss $17,534,718.591238618 from 29 accepted baskets; XAU ledger origin generic GUARD47 so cannot attribute all improvement to single new XAU family. 
## 11-year stress
6000 paired underlying paths, 36000 policy evaluations, block lengths 30/90/180 days, 500 each of four hypothetical scenarios (resample, persistent edge decay, clustered shock, adverse block mix). Daily sampled equity counterfactual, not native execution or forecast. Overlay retention95 policy historical proxy terminal $2581125208.054546 daily DD46.153469277102985%; worst DD P95 55.419951403221916%, worst simulated breach0.6%, worst median capital multiple .5598172285298979, 100% hard stop in worst case. Overlay protective historical proxy $57557292.22222899, daily DD31.57774845269936%, worst P95 50.94684218582138%, worst median .6223388358196886, max28.4% hard stop. Overlay unprotected worst P95 99.99092517681191%, worst median .003733836186285411. Base retention95 worst P95 55.58652362999936%, protective50.8040101214807%, unprotected99.99718778270457%. Risk policy remains proxy-only; does not prove future recovery/survival. Initial Numba bool conversion error fixed and stress rerun exit0. No independent OOS, real ticks, or native protective overlay certification.
## Locks and reproduction
Exact profile FULL_B1_PROFILE.json git blob 327ecbe75daa5170b621ab6bb02db5471f5e0542 SHA256 a423771dbf12cec790c864a9e41a66a7636388ec6eed79b09486ba28a4283748, original differs only Id. Runtime artifact 15450180441 from workflow 46569576739, SHA256 fa894d2ddc37fb9d91df091b47b1c6e36e025d54cd8127e418f4a9106941d91c, DLL SHA ed11d60f6d669f25ce55de45881af545003bf2d224f4d5b09fc4aeeb8726370b. Switches RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1; RESEARCH_PATH=B RESEARCH_COST=1; no added cap, DD guard, expert schedule, or contract router. Original feed and tape hashes in parent freeze. Raw receipt SHA256 cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135; audit ccd16f92f60be17b7db0cdce32450111223f73ee12c8059cbc6e686a9b46d086; stress deafa47500ac784a077879eb51b44ebf7ab62bb8365be9b60aa6604db2463c28. XAU decisions SHA 2dfb9374079defe5fd8c217e2cddc0827c12662aead0425aa1dac89589f79987, BTC a27cfff49396c840525ab8379dce06dd037708d43e93703df0f1b6cf9a55f0d9. 
Archive RIZAN_8962_INCUMBENT_INTELLIGENCE_FULL_B1_20261201.zip, 165887514 bytes,132 entries, SHA256 f438ef2b05f13a3269c576d47735dbaa8d7b68d3103e04d0f849022f635dc2da; all manifest hashes and ZIP integrity verified. Contains five raw receipts, scripts, decisions, native runtimes, original seed profiles/tapes/gate, audit and stress results. Parent raw private market feeds and parent receipt excluded; use parent archive to restore. Archive delivered separately, not directly pushed to GitHub. Full B2/A1/A2, full all-family and configuration adaptive selection, and native protection/recovery remain pending. Preserve $2.742B original independently; this $2.889B is new research B1 challenger, not certified production engine.
