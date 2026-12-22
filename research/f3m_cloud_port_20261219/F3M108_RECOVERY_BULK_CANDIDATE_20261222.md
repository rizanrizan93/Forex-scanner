# F3M v1.0.8 recovery transport candidate (isolated, NOT deployable yet)

Incident 2026-12-22: production stream F3M106_Yes_V4 reached head 655854 at 08:56:15 WIB; 09:59 and 11:02 WIB observations confirmed stagnant head, active lease and bridge, no bridge fault, last observed flat broker account. Comparator matched completed admitted prefix through 655853. cTrader screenshot shows 10:58:36 journal_restore followed by starting cBot at 10:58:42 and build 1.0.8 at 10:58:54. Exact stop reason, Cloud RSS and termination logs are unavailable. This is a verified recovery scalability weakness, NOT a confirmed root cause for initial termination.

Source ZIP SHA256 verified: 5543563626f327a45ed8dd2ad7d0befd3333cedb89631e467e7da7143c6352e6 (artifact 17397029875; candidate build run 50703899398). Restore reads from zero, rebuilds bootstrap signals and wallets, then applies every event. At 128 records/page, 655854 rows require at least 5124 reads. This patch retains all rows, event ordering, existing financial journal, broker claim/result and append contract. It adds bounded read paging and detailed restore phases, not a serialized incremental native checkpoint.

Isolated Python SQLite synthetic test (24,000 rows, 2 large mock bootstrap rows; no production journal): original 128 read page 189 requests; candidate 512 read page 48 requests, 74.60% reduction; exact sequence and canonical SHA256 identical (34250b7fd9af646da6bfefd3d62945126150d57d882efc3ff6d84d556e083594); maximum synthetic response 536720 bytes; traced Python peak 1.812 vs 2.896 MiB. Tested candidate old 128 limit with same original 189 requests; 1024 limit also exact, 25 requests, but conservative 512 chosen. Invalid limits 0/1025 rejected. All three patches dry-run cleanly against reviewed source. Note larger page may increase transient heap. The network latency, SDK compilation, server compatibility fallback, exact native recovery parity, interruption/reconnect, Cloud RSS, and broker execution have NOT been tested here. No production deployment, server restart, account change or journal rewrite. Full restore remains O(N); a restart-safe native state checkpoint requires separate validation.

Before release: compile using exact frozen V108 lineage and SDK, run full existing port tests plus recovery interruption and legacy bridge fallback, compare full admitted prefix hashes and all 24 shadow wallets + primary funding/orders, measure peak RSS and elapsed recovery in isolated Cloud-like constraints. Confirm actual cTrader termination log and current status. Do not publish as qualified build or apply on live VPS pending owner approval and evidence. Bridge change and journal client patch are relative to repo root; robot patch is relative to extracted source ZIP.

