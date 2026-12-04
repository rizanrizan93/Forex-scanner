"""V7 CP06 native research-only single-order budget parity.
Preserves final authority, risk ceilings, high-water mark, orders and exits.
Apply after all pinned V7 overlays; default-off; no production edits.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs'
s=p.read_text()
anchor='  if(q<=0)preflightBlocked++;else if(q<desired-1e-8)preflightReduced++;'
assert s.count(anchor)==1,('CP06_ANCHOR',s.count(anchor))
patch='''  // CP06: preflight must also fit the existing per-order authority cap.
  // STATIC08's symbol envelope (8%) is NOT the same as single-order cap (6%).
  // Conservative preflight riskUnit already includes spread/slip/fee buffer.
  if(Environment.GetEnvironmentVariable("RESEARCH_V7_CP06_ORDER_CAP_PARITY")=="1"&&q>0){
   var rs=authority.RiskState;
   double dd=Math.Max(rs.Drawdown,rs.Peak>0?Math.Max(0,1-a.Equity/rs.Peak):0);
   double cap=Math.Max(seedCap,growthConfig.SymbolStressCap)*GrowthEnvelope.Scale(dd)/growthConfig.Stress;
   double ceiling=Math.Min(a.Balance*cap/riskUnit,a.Equity*cap/(riskUnit+cap*costUnit));
   if(!double.IsFinite(ceiling)||ceiling<=0||!double.IsFinite(step)||step<=0)q=0;
   else {
    // Never enlarge approved size. Normalize DOWN using the same step.
    double size=Math.Floor(Math.Min(q,ceiling)/step+1e-10)*step;
    q=size+1e-10>=s.VolumeInUnitsMin?Math.Min(q,size):0;
   }
  }
'''+anchor
p.write_text(s.replace(anchor,patch))
print("CP06_ORDER_CAP_PARITY_APPLIED_DEFAULT_OFF")
