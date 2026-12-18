#!/usr/bin/env python3
"""Historical challenger: compare an explicit 21-day dwell to Medium's seven days."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    path = root / "native_replay" / "Cp220GrowthSelector.cs"
    source = change(path.read_text(),
                    "  if(lastSwitch!=default&&at<lastSwitch.AddDays(7)){challenger=null;return;}",
                    '''  int dwell=MediumDwellDays;
  if(lastSwitch!=default&&at<lastSwitch.AddDays(dwell)){challenger=null;return;}''')
    source = change(source, " public void Advance(DateTime at,double wallet,bool idle,bool btcReady){", ''' int MediumDwellDays {
  get {
   var configured=global::NativeArmContext.GetSetting("RESEARCH_F3M_DWELL_DAYS");
   if(configured==null)return 7;
   if(autonomousPrimary==null||configured!="21")
    throw new InvalidOperationException("The 21-day dwell is an in-memory research arm");
   return 21;
  }
 }
 public void Advance(DateTime at,double wallet,bool idle,bool btcReady){''')
    source = change(source, 'Policy="14/28/84d',
                    'Policy=$"14/28/84d')
    source = change(source, "; 7d dwell, two evaluations;", "; {MediumDwellDays}d dwell, two evaluations;")
    path.write_text(source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
