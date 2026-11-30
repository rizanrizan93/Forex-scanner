# RIZAN causal continuous replay — actual results
RESEARCH ONLY. Frozen Maximum Growth and Confidence checkpoint cd63d959dbe658746cbb06316dfd1b95a3880e02 unchanged. No main, LIVE, VPS, or cBot changes.

Three completed Native C# synthetic M1 replays with $100 continuous wallet, no deposits, leverage 1:200, single basket and original caps. Actual common cutoff 2026-10-09T20:59:00Z. EUR/XAU traded; BTC full feed used for common cutoff but no BTC positions.

|Case|Path|Ending USD|Max floating DD %|Baskets|PF|Margin max %|MC DD P95 %|MC DD>=60/4000|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|causal32|B1|87.52|39.2182|383|0.970968|30.5999|78.6314|1478|
|causal32|B2|61.8325|38.2163|133|0.742814|21.6112|70.9598|984|
|hybrid_diagnostic|B1|748815.7429|54.9860|3570|1.062478|48.7384|58.7308|149|

Hybrid exact B1 prefix 2018 $1,239,039.2285; loss in 2019–2026 -39.5648%. Annual end balances 4421.07,76429.21,367750.49,728164.31,985467.13,1126907.88,1239039.23,1033090.06,1119686.74,988245.14,979150.09,817690.95,697473.35,1194899.26,748815.74. Explicit retrospective prefix; not an all-years causal result.
Causal prototype: 576 expert definitions, 749118 shadow evaluations, 7745 selected timestamps, 236 distinct selected expert definitions. Raw prefix regeneration matched 3650 decisions before 2018-12-31. Original high-return raw-price generators not fully reconstructed. Risk guard and minimum lot cause starvation: 6912/7453 unaffordable rejections B1/B2. No promotion. Three ledgers reconcile within 2.4e-10 USD. 12000 moving-block bootstrap paths on sampled equity increments, not new market paths. A1/A2 not run. No real tick, independent OOS or live integrated C# selector. First incomplete stub preflight 2019-02-01 excluded.

Input SHA256 XAU be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e; EUR e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865; BTC c217e367a22cab5f157d6d8a38828b9ada249f5a2d0657f20d204fee881c9504. Original Phase A prefix input hashes match original freeze.
Causal32 profile 7919ff666efea172f1e32ec85fb910a04bdf147a8681a573285d7f455af59141; EUR tape f81c71c91ddde7a41e550e05e06ec2f0fc5a7c1d7c84766e842f0058f9e67841; XAU tape 03d2cb3b87b7e8ba4e24cfa425cb7c3c6c348fd4e240c5742844472c4482603e; decisions 22d9d4d94e1f26d22e1f054ccacef38cf8d8e4f0dcaca89b4cf7e1fd6b68781b.
Receipt SHA256 B1 4f7b310cea39e7bdfc78697c992e590cfb8ad58b2bcc85bbce75b3173e30c1a2; B2 811e7f18745e07a8184b62e8de41b2c5ffccac2973802bca115615e799872982; hybrid a48952560e75a83a274e506516295a4f2420d47c7ffa65974c6fa4c79d13f5e4.
Reproduction: decode source.tar.gz.b64 (Git blob 0b13c709b52bf75db078433ec0408694b79aaf1f; tar SHA256 f9be39351f600924b1a3dcde561dff1268e1b6ef03783c9e0921b0820b17322a) into phase4/ beside phase2/ and phase3/ from earlier checkpoints. Execute prepare_full.py, **restore_btc.py**, build_causal.py, run.sh causal32 B 1, run.sh causal32 B 2; build_hybrid.py then run.sh hybrid_diagnostic B 1. ZIP RIZAN_PHASE10M_CAUSAL_CONTINUOUS_20261201.zip, 53 members, 1815719 bytes, SHA256 db40f7c9e70c6807aa9f8e56da16bc0d6cafcc335b05e63071fd5d7b397abf12, integrity PASS. ZIP contains exact source, tape/profiles, preflight, raw receipts, audits and manifest; not uploaded to GitHub. Private raw prices excluded. Next research: restore original raw-price modules and design affordability-aware selection, bootstrap and causal regime/strategy allocation before multi-basket or risk escalation.
