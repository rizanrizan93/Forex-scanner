"""Isolated staging bridge. Run as a separate service, never import into the LIVE process.
Only shadow telemetry, no broker authority. Put behind a TLS reverse proxy on port 25345.
Uses the existing RIZAN durable Store/lease/CAS implementation.
"""
import asyncio,hmac,json,os,sys
from pathlib import Path
from datetime import datetime,timezone
from websockets.asyncio.server import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"cbot_bridge"))
import server
CONTRACT="a4100f1e0724a1988432548dd465df6fc63d1f4e4cf717ae60cc785aa61a46f4"
server.CONTRACTS={"RZAD1":{"hash":CONTRACT,"schema":1,"execution_model":"ADAPTIVE_SHADOW_TELEMETRY_V1"}}
class Staging:
 def __init__(self,store,token):
  if len(token)<32:raise ValueError("STAGING_TOKEN_REQUIRED")
  self.store,self.token,self.peers=store,token,set()
 async def handler(self,ws):
  key=None;reserved=False
  try:
   hello=server.strict_load(await asyncio.wait_for(ws.recv(),10))
   if hello.get("type")!="hello" or not hmac.compare_digest(str(hello.get("token","")),self.token):raise ValueError("AUTH_FAILED")
   key=str(hello.get("key",""));lease=str(hello.get("lease",""))
   server._validate_identity(key,lease,str(hello.get("contract","")))
   if key in self.peers:raise ValueError("LEASE_BUSY")
   version,state=self.store.acquire(key,lease);self.peers.add(key);reserved=True
   await ws.send(json.dumps(dict(type="ready",revision=version,state=state),allow_nan=False))
   async for wire in ws:
    req=server.strict_load(wire);typ=req.get("type")
    if typ=="ping":
     self.store.touch(key,lease);response=dict(type="pong",timestamp=server.utc_text(datetime.now(timezone.utc)))
    elif typ=="save":
     s=req["state"]
     if set(s)!={"Schema","ContractHash","AccountNumber","Symbol","Revision","ExecutionModel","Status"} or s["Status"].get("Mode")!="SHADOW_ONLY":raise ValueError("STAGING_STATE_INVALID")
     v=self.store.save(key,lease,req["base_revision"],req["client_revision"],s)
     response=dict(type="ack",revision=v,client_revision=req["client_revision"])
    else:raise ValueError("MESSAGE_INVALID")
    await ws.send(json.dumps(response,allow_nan=False))
  except ValueError as e:
   try:await ws.send(json.dumps(dict(type="error",code=str(e))))
   finally:await ws.close(code=1008)
  except Exception:await ws.close(code=1011)
  finally:
   if reserved:self.peers.discard(key)
async def main():
 token=os.environ["RIZAN_ADAPTIVE_STAGING_TOKEN"]
 path=Path(os.environ["RIZAN_ADAPTIVE_STAGING_DB"]).resolve()
 if path.name!="adaptive-shadow-staging.sqlite":raise ValueError("ISOLATED_DB_REQUIRED")
 store=server.Store(path);staging=Staging(store,token)
 try:
  async with serve(staging.handler,"127.0.0.1",int(os.environ.get("RIZAN_ADAPTIVE_STAGING_PORT","25346")),max_size=65536,ping_interval=15,ping_timeout=15):await asyncio.Future()
 finally:store.db.close()
if __name__=="__main__":asyncio.run(main())
