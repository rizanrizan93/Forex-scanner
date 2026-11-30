using System;
using System.Text.Json;
using cAlgo.API;
namespace Rizan.Adaptive.CBot;

// Staging telemetry only. State recovery of actual shadow positions is not yet implemented.
internal sealed class FoundationBridge:IDisposable {
 internal const string Contract="a4100f1e0724a1988432548dd465df6fc63d1f4e4cf717ae60cc785aa61a46f4";
 readonly Robot host;readonly string token,key,url;readonly string lease=Guid.NewGuid().ToString("N");
 WebSocketClient? socket;bool ready,connecting,pending,stopped;int generation,failures;
 DateTime retry,deadline,lastAck,nextPing;long revision,remote,sent;string latest="",lastSent="";
 internal FoundationBridge(Robot h,string u,string t){host=h;url=u;token=t;key=$"RZAD1:{h.Account.Number}:EURUSD";}
 internal bool Healthy(DateTime now)=>ready&&!stopped&&(now-lastAck).TotalSeconds<25;
 internal void Tick(DateTime now){
  if(stopped)return;
  if((connecting||pending)&&now>=deadline||ready&&!Healthy(now))Offline(now);
  if(!connecting&&!ready&&now>=retry)Connect(now);
  if(!Healthy(now))return;
  try{if(now>=nextPing){socket!.Send("{\"type\":\"ping\"}");nextPing=now.AddSeconds(10);}Flush(now);}catch{Offline(now);}
 }
 void Connect(DateTime now){
  if(!Uri.TryCreate(url,UriKind.Absolute,out var u)||u.Scheme!="wss"||u.Port!=25345||u.UserInfo.Length>0||u.Query.Length>0||u.Fragment.Length>0||token.Length<32){stopped=true;host.Print("RZAD1_BRIDGE_CONFIG_INVALID");return;}
  try{connecting=true;deadline=now.AddSeconds(10);int g=++generation;socket=new WebSocketClient();
   socket.TextReceived+=e=>host.BeginInvokeOnMainThread(()=>{if(g==generation&&!stopped)Receive(e.Text);});
   socket.Disconnected+=_=>host.BeginInvokeOnMainThread(()=>{if(g==generation&&!stopped)Offline(host.Server.TimeInUtc);});
   socket.Connect(u);socket.Send(JsonSerializer.Serialize(new{type="hello",key,lease,contract=Contract,token}));
  }catch{Offline(now);}
 }
 internal void Report(string json){latest=json;}
 void Flush(DateTime now){
  if(!Healthy(now)||pending||latest.Length==0||latest==lastSent)return;
  using var doc=JsonDocument.Parse(latest);sent=revision+1;pending=true;deadline=now.AddSeconds(8);
  socket!.Send(JsonSerializer.Serialize(new{type="save",base_revision=remote,client_revision=sent,state=new{Schema=1,ContractHash=Contract,AccountNumber=host.Account.Number,Symbol="EURUSD",Revision=sent,ExecutionModel="ADAPTIVE_SHADOW_TELEMETRY_V1",Status=doc.RootElement}}));
  lastSent=latest;
 }
 void Receive(string text){
  var now=host.Server.TimeInUtc;
  try{if(text.Length>65536)throw new Exception("FRAME_SIZE");using var d=JsonDocument.Parse(text);var r=d.RootElement;
   switch(r.GetProperty("type").GetString()){
    case "ready":
      if(!connecting||ready)throw new Exception("UNEXPECTED_READY");
      remote=r.GetProperty("revision").GetInt64();var state=r.GetProperty("state");revision=state.ValueKind==JsonValueKind.Null?0:state.GetProperty("Revision").GetInt64();if(remote<0||revision<0)throw new Exception("REVISION");
      ready=true;connecting=false;pending=false;lastAck=now;nextPing=now;lastSent="";break;
    case "pong":if(!ready)throw new Exception("PONG_BEFORE_READY");lastAck=now;failures=0;break;
    case "ack":if(!ready||!pending||r.GetProperty("client_revision").GetInt64()!=sent||r.GetProperty("revision").GetInt64()!=remote+1)throw new Exception("ACK_CONFLICT");revision=sent;remote++;pending=false;lastAck=now;break;
    case "error":host.Print("RZAD1_BRIDGE_REJECTED");Offline(now);break;
    default:throw new Exception("UNKNOWN_FRAME");
   }
  }catch{host.Print("RZAD1_BRIDGE_PROTOCOL_FAULT");Offline(now);}
 }
 void Offline(DateTime now){++generation;ready=connecting=pending=false;var old=socket;socket=null;try{old?.Dispose();}catch{}retry=now.AddSeconds(Math.Min(30,1<<Math.Min(5,failures++)));}
 public void Dispose(){stopped=true;++generation;try{socket?.Dispose();}catch{}socket=null;ready=false;}
}
