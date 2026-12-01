using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Text;
using System.Security.Cryptography;

namespace Rizan.Research.V3;
// Research reference for deterministic adaptive state reconstruction.
// Storage/bridge durability is EXTERNAL. A local append is not a durable remote ACK.
public sealed record AdaptiveEvent(long Sequence,long UtcTicks,string Id,string Kind,string Payload,string PriorHash,string Hash);
public sealed record AdaptiveHead(string ProfileHash,long Sequence,string Hash,long LastUtcTicks);
public sealed class AdaptiveJournal {
 readonly string profileHash;
 readonly List<AdaptiveEvent> entries=new();
 readonly Dictionary<string,AdaptiveEvent> byId=new(StringComparer.Ordinal);
 long ackSequence;string ackHash;
 public AdaptiveJournal(string profileHash){
    if(!IsDigest(profileHash))throw new ArgumentException("profile hash");
    this.profileHash=profileHash.ToLowerInvariant();ackHash=Genesis(this.profileHash);
 }
 static bool IsDigest(string x)=>x!=null&&x.Length==64&&x.All(c=>(c>='0'&&c<='9')||(c>='a'&&c<='f')||(c>='A'&&c<='F'));
 static string Digest(byte[] x)=>Convert.ToHexString(SHA256.HashData(x)).ToLowerInvariant();
 static string Genesis(string profile)=>Digest(Encoding.UTF8.GetBytes("RIZAN_ADAPTIVE_JOURNAL_V1:"+profile));
 static string Hash(string profile,long seq,long utc,string id,string kind,string payload,string prior){
   using var ms=new MemoryStream();using var w=new BinaryWriter(ms,Encoding.UTF8,true);
   w.Write("RIZAN_ADAPTIVE_EVENT_V1");w.Write(profile);w.Write(seq);w.Write(utc);
   w.Write(id);w.Write(kind);w.Write(payload);w.Write(prior);w.Flush();return Digest(ms.ToArray());
 }
 public AdaptiveHead Head=>new(profileHash,entries.Count,entries.Count==0?Genesis(profileHash):entries[^1].Hash,entries.Count==0?0:entries[^1].UtcTicks);
 public IReadOnlyList<AdaptiveEvent> Events=>entries.ToArray();
 public bool HasDurableAck=>ackSequence==Head.Sequence&&StringComparer.Ordinal.Equals(ackHash,Head.Hash);
 public AdaptiveEvent Append(DateTime availableUtc,string id,string kind,string payload){
   if(availableUtc.Kind!=DateTimeKind.Utc||string.IsNullOrWhiteSpace(id)||id.Length>128||string.IsNullOrWhiteSpace(kind)||kind.Length>64||payload==null||payload.Length>1000000)throw new ArgumentException("event");
   // Duplicate delivery is idempotent, but conflicting duplicate is corruption.
   if(byId.TryGetValue(id,out var old)){
      if(old.UtcTicks!=availableUtc.Ticks||old.Kind!=kind||old.Payload!=payload)throw new InvalidOperationException("DUPLICATE_CONFLICT");
      return old;
   }
   var h=Head;if(availableUtc.Ticks<h.LastUtcTicks)throw new InvalidOperationException("TIME_REWIND");
   long seq=h.Sequence+1;string hash=Hash(profileHash,seq,availableUtc.Ticks,id,kind,payload,h.Hash);
   var ev=new AdaptiveEvent(seq,availableUtc.Ticks,id,kind,payload,h.Hash,hash);entries.Add(ev);byId.Add(id,ev);return ev;
 }
 public void ConfirmDurableAck(AdaptiveHead ack){
   // A bridge lease/authority must be verified independently before this method is called.
   if(ack.ProfileHash!=profileHash||ack.Sequence<ackSequence||ack.Sequence>Head.Sequence)throw new InvalidOperationException("ACK_RANGE_OR_PROFILE");
   var expected=ack.Sequence==0?new AdaptiveHead(profileHash,0,Genesis(profileHash),0):
      new AdaptiveHead(profileHash,ack.Sequence,entries[(int)ack.Sequence-1].Hash,entries[(int)ack.Sequence-1].UtcTicks);
   if(ack!=expected)throw new InvalidOperationException("ACK_HASH_OR_TIME");
   ackSequence=ack.Sequence;ackHash=ack.Hash;
 }
 public static AdaptiveJournal Restore(string profile,IEnumerable<AdaptiveEvent> source,AdaptiveHead expectedDurableHead){
   var j=new AdaptiveJournal(profile);
   foreach(var row in source){
     var e=j.Append(new DateTime(row.UtcTicks,DateTimeKind.Utc),row.Id,row.Kind,row.Payload);
     if(e!=row||j.Head.Sequence!=row.Sequence)throw new InvalidOperationException("JOURNAL_CHAIN_INVALID");
   }
   if(j.Head!=expectedDurableHead)throw new InvalidOperationException("JOURNAL_TRUNCATED_OR_FORKED");
   j.ConfirmDurableAck(expectedDurableHead);return j;
 }
 public bool CanAuthorizeNewEntry(bool leaseVerified,bool freshAccountSnapshot,bool brokerContractVerified,bool noUnresolvedOrder)
   =>HasDurableAck&&leaseVerified&&freshAccountSnapshot&&brokerContractVerified&&noUnresolvedOrder;
 public static void SelfTest(){
    string hash=new string('a',64);var t=new DateTime(2026,12,1,0,0,0,DateTimeKind.Utc);
    var j=new AdaptiveJournal(hash);var e=j.Append(t,"1","REGIME","R0");
    void Check(bool ok,string name){if(!ok)throw new Exception("ADAPTIVE_JOURNAL_TEST "+name);}
    Check(!j.CanAuthorizeNewEntry(true,true,true,true),"unacknowledged");
    Check(j.Append(t,"1","REGIME","R0")==e&&j.Events.Count==1,"idempotent");
    bool bad=false;try{j.Append(t,"1","REGIME","R9");}catch(InvalidOperationException){bad=true;}Check(bad,"duplicate conflict");
    j.ConfirmDurableAck(j.Head);Check(j.CanAuthorizeNewEntry(true,true,true,true)&&!j.CanAuthorizeNewEntry(false,true,true,true),"lease");
    j.Append(t.AddSeconds(1),"2","SHADOW_SETTLED","0.5");Check(!j.HasDurableAck,"new event pending");
    var head=j.Head;var restored=Restore(hash,j.Events,head);Check(restored.HasDurableAck&&restored.Head==head,"restore");
    bad=false;try{Restore(hash,j.Events.Take(1),head);}catch(InvalidOperationException){bad=true;}Check(bad,"truncation");
    bad=false;try{Restore(hash,j.Events.Select(x=>x.Sequence==2?x with{Payload="999"}:x),head);}catch(InvalidOperationException){bad=true;}Check(bad,"tamper");
    bad=false;try{restored.Append(t,"3","ORDER","bad");}catch(InvalidOperationException){bad=true;}Check(bad,"time rewind");
    Check(!restored.CanAuthorizeNewEntry(true,true,false,true)&&!restored.CanAuthorizeNewEntry(true,true,true,false),"broker and pending checks");
    Console.WriteLine("PASS V4 adaptive journal: idempotence, hash chain, durable ACK gating, restart restore, tamper and truncation detection; bridge transport not exercised");
 }
}
