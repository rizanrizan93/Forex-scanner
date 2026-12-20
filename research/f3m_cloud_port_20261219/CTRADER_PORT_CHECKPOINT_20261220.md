# Full native cTrader port checkpoint — 2026-12-20

Source archive: F3M_RECOVERY_SOURCE_CHECKPOINT_20261220.zip (175 files). Extract into one working directory. RizanF3Medium/RizanF3Medium.csproj references companion repo/research/f3m_a9/portfolio_bridge/dotnet sources.

Native financial bootstrap, causal Source15 and D1 checkpoints, broker callbacks, WSS journal, observed paper latency, worker dispatch and account equity DD are integrated. Public source contains no token; user private build supplies F3MPrivateTokenFile and excludes source from .algo packaging.

Qualification: 20 native integration groups; 11 backend tests; 24-wallet bootstrap on canonical data; 1574/2966 Source15 continuation signals and 864 D1 observations exact. Executable XAU/EUR/BTC growth tapes and XAU confirmations exact for tested 2023 and 2026 warm windows. Non-executable marks without physical entry prices are excluded consistently with frozen wallet execution.

VPS release run 50584277964 succeeded. Public authenticated WSS macro/news and historical metadata read verified; Treasury fallback and dated FF calendars work. No broker orders were sent during tests.

NOT CERTIFIED FINAL: full end-to-end portfolio financial replay parity and actual user Cloud/broker bootstrap/order execution are not established. Broker history depth and cloud runtime resource behavior must be checked there. Journal financial checkpoint compaction is not implemented; replay time grows. Do not describe this as fully equivalent or a verified live release.

Private .algo and package were compiled. Attempted Library retention failed explicitly because user storage quota is full. Never put the private compiled binary or raw token in this public repository. Do not delete user files to free quota without authorization.
