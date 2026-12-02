"""Isolated CP33 empty BTC stream boundary fix for physical 2012–2018 Seed diagnostic.
Do not supply post-cutoff BTC price rows. Normal nonempty stream cutoff is identical.
No strategy, risk, fill, or phase-selection change.
"""
import argparse,shutil
from pathlib import Path
HELPER="using System;\nusing System.Linq;\nnamespace Rizan.V5;\n// Simulator data-boundary compatibility only. Not an adaptive phase rule.\npublic static class CP33PhysicalPrefixCutoff {\n public static DateTime Select(DateTime requested,DateTime xEnd,DateTime eurEnd,DateTime? btcEnd,bool optIn,bool seedOnlyWindow){\n  if(btcEnd.HasValue)return new[]{requested,xEnd,eurEnd,btcEnd.Value}.Min();\n  if(!optIn||!seedOnlyWindow)throw new ArgumentException(\"EMPTY_BTC_NOT_PERMITTED\");\n  return new[]{requested,xEnd,eurEnd}.Min();\n }\n}\n"
OLD="cutoff=new[]{cutoff,xd.Rows[^1].At.AddMinutes(1),ed.Rows[^1].At.AddMinutes(1),bd.Rows[^1].At.AddMinutes(1)}.Min();"
NEW="cutoff=Rizan.V5.CP33PhysicalPrefixCutoff.Select(cutoff,xd.Rows[^1].At.AddMinutes(1),ed.Rows[^1].At.AddMinutes(1),\n      bd.Rows.Length>0?bd.Rows[^1].At.AddMinutes(1):null,\n      Environment.GetEnvironmentVariable(\"RESEARCH_CP33_EMPTY_BTC_PREFIX\")==\"1\",\n      Period.StartYear==2012&&cfg.LastYear==2018&&bt.Count==0&&seed.Enabled&&SeedSettings.Current?.Universe==4);"
FIXTURE="\n// CP33: validate no change for any nonempty BTC boundary.\nvar cp33CutoffRng=new Random(3302018);\nvar cp33CutoffBase=new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc);\nint cp33CutoffBefore=checks;\nfor(int i=0;i<10000;i++){\n var reqEnd=cp33CutoffBase.AddMinutes(cp33CutoffRng.Next(1,10000000));\n var xEnd=cp33CutoffBase.AddMinutes(cp33CutoffRng.Next(1,10000000));\n var eurEnd=cp33CutoffBase.AddMinutes(cp33CutoffRng.Next(1,10000000));\n var btcEnd=cp33CutoffBase.AddMinutes(cp33CutoffRng.Next(1,10000000));\n Check(CP33PhysicalPrefixCutoff.Select(reqEnd,xEnd,eurEnd,btcEnd,false,false)==new[]{reqEnd,xEnd,eurEnd,btcEnd}.Min(),\"CP33 nonempty cutoff parity\");\n Check(CP33PhysicalPrefixCutoff.Select(reqEnd,xEnd,eurEnd,null,true,true)==new[]{reqEnd,xEnd,eurEnd}.Min(),\"CP33 physical seed cutoff\");\n}\nReject(()=>CP33PhysicalPrefixCutoff.Select(cp33CutoffBase,cp33CutoffBase,cp33CutoffBase,null,false,true),\"CP33 empty requires opt-in\");\nReject(()=>CP33PhysicalPrefixCutoff.Select(cp33CutoffBase,cp33CutoffBase,cp33CutoffBase,null,true,false),\"CP33 empty requires pre-BTC seed fixture\");\nConsole.WriteLine($\"PASS CP33 physical seed cutoff assertions={checks-cp33CutoffBefore} randomized=10000\");\n"
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);p.add_argument("--fixture-project",type=Path,required=True);a=p.parse_args()
    q=a.native_replay/"Replay.cs";s=q.read_text()
    if s.count(OLD)!=1:raise ValueError("pinned cutoff anchor mismatch")
    q.write_text(s.replace(OLD,NEW))
    helper=a.native_replay/"CP33PhysicalPrefixCutoff.cs";helper.write_text(HELPER)
    shutil.copy2(helper,a.fixture_project/"CP33PhysicalPrefixCutoff.cs")
    with (a.fixture_project/"Program.cs").open("a") as f:f.write(FIXTURE)
    print("CP33_PHYSICAL_SEED_PREFIX_CUTOFF_PATCH_APPLIED")