```diff
--- a/research/f3m_a9/portfolio_bridge/journal.py
+++ b/research/f3m_a9/portfolio_bridge/journal.py
@@ -63,7 +63,7 @@
 
     def read_journal(self, key, lease, stream, after, limit):
         self._journal_address(stream, after)
-        if type(limit) is not int or not 1 <= limit <= 128:
+        if type(limit) is not int or not 1 <= limit <= 1024:
             raise ValueError("JOURNAL_LIMIT_INVALID")
         with self.db:
             self.db.execute("BEGIN IMMEDIATE")
@@ -74,13 +74,17 @@
             rows = self.db.execute(
                 "SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? "
                 "AND sequence>? ORDER BY sequence LIMIT ?", (key, stream, after, limit)
-            ).fetchall()
-            # Bound each response independently of row count, below wire limits.
+            )
+            # Pull only as many rows as fit the existing wire byte cap. A large
+            # requested limit must not materialize hundreds of bootstrap chunks.
             page, size = [], 0
-            for sequence, payload in rows:
-                length = len(payload.encode("utf-8"))
-                if page and size + length > 512 * 1024:
-                    break
-                page.append({"sequence": sequence, "record": json.loads(payload)})
-                size += length
+            try:
+                for sequence, payload in rows:
+                    length = len(payload.encode("utf-8"))
+                    if page and size + length > 512 * 1024:
+                        break
+                    page.append({"sequence": sequence, "record": json.loads(payload)})
+                    size += length
+            finally:
+                rows.close()
         return {"head": head, "records": page}
--- a/research/f3m_a9/portfolio_bridge/dotnet/DurableReplayJournal.cs
+++ b/research/f3m_a9/portfolio_bridge/dotnet/DurableReplayJournal.cs
@@ -15,6 +15,8 @@
     private readonly PortfolioRecoveryConnection session;
     private readonly string stream;
     private bool opened, replayComplete, busy;
+    // Only recovery READ pages are enlarged; writes/receipts remain 128.
+    private int restorePageLimit = 512;
     public long Sequence { get; private set; }
 
     public DurableReplayJournal(PortfolioRecoveryConnection session, string stream)
@@ -53,7 +55,15 @@
     {
         for (int retry = 0; ; retry++)
         {
-            try { return await session.Client.ReadJournal(stream, after, 128, cancel); }
+            try { return await session.Client.ReadJournal(stream, after, restorePageLimit, cancel); }
+            catch (PortfolioBridgeRejectedException error) when (restorePageLimit > 128 && error.Code == "JOURNAL_LIMIT_INVALID" && !cancel.IsCancellationRequested)
+            {
+                // Older bridge: the rejection faults its transport. Reconnect
+                // before falling back to the exact same read cursor, not writes.
+                restorePageLimit = 128;
+                await session.Reconnect(cancel);
+                retry--;
+            }
             catch (Exception error) when (retry == 0 && Recoverable(error, cancel))
             { await session.Reconnect(cancel); }
         }
--- a/RizanF3Medium/RizanF3MediumRobot.cs
+++ b/RizanF3Medium/RizanF3MediumRobot.cs
@@ -115,7 +115,7 @@
         startupStage="journal_open";
         BeginInvokeOnMainThread(()=>Print("F3M_BRIDGE_CONNECTED account={0}",accountNumber));
         journal=new CloudBrokerJournal(session,InstanceKey+"_"+Order+"_V4",worker.Cancel);
-        if(journal.Exists){Restore();if(!awaitingRestart)_ = ReadHistory(logical);}else Initialize();
+        if(journal.Exists){Restore();if(!awaitingRestart){SetStartupStage("history_delta_after_restore");_ = ReadHistory(logical);}}else Initialize();
         if(awaitingRestart)return;
         startupStage="macro_snapshot";
         PollSnapshot(main!.Invoke(()=>Utc(Server.TimeInUtc)));
@@ -295,7 +295,8 @@
         worker!.Cancel.ThrowIfCancellationRequested();session!.Heartbeat(worker.Cancel).GetAwaiter().GetResult();lastHeartbeat=now;ReportStartupProgress();
     }
     private void Restore(){
-        restoring=true;startupStage="journal_restore";
+        restoring=true;startupStage="journal_restore_bootstrap";
+        long restoredEvents=0;var lastRestoreReport=DateTime.UtcNow;
         using var records=journal!.Read().GetEnumerator();
         if(!records.MoveNext()||records.Current.Kind!="Header")throw new InvalidDataException("JOURNAL_HEADER_MISSING");
         var header=records.Current.Data.Deserialize<JournalHeader>()!;
@@ -325,11 +326,13 @@
             if(row.Kind=="Ready"){
                 if(booted)throw new InvalidDataException("DUPLICATE_READY");
                 var at=row.Data.Deserialize<BootstrapReady>()!.Certified;
+                SetStartupStage("journal_restore_signals");
                 bootstrap.Supply(prices[0],prices[1],prices[2],at);
                 for(int j=0;j<3;j++)prices[j]=new();
+                SetStartupStage("journal_restore_wallets");
                 bootstrap.Replay();bootstrap.Complete();daily=bootstrap.Daily;signals=bootstrap.Signals;logical=at;
                 InstallFundingBaseline(header.Funding??throw new InvalidDataException("FUNDING_BASELINE_MISSING"));
-                CreateEngine(header.InitialBalance);booted=true;has=records.MoveNext();continue;
+                CreateEngine(header.InitialBalance);booted=true;SetStartupStage("journal_restore_events");has=records.MoveNext();continue;
             }
             if(row.Kind!="Event"||!booted)throw new InvalidDataException("JOURNAL_UNEXPECTED_RECORD");
             var item=row.Data.Deserialize<MarketEvent>()!;oldPeak=Math.Max(oldPeak,item.EquityPeak);oldDd=Math.Max(oldDd,item.MaximumDrawdown);if(item.State is {} state){oldPeak=Math.Max(oldPeak,state.EquityPeak);oldDd=Math.Max(oldDd,state.MaximumDrawdown);}
@@ -344,6 +347,11 @@
             if(claims!=replayResults.Count)throw new InvalidDataException("BROKER_RESULT_UNCERTAIN_RECONCILIATION_REQUIRED");
             Apply(item);Pulse();
             if(replayResults.Count!=0||replayPaper.Count!=0)throw new InvalidDataException("JOURNAL_UNUSED_RECEIPT");
+            restoredEvents++;
+            if(DateTime.UtcNow-lastRestoreReport>=TimeSpan.FromSeconds(30)){
+                lastRestoreReport=DateTime.UtcNow;long events=restoredEvents;var observed=item.Observed;
+                BeginInvokeOnMainThread(()=>Print("F3M_RESTORE_PROGRESS events={0} last_observed={1:O} managed_mb={2:F1}",events,observed,GC.GetTotalMemory(false)/(1024d*1024d)));
+            }
         }
         if(!booted){
             // No Ready/Event means this generation could not have called the broker.

```

