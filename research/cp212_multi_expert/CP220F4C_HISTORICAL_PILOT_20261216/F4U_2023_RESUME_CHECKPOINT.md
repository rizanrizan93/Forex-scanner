# F4U — verified start 2023 and resume status

The paired scaling experiment finished both historical native arms for start 2023 from a fresh USD 100 wallet at 1:200. Both disabled F4U controls reproduced the A+B reference at full financial-trace parity. The archived data cutoff for these partial windows is 2026-10-09 20:59 UTC.

| Variant | Normal balance USD | Stress 2× balance USD | Floating DD normal / stress |
|---|---:|---:|---:|
| F4A+B | 30826.99168034275 | 17935.352148807928 | 56.46846944325653% / 56.61831810186953% |
| F4E | 6742.500478836435 | 30075.84052541501 | 60.67437119415029% / 55.18522223194723% |
| F4U | 28117.816857280504 | 6992.767058609205 | 59.43213988013013% / 54.52115125483918% |

F4U is rejected for promotion on the 2023 pair. It recovers much of the F4E normal loss, yet falls below the A+B balance on both costs. The existing offline promotion guard ran successfully and blocks both F4E and F4U against the common A+B pilot reference. F4E also breaches the drawdown gate on 2023 normal.

At 2024-08-15 12:00 UTC, F4E and F4U both moved from X to I on normal cost. F4E compared X at approximately USD 445/440 with I at USD 1,261/1,234. F4U selected X at USD 1,312/1,118 for the same I evidence. On stress cost, the first different switch was X to M on 2024-10-25 09:00 UTC for F4E and 2024-10-29 08:45 UTC for F4U. The fixed scale band excluded the first pair in that case. These logged events are descriptive evidence for path divergence; terminal dollar attribution requires further isolated diagnostics.

Keep the F4A+B configuration as the common 2023/2024 reference. Its 2024/2023 balance ratios were 0.94 normal and 1.35 stress, versus 38.36 and 58.29 in frozen F3. Do not select configurations by start year. F4E remains a protected research build, and F4U remains a failed isolated experiment.

## Runtime and continuation

Build 49817164506, artifact 17008173284, ZIP SHA-256 `afb056c211e768d14ac312b5c134c878d87058d0fbf974c0325dd0bf57029353`, native DLL SHA-256 `2d46009f6203e7813133a944ac5be82012332a806e3bfdfd6da266e0f01bee0e`. All 37 selector fixtures passed. Source, build and preregistration checkpoint `f5202dd2dfa176046e351a155d6c25b5f1dfd99c`.

At executor disconnection, F4U start 2024 normal disabled parity had emitted USD 28,941.137609247307 and stress disabled was running. Active 2024 F4U balances were unconfirmed. Reuse the two accepted F4U start-2023 receipts under `f4-work/resume-evidence/f4u/2023`, the existing A+B control links and any accepted 2024 controls under `f4-work/resume-evidence/f4u/2024`. Restore the exact pilot files and runtime artifact, then resume only absent terminal arms. The F4S normal and stress jobs were also interrupted; do not count their monthly log balances as terminal.

The public F4S matrix has 24 checkpointed arms. Before disconnect, the local validator had accepted a 25th arm, F4S normal start 2021, at USD 97,075,627.57239074 with 63.524083277992126% drawdown. A later local terminal receipt for F4S normal start 2022 reported USD 18,655,802.238363285 with 61.985129506569294% drawdown. Collect the latest local receipts into the public F4S matrix after executor recovery. Preserve all existing private receipts. Continuous terminal balances remain unconfirmed for F4S.
