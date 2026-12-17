#!/usr/bin/env python3
"""Permit a younger cohort backed by prior native scale coverage on both sides."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "native_replay/Cp220GrowthSelector.cs"
source = path.read_text()


def edit(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one source anchor, found {source.count(old)}: {old}")
    source = source.replace(old, new)


edit(" readonly Dictionary<string,DateTime> cohortBirth=new();", """ readonly Dictionary<string,DateTime> cohortBirth=new();
 readonly bool episodeScaleSupportEnabled=Environment.GetEnvironmentVariable("RESEARCH_CP220_F3_EPISODE_SCALE_SUPPORT")=="1";""")
edit("string[]? selected=null,Dictionary<string,int>? reasons=null){",
     "string[]? selected=null,Dictionary<string,int>? reasons=null,bool requireWalletMatch=true){")
edit('   if((Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1"||wallet<1000)',
     '   if(requireWalletMatch&&(Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1"||wallet<1000)')
edit(" public void Advance(DateTime at,double wallet,bool idle,bool btcReady){", """ // Check coverage independently of performance. Only the selected cohort's
 // original paired score may justify a switch. Off-scale receipts establish
 // whether native observations exist on each side of the wallet.
 static int ScaleSide(Score[] pair,double wallet){
  if(pair.Length!=2)return 0;
  if(pair.All(s=>s.StartN<wallet&&s.StartS<wallet))return -1;
  if(pair.All(s=>s.StartN>wallet&&s.StartS>wallet))return 1;
  return 0;
 }
 bool HasScaleSupport(string selected,DateTime at,double wallet,string incumbent,string challenger){
  bool below=false,above=false;
  var donors=new[]{incumbent,challenger};
  var birth=cohortBirth[selected];
  foreach(var (id,book) in cohorts){
   if(cohortBirth[id]!=birth)continue;
   int side=ScaleSide(Scores(book,at.Date,wallet,donors,requireWalletMatch:false),wallet);
   below|=side<0;above|=side>0;
   if(below&&above)return true;
  }
  return false;
 }
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){""")
edit("                         priorFlatAt,priorFlatBalance,at)){",
     """                         priorFlatAt,priorFlatBalance,at)
     &&(!episodeScaleSupportEnabled||!HasScaleSupport(selectedCohort,at,wallet,Mode,best))){""")
edit("EpisodeGuardEnabled=episodeGuardEnabled,EpisodeGuardRejections=",
     "EpisodeGuardEnabled=episodeGuardEnabled,EpisodeScaleSupportEnabled=episodeScaleSupportEnabled,EpisodeGuardRejections=")
edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");', """  var bothBelow=new[]{b[0] with{StartN=50,StartS=70},b[1] with{StartN=73,StartS=81}};
  var bothAbove=new[]{b[0] with{StartN=150,StartS=120},b[1] with{StartN=110,StartS=130}};
  T(ScaleSide(bothBelow,100)==-1,"episode scale support lower native pair");
  T(ScaleSide(bothAbove,100)==1,"episode scale support higher native pair");
  T(ScaleSide(new[]{bothBelow[0],bothAbove[1]},100)==0,"episode scale support excludes mixed-anchor pair");
  T(ScaleSide(new[]{bothBelow[0]},100)==0,"episode scale support requires both donors");
  T(ScaleSide(new[]{bothBelow[0] with{StartS=110},bothBelow[1]},100)==0,"episode scale support requires agreement on both costs");
  Console.WriteLine("CP220F PASS "+c+" fixtures");""")
path.write_text(source)
print("F3 episode prior native scale support applied")