## Qualification update (22 Dec 2026, 12:26 WIB)

- GitHub Actions run 50980888038 (commit b0d8efdc174f65488b45543c6122cb8d1a01e108), job 157388444181: SUCCESS. Pinned V108 lineage applied; full existing native port regression and token-free cTrader SDK build completed with 0 warnings and 0 errors.
- Actual isolated C# client ↔ Python bridge WebSocket fixture: 1,500 synthetic records including two 240,000-character bootstrap payloads, exact kind/index/payload equality in order and durable head 1501 after append. Candidate bridge: 5 read attempts including one intentionally lost response at cursor 297, 1 reconnect. Original V108 server: 14 read attempts including limit rejection and intentionally lost response at cursor 128, 2 reconnects; exact repeat at same cursor, compatibility fallback to 128 verified. Both PASS. Existing lost-ACK and ambiguous-reservation fixtures also PASS (mock broker only).
- No live journal exported; no production changes, no release artifact uploaded. These tests verify journal transport correctness, not full-size native reconstruction elapsed time or actual cTrader Cloud RSS. Root cause of original unexpected stop remains unconfirmed; full replay is still O(N). Before replacement, need isolated representative-scale measurement of full restore, recovery/state parity, and Cloud runtime validation. Keep frozen strategy and order default unchanged. Do not apply bridge/server or deploy cBot without owner decision.

## Full-size synthetic transport qualification — v1.0.9 RC1 (22 Dec 2026 12:45 WIB)

GitHub Actions run 50983614311, job 157397313321, commit 4f4a3e60d16e77cb785fba248d5f998512613009: SUCCESS. 660,000 synthetic journal records verified exact sequence, kind/index/payload; durable append head 660001 on both servers. No production data.

| Server | Read attempts | Restore ms (loopback only) | Reconnects | Client process peak RSS bytes (whole fixture) | Sampled managed bytes |
|---|---:|---:|---:|---:|---:|
| Candidate | 1291 | 5329 | 1 | 98541568 | 24701144 |
| Original V108 | 5159 | 9201 | 2 | 99577856 | 24797928 |

Candidate reduced read attempts by 74.98% and elapsed loopback transport restore by 42.08%. One deliberately discarded read reply in both tests; legacy server also rejected larger page limit exactly as expected, recovered at same cursor. Timing excludes synthetic seeding and native strategy reconstruction. Memory is isolated runner C# fixture process, NOT Cloud cBot total RSS or VPS free RAM. Full source integration native port tests PASS 38; SDK build 0 warnings/errors. cBot startup log v1.0.9-rc1, assembly version 1.0.9; no strategy changes, original journal stream/header preserved; Order default unchanged.

Artifact: F3M109_RC1_ISOLATED_RECOVERY_CANDIDATE (17514803916; expires 2027-01-05 05:45 UTC), contains RizanF3Medium_Recovery_v1.0.9_RC1_20261222.algo (SHA256 f24a4a838bc3d3eb18e7f8a17d24d76246f351026e3a1e15c4ae5e398904287e), F3M_V109_RC1_SOURCE.zip, checksums and port test results. Bridge patch is above, not deployed. DO NOT present as live-qualified: original unexpected stop reason still unknown; full native startup/boostrap and recovery on actual Cloud memory/time not measured; no broker-execution verification. Full replay remains O(N). Current production bridge (unchanged) would use 128-page fallback and not get bulk-page improvement until separately coordinated bridge update. Order=No selects a different journal stream; it does not validate actual Yes stream restore. No VPS, lease, account, production journal or order state changed. Maintain independent monitoring and obtain owner approval before any production changes.

## Owner-approved targeted VPS maintenance — 22 Dec 2026 13:31 WIB

Owner explicitly confirmed stopped cBot, zero positions and approved bridge maintenance. Run 50990915319 (commit 7de0263a671b8099495751d0b2183251074618e8), job 157421027905: SUCCESS. Guarded script verified that installed journal module matched the pinned old source and that the replacement exactly matched the tested bulk-reader patch, saved and verified a code-only backup, checked flat idle state and no pending head claims, stopped/restarted only rizan-f3m-bridge.service, atomically installed only journal.py, and passed local health and public TLS health.

Before and after: head 685695 unchanged, balance/equity last journal state $50/$50, margin 0, positions 0, active leases 0, pending head claims 0. Installed journal.py SHA256 cf3c3a8a1d14e19b9f1ce1b371474a1c0238b2bb646b92997c871cfd187dddaf. No financial database/journal reset, no other service or environment config change, no broker actions. The live bridge now supports bulk read limits; user must choose/start the cBot and authorize order independently. Need verify actual Cloud READY, advancing head, native comparator, no fault after start. Original unexplained restart remains unconfirmed; full native restore remains O(N). The broad production release branch source has NOT been changed, to avoid triggering its broader automatic deployment; do not redeploy that old source uncoordinated as it would overwrite this targeted fix.
