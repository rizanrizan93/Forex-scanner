"""Permit an empty D1_756 gate ONLY on the registered physical Seed window.
Empty set remains empty; original gateDays.Contains check unchanged.
"""
import argparse
from pathlib import Path
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);a=p.parse_args()
 f=a.native_replay/"SeedController.cs";s=f.read_text()
 old='if(gateDays.Count==0)throw new Exception("EMPTY_HANDOFF_GATE");'
 new='if(gateDays.Count==0&&!(Environment.GetEnvironmentVariable("RESEARCH_CP33_EMPTY_BTC_PREFIX")=="1"&&Period.StartYear==2012&&SeedSettings.LastYear==2018&&c.Universe==4&&c.HandoffGate=="D1_756"))throw new Exception("EMPTY_HANDOFF_GATE");'
 assert s.count(old)==1 and 'gateDays.Contains(at.Year*10000+at.Month*100+at.Day)' in s
 f.write_text(s.replace(old,new))
 print("CP33_EMPTY_GATE_PREFIX_FAIL_CLOSED_COMPAT_APPLIED")
