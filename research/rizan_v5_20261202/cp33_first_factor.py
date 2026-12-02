"""Isolated CP33 preregistered first-factor patch against pinned CP17.
Diagnostic only. No post-fill, admission, margin, DD or portfolio-risk bypass.
"""
import argparse,shutil
from pathlib import Path
GROWTH_EDITS=[
    ("public static class DiagnosticWallet {", "\n// CP33 first-factor diagnostic only. No changes to actual admission or hard caps.\npublic static class CP33FirstFactor {\n public static string Parse(string? mode)=>mode switch {\n  null or \"CONTROL\"=>\"CONTROL\",\n  \"SEED04\"=>\"SEED04\",\n  \"SEED025\"=>\"SEED025\",\n  \"PREFLIGHT_COST1\"=>\"PREFLIGHT_COST1\",\n  \"PREFLIGHT_BASE_ONLY\"=>\"PREFLIGHT_BASE_ONLY\",\n  _=>throw new ArgumentException(\"UNREGISTERED_CP33_FACTOR\")\n };\n public static double SeedCap(string mode,double incumbent)=>Parse(mode) switch {\"SEED04\"=>.04,\"SEED025\"=>.025,_=>incumbent};\n public static double PreflightRisk(string mode,double nativeRiskUnit,double spread,double slip,double fee)=>Parse(mode) switch {\n  \"PREFLIGHT_COST1\"=>nativeRiskUnit*1.05+spread+slip+fee,\n  \"PREFLIGHT_BASE_ONLY\"=>nativeRiskUnit*1.05+spread,\n  _=>nativeRiskUnit*1.05+spread+2*slip+2*fee\n };\n}\n\npublic static class DiagnosticWallet {"),
]
GATE_EDITS=[
    ("readonly bool seedSizing;", "readonly bool seedSizing;\n readonly string cp33Factor;"),
    ("  growthConfig.Validate();\n  authority=new(new RiskConfig(SingleBasketLimit:GrowthEnabled?Math.Max(seedCap,growthConfig.SymbolStressCap):seedCap,MaxPositions:growthConfig.PositionLimit));", "  growthConfig.Validate();\n  cp33Factor=CP33FirstFactor.Parse(Environment.GetEnvironmentVariable(\"RESEARCH_CP33_FACTOR\"));\n  double authorityCap=GrowthEnabled?Math.Max(seedCap,growthConfig.SymbolStressCap):seedCap;\n  if(cp33Factor!=\"CONTROL\"){\n   if(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||profile!=\"UNCAPPED40\"||growthConfig.PositionLimit.HasValue)\n    throw new ArgumentException(\"CP33_FACTOR_REQUIRES_PINNED_CP17\");\n   // Preserve same governor cap and all other policy constants in seed-only arms.\n   seedCap=CP33FirstFactor.SeedCap(cp33Factor,seedCap);\n  }\n  authority=new(new RiskConfig(SingleBasketLimit:authorityCap,MaxPositions:growthConfig.PositionLimit));"),
    ("double riskUnit=nativeRiskUnit*1.05+spread+2*slip+2*fee,costUnit=spread+slip+fee;", "double riskUnit=CP33FirstFactor.PreflightRisk(cp33Factor,nativeRiskUnit,spread,slip,fee),costUnit=spread+slip+fee;"),
    ("preflightBlocked,denied,authority.RiskState", "preflightBlocked,denied,cp33Factor,authority.RiskState"),
]
FIXTURE="\n// CP33 first-factor exact control arithmetic and one-factor isolation.\nvar cp33FactorRandom=new Random(33012026);\nint cp33FactorBefore=checks;\nfor(int i=0;i<20000;i++){\n double nr=0.01+1000*cp33FactorRandom.NextDouble(),sp=10*cp33FactorRandom.NextDouble(),sl=10*cp33FactorRandom.NextDouble(),fe=10*cp33FactorRandom.NextDouble();\n double b0=nr*1.05+sp+2*sl+2*fe;\n double b1=CP33FirstFactor.PreflightRisk(\"CONTROL\",nr,sp,sl,fe);\n double p1=CP33FirstFactor.PreflightRisk(\"PREFLIGHT_COST1\",nr,sp,sl,fe);\n double p2=CP33FirstFactor.PreflightRisk(\"PREFLIGHT_BASE_ONLY\",nr,sp,sl,fe);\n Check(BitConverter.DoubleToInt64Bits(b0)==BitConverter.DoubleToInt64Bits(b1),\"CP33 baseline risk geometry bitwise\");\n Check(b1>=p1&&p1>=p2&&p2>=nr&&double.IsFinite(p1)&&double.IsFinite(p2),\"CP33 buffer ordering\");\n Check(CP33FirstFactor.PreflightRisk(\"SEED04\",nr,sp,sl,fe)==b0&&CP33FirstFactor.PreflightRisk(\"SEED025\",nr,sp,sl,fe)==b0,\"CP33 seed arm no growth preflight change\");\n}\nCheck(CP33FirstFactor.SeedCap(\"CONTROL\",.06)==.06&&CP33FirstFactor.SeedCap(\"SEED04\",.06)==.04&&CP33FirstFactor.SeedCap(\"SEED025\",.06)==.025,\"CP33 seed cap\");\nCheck(CP33FirstFactor.SeedCap(\"PREFLIGHT_COST1\",.06)==.06&&CP33FirstFactor.SeedCap(\"PREFLIGHT_BASE_ONLY\",.06)==.06,\"CP33 preflight arms keep seed cap\");\nReject(()=>CP33FirstFactor.Parse(\"UNREGISTERED\"),\"CP33 invalid factor\");\nReject(()=>CP33FirstFactor.Parse(\"SEED04+PREFLIGHT_COST1\"),\"CP33 reject combined first factor\");\nConsole.WriteLine($\"PASS CP33 first-factor assertions={checks-cp33FactorBefore} randomized=20000\");\n"
def patch(path,edits):
    s=path.read_text()
    for old,new in edits:
        if s.count(old)!=1:raise ValueError(f"nonunique pinned anchor {path}: {old[:100]}")
        s=s.replace(old,new)
    path.write_text(s)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);p.add_argument("--fixture-project",type=Path,required=True);a=p.parse_args()
    patch(a.native_replay/"GrowthEnvelope.cs",GROWTH_EDITS)
    patch(a.native_replay/"V5ReplayGate.cs",GATE_EDITS)
    shutil.copy2(a.native_replay/"GrowthEnvelope.cs",a.fixture_project/"GrowthEnvelope.cs")
    with (a.fixture_project/"Program.cs").open("a") as f:f.write(FIXTURE)
    print("CP33_FIRST_FACTOR_PATCH_APPLIED")
