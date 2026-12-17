#!/usr/bin/env python3
"""Opt-in in-memory evidence provider, after all Medium and A2 patches."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=Path(__file__).parent
shutil.copyfile(src/'F3mShadowBook.cs',root/'native_replay/F3mShadowBook.cs')
p=root/'native_replay/Cp220GrowthSelector.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit(' public Cp220GrowthSelector(){', ''' readonly F3mShadowBook? autonomousPrimary;
 readonly F3mShadowBook[]? autonomousCohorts;
 internal Cp220GrowthSelector(F3mShadowBook primary,IEnumerable<F3mShadowBook> books){
  autonomousPrimary=primary??throw new ArgumentNullException(nameof(primary));
  autonomousCohorts=books.ToArray();
  if(autonomousCohorts.Select(b=>b.Id).Distinct(StringComparer.Ordinal).Count()!=autonomousCohorts.Length)throw new ArgumentException("A3_DUPLICATE_COHORT");
  Enabled=true; // no file reads in this constructor
 }
 bool RefreshAutonomous(DateTime at){
  if(autonomousPrimary==null)return true;
  if(at.Kind!=DateTimeKind.Utc||autonomousPrimary.Watermark<at||autonomousCohorts!.Any(b=>b.Watermark<at))return false;
  Dictionary<string,Mark[]> ConvertBook(F3mShadowBook book){
   var prior=book.Prior(at.Date);
   return F3mShadowBook.Modes.ToDictionary(m=>m,m=>prior.Where(p=>p.Mode==m).Select(p=>new Mark(p.At,p.Normal,p.Stress)).ToArray());
  }
  streams.Clear();foreach(var p in ConvertBook(autonomousPrimary))streams.Add(p.Key,p.Value);
  cohorts.Clear();cohortBirth.Clear();
  foreach(var book in autonomousCohorts!){cohorts.Add(book.Id,ConvertBook(book));cohortBirth.Add(book.Id,book.Birth);}
  return true;
 }
 public Cp220GrowthSelector(){''')
edit(' public void Advance(DateTime at,double wallet,bool idle,bool btcReady){',''' public void Advance(DateTime at,double wallet,bool idle,bool btcReady){
  if(autonomousPrimary!=null&&(!idle||at.Date==lastDay||!RefreshAutonomous(at)))return;''')
edit('public object Audit()=>new{Enabled,Mode,','public object Audit()=>new{Enabled,Mode,AutonomousEvidence=autonomousPrimary!=null,')
p.write_text(s)
p=root/'native_replay/Replay.cs';s=p.read_text();a='if(args.Length==1&&args[0]=="--f3m-a2-selftest")'
assert s.count(a)==1
s=s.replace(a,'if(args.Length==1&&args[0]=="--f3m-a3-selftest"){F3mA3Tests.Run();return;}\n'+a)
a='if(args.Length==1&&args[0]=="--f3m-a3-selftest")'
assert s.count(a)==1
p.write_text(s.replace(a,'if(args.Length>0&&args[0]=="--f3m-a3-receipt"){F3mReceiptParity.Run(args);return;}\n'+a))
shutil.copyfile(src/'F3mReceiptParity.cs',root/'native_replay/F3mReceiptParity.cs')
shutil.copyfile(src/'F3mA3Tests.cs',root/'native_replay/F3mA3Tests.cs')
print('F3M A3 opt-in in-memory selector path applied; existing file-backed constructor unchanged')
