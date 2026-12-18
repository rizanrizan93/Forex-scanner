#!/usr/bin/env python3
"""Apply the historical financial lifecycle to the reconstructed A6D project."""
import argparse
from pathlib import Path
import shutil


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected Replay.cs shape at {old[:90]!r}")
    return text.replace(old, new, 1)


def apply(root):
    native = root / "native_replay"
    replay = native / "Replay.cs"
    source = replay.read_text()
    start = source.index(" public object Run(){\n")
    body_start = source.index("   if(at<=_lastDataAt)", start)
    finish_start = source.index("  int terminalForcedCloses=0;", body_start)
    body = source[body_start:finish_start]
    body = replace_once(
        body,
        "ApplyFlows(at);bool hx=nextX==at,he=nextE==at,hb=nextB==at;"
        "Row xr=hx?xd.Rows[ix]:default,er=he?ed.Rows[ie]:default;",
        "ApplyFlows(at);",
    )
    body = replace_once(body, "BtcMinute(at,bd.Rows[ib]);", "BtcMinute(at,btcRow);")
    body = replace_once(body, "if(l.IsXau&&ix>0&&", "if(l.IsXau&&minute.PreviousXau.HasValue&&")
    body = replace_once(body, "xr.Roll>xd.Rows[ix-1].Roll){int days=xr.Roll-xd.Rows[ix-1].Roll;",
                        "xr.Roll>minute.PreviousXau.Value.Roll){int days=xr.Roll-minute.PreviousXau.Value.Roll;")
    body = replace_once(body, "if(l.IsXau&&l.Basket!=null&&ix>0){",
                        "if(l.IsXau&&l.Basket!=null&&minute.PreviousXau.HasValue){")
    body = replace_once(body, "var prior=xd.Rows[ix-1];", "var prior=minute.PreviousXau.Value;")
    body = replace_once(body, "end=at.AddMinutes(1);if(hx)ix++;if(he)ie++;if(hb)ib++;\n  }\n",
                        "end=at.AddMinutes(1);\n")
    lifecycle = """ enum Lifecycle { Created, Running, Completed, Faulted }
 Lifecycle lifecycle;
 DateTime historicalCutoff;

 public void Initialize(DateTime cutoff){
  if(lifecycle!=Lifecycle.Created)throw new InvalidOperationException("F3M_REPLAY_ALREADY_INITIALIZED");
  historicalCutoff=cutoff;
  lifecycle=Lifecycle.Running;
 }

 public bool HistoricalWalletIdle=>legs.All(l=>!l.Active)&&host.Positions.Count==0;

 public object Run(){
  var start=new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc);
  var yearCutoff=new DateTime(cfg.LastYear+1,1,1,0,0,0,DateTimeKind.Utc);
  var signalTimes=xt.Signals.Keys.Where(t=>cfg.Xau&&t<yearCutoff)
   .Concat(et.Signals.Keys.Where(t=>cfg.Eur&&t<yearCutoff))
   .Concat(cfg.Btc?bt.Keys:Enumerable.Empty<DateTime>())
   .Concat(seed.SignalTimes).Concat(addon.SignalTimes).Where(t=>t.Year>=Period.StartYear)
   .Distinct().OrderBy(t=>t).ToArray();
  var cutoff=new[]{yearCutoff,xd.Rows[^1].At.AddMinutes(1),ed.Rows[^1].At.AddMinutes(1),bd.Rows[^1].At.AddMinutes(1)}.Min();
  var feed=new F3mHistoricalMarketFeed(xd,ed,bd,start,cutoff,signalTimes);
  Initialize(cutoff);
  while(feed.TryTakeNext(HistoricalWalletIdle,out var minute))AdvanceMarket(minute);
  return FinalizeReplay();
 }

 public void AdvanceMarket(F3mHistoricalMinute minute){
  if(lifecycle!=Lifecycle.Running)throw new InvalidOperationException("F3M_REPLAY_NOT_RUNNING");
  // Validation occurs before mutation. A mid-frame failure invalidates the arm.
  if(minute.At<=_lastDataAt)throw new ArgumentException("F3M_REPLAY_NON_MONOTONIC_FRAME",nameof(minute));
  if(minute.At>=historicalCutoff||(minute.Xau is null&&minute.Eur is null&&minute.Btc is null)||
     (minute.Xau is Row x&&x.At!=minute.At)||(minute.Eur is Row e&&e.At!=minute.At)||
     (minute.Btc is Row b&&b.At!=minute.At)||(minute.PreviousXau is Row prior&&prior.At>=minute.At))
   throw new ArgumentException("F3M_REPLAY_INVALID_FRAME",nameof(minute));
  try{AdvanceHistoricalMinute(minute);}
  catch{lifecycle=Lifecycle.Faulted;throw;}
 }

 void AdvanceHistoricalMinute(F3mHistoricalMinute minute){
  DateTime at=minute.At;
  bool hx=minute.Xau.HasValue,he=minute.Eur.HasValue,hb=minute.Btc.HasValue;
  Row xr=minute.Xau.GetValueOrDefault(),er=minute.Eur.GetValueOrDefault(),btcRow=minute.Btc.GetValueOrDefault();
"""
    body = replace_once(
        body,
        '   if(at<=_lastDataAt)throw new Exception("INPUT_TIME_NOT_ADVANCING:"+at.ToString("O"));',
        "   ",
    )
    complete = """ }

 public object FinalizeReplay(){
  if(lifecycle!=Lifecycle.Running)throw new InvalidOperationException("F3M_REPLAY_NOT_RUNNING");
  lifecycle=Lifecycle.Faulted;
  var result=FinishHistoricalReplay(historicalCutoff);
  lifecycle=Lifecycle.Completed;
  return result;
 }

 object FinishHistoricalReplay(DateTime cutoff){
"""
    source = source[:start] + lifecycle + body + complete + source[finish_start:]
    shutil.copyfile(Path(__file__).with_name("F3mHistoricalMarketFeed.cs"),
                    native / "F3mHistoricalMarketFeed.cs")
    replay.write_text(source)
    print("A7 historical financial lifecycle installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
