"""Apply after pinned original native overlays and BTC H4 patch. Replay-only diagnostics.
Default disabled. No changes to trading logic, exits, or original freeze.
"""
from pathlib import Path
import sys
d=Path(sys.argv[1])
p=d/'source/PortfolioHost.cs'
s=p.read_text()
needle='    internal int CapQuantity(EngineContext caller,int requested,double perChildRisk,double childUnits,int side,double quote,double spread)'
assert s.count(needle)==1
s=s.replace(needle,'''#if REPLAY
    static int ResearchSlotLimit => int.TryParse(Environment.GetEnvironmentVariable("RESEARCH_MAX_POSITIONS"),out int n)&&n>0?n:int.MaxValue;
    static double ResearchMarginFraction => double.TryParse(Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN"),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out double f)&&f>0&&f<=.5?f:1;
    static bool ResearchDDEnabled => Environment.GetEnvironmentVariable("RESEARCH_ADMISSION_DD_GUARD")=="1";
    double researchPeak=100;
    bool researchHalted=false;
    long researchSlotBlocks=0,researchHaltBlocks=0,researchReducedChecks=0;
    internal void ResearchObserveAdmission(bool growthEnabled){
        if(Positions.Count>ResearchSlotLimit)throw new InvalidOperationException("RESEARCH_POSITION_CAP_VIOLATION");
        researchPeak=Math.Max(researchPeak,Account.Equity);
        if(ResearchDDEnabled&&growthEnabled&&Account.Equity<=.5*researchPeak)researchHalted=true;
    }
    bool ResearchAdmissionOpen(){
        if(Positions.Count>=ResearchSlotLimit){researchSlotBlocks++;return false;}
        if(researchHalted){researchHaltBlocks++;return false;}
        return true;
    }
    double ResearchAdmissionRisk(double reference){
        double nominal=SharedRiskBudget(reference);
        if(ResearchDDEnabled&&Account.Equity<=.75*researchPeak){
            researchReducedChecks++;
            nominal=Math.Min(nominal,reference*PortfolioRiskPercent/200);
        }
        return nominal;
    }
    double ResearchAdmissionMargin(double reference)=>Math.Min(SharedMarginBudget(reference),reference*ResearchMarginFraction);
    internal object ResearchAdmissionAudit()=>new {SlotLimit=ResearchSlotLimit,EntryMarginFraction=ResearchMarginFraction,DDGuard=ResearchDDEnabled,Peak=researchPeak,Halted=researchHalted,SlotBlocks=researchSlotBlocks,HaltBlocks=researchHaltBlocks,ReducedChecks=researchReducedChecks};
#endif
'''+needle)
start=s.index(needle)
end=s.index('    internal double ResearchBtcMargin',start)
block=s[start:end]
assert block.count('if(BypassSharedChecks)return requested;')==1
block=block.replace('if(BypassSharedChecks)return requested;', 'if(!ResearchAdmissionOpen())return 0;\n        if(BypassSharedChecks)return requested;')
# Keep normal build exactly equivalent. Replay substitutes research admission budgets only.
assert block.count('SharedRiskBudget(reference)')==1 and block.count('SharedMarginBudget(reference)')==1
block=block.replace('int lo=0,hi=requested;', '''#if REPLAY
        Func<double,double> riskBudget=ResearchAdmissionRisk,marginBudget=ResearchAdmissionMargin;
#else
        Func<double,double> riskBudget=SharedRiskBudget,marginBudget=SharedMarginBudget;
#endif
        int lo=0,hi=requested;''')
block=block.replace('SharedRiskBudget(reference)','riskBudget(reference)').replace('SharedMarginBudget(reference)','marginBudget(reference)')
s=s[:start]+block+s[end:]
start=s.index('    internal double CapBtc(');end=s.index('    internal bool BtcFillWithinBudget',start)
block=s[start:end]
block=block.replace('if(!PortfolioReady||!NoForeignExposure())return 0;', '''if(!PortfolioReady||!NoForeignExposure())return 0;
#if REPLAY
        if(!ResearchAdmissionOpen())return 0;
        Func<double,double> riskBudget=ResearchAdmissionRisk,marginBudget=ResearchAdmissionMargin;
#else
        Func<double,double> riskBudget=SharedRiskBudget,marginBudget=SharedMarginBudget;
#endif''')
for a,b in [('SharedRiskBudget(reference)','riskBudget(reference)'),('SharedRiskBudget(after)','riskBudget(after)'),('SharedMarginBudget(reference)','marginBudget(reference)'),('SharedMarginBudget(after)','marginBudget(after)')]:
 assert a in block,a
 block=block.replace(a,b)
s=s[:start]+block+s[end:];p.write_text(s)
p=d/'native_replay/Replay.cs';s=p.read_text()
a='void Observe(){host.Mark();';assert s.count(a)==1
s=s.replace(a,a+'host.ResearchObserveAdmission(seed.GrowthEnabled);')
a='return new{Diagnostics=diagnostics.Result(),';assert s.count(a)==1
s=s.replace(a,a+'ResearchAdmissionAudit=host.ResearchAdmissionAudit(),')
p.write_text(s)
print('RESEARCH_ADMISSION_GUARD_PATCH_APPLIED')
