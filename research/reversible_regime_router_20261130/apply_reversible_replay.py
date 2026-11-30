"""Optional research-only router admission; no production code modifications.
Apply after verified V8 patch and 03e574f seed overlay. Disabled unless RESEARCH_REVERSIBLE_INPUT is set.
"""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]); src=Path(__file__).resolve().parent
for name in ('ReversibleRegimeRouter.cs','ReversibleReplayAdapter.cs'):
    shutil.copyfile(src/name,root/'native_replay'/name)
def edit(file,replacements):
    p=root/'native_replay'/file;s=p.read_text()
    for old,new in replacements:
        n=s.count(old)
        if n!=1: raise RuntimeError(f'{file}: expected exactly one anchor, found {n}: {old}')
        s=s.replace(old,new,1)
    p.write_text(s)
edit('SeedController.cs',[
 ('double graduationBalance;', 'double graduationBalance;bool reversibleAdmission,allowRecovery;double recoveryScale=1;\n public void ConfigureReversible(){if(c==null||c.SeedOnly)throw new Exception("REVERSIBLE_REQUIRES_HYBRID_SEED");reversibleAdmission=true;}\n public void SetRecoveryAdmission(bool allow,double scale){allowRecovery=allow;recoveryScale=scale;}'),
 ('if(Active||graduated!=null)return;', 'if(Active||graduated!=null)return;if(reversibleAdmission)return;'),
 ('if(c==null||GrowthEnabled||graduated!=null||halted||Active||host.Positions.Count!=0', 'if(c==null||GrowthEnabled||graduated!=null||halted||(reversibleAdmission&&!allowRecovery)||Active||host.Positions.Count!=0'),
 ('double units=sym.NormalizeVolumeInUnits', 'if(reversibleAdmission)risk*=recoveryScale;\n   double units=sym.NormalizeVolumeInUnits')
])
edit('Replay.cs',[
 ('readonly SeedController seed;readonly XauAddonController addon;', 'readonly SeedController seed;readonly XauAddonController addon;readonly ReversibleReplayAdapter? reversible;\n bool GrowthAdmission=>reversible==null?seed.GrowthEnabled:reversible.GrowthAllowed;\n bool ManageAddon=>reversible!=null||seed.GrowthEnabled;\n void UpdateReversible(DateTime now){if(reversible==null)return;bool flat=host.Positions.Count==0;bool queues=legs.All(l=>l.Basket==null&&l.Acks.Count==0&&(string)l.State.PendingLabel=="")&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true;bool settled=legs.All(l=>l.Tracked==null&&!l.AccountingBlocked);bool healthy=host.PortfolioReady&&host.NoForeignExposure()&&legs.All(l=>!(bool)l.State.Quarantined)&&host.Btc?.ResearchFaulted!=true;reversible.Step(now,new Rizan.Research.AccountObservation(host.Account.Balance,host.Account.Equity,flat,queues,settled,healthy));seed.SetRecoveryAdmission(reversible.RecoveryAllowed,reversible.RecoveryScale);}'),
 ('RecordV5(new(h.EntryTime,h.ClosingTime,h.SymbolName,h.NetProfit,host.Account.Balance,1,0,1,"ADDON"));});}', 'RecordV5(new(h.EntryTime,h.ClosingTime,h.SymbolName,h.NetProfit,host.Account.Balance,1,0,1,"ADDON"));});var rp=Environment.GetEnvironmentVariable("RESEARCH_REVERSIBLE_INPUT");if(!string.IsNullOrWhiteSpace(rp)){seed.ConfigureReversible();reversible=new(rp,host.Account.Equity);}}'),
 ('host.Mark();host.Btc?.Manage(phaseTime);RecordBtc();','host.Mark();host.Btc?.Manage(phaseTime);RecordBtc();UpdateReversible(host.Server.TimeInUtc);'),
 ('if(seed.GrowthEnabled&&EarlyAllows(l.Symbol)', 'if(GrowthAdmission&&EarlyAllows(l.Symbol)'),
 ('if(seed.GrowthEnabled&&EarlyAllows("BTCUSD")', 'if(GrowthAdmission&&EarlyAllows("BTCUSD")'),
 ('seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled){addon.Manage(host.Server.TimeInUtc);if(legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)addon.Enter(at);}', 'seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(ManageAddon){addon.Manage(host.Server.TimeInUtc);if(GrowthAdmission&&legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)addon.Enter(at);}'),
 ('return new{Diagnostics=diagnostics.Result(),AddonAudit=addon.Audit(),SeedAudit=seed.Audit()', 'return new{RouterAudit=reversible?.Audit(),Diagnostics=diagnostics.Result(),AddonAudit=addon.Audit(),SeedAudit=seed.Audit()')
])
p=root/'native_replay'/'Replay.cs';s=p.read_text()
# Keep incumbent add-on management active even in cash/recovery/drain.
s=s.replace('if(seed.GrowthEnabled)addon.Manage(', 'if(ManageAddon)addon.Manage(').replace('if(seed.GrowthEnabled)addon.Observe(', 'if(ManageAddon)addon.Observe(')
p.write_text(s)
print('Optional reversible research overlay applied; financial parity and shadow authenticity remain unverified.')
