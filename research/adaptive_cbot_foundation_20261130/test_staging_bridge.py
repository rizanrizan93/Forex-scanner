import asyncio,json,tempfile,unittest
from pathlib import Path
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from staging_bridge import Staging,CONTRACT,server

class Tests(unittest.IsolatedAsyncioTestCase):
 async def test_protocol(self):
  with tempfile.TemporaryDirectory() as d:
   store=server.Store(Path(d)/"adaptive-shadow-staging.sqlite")
   token="fixture-"+("x"*40);svc=Staging(store,token)
   hello=dict(type="hello",key="RZAD1:1:EURUSD",lease="a"*32,contract=CONTRACT,token=token)
   state=dict(Schema=1,ContractHash=CONTRACT,AccountNumber=1,Symbol="EURUSD",Revision=1,ExecutionModel="ADAPTIVE_SHADOW_TELEMETRY_V1",Status=dict(Mode="SHADOW_ONLY",Signals=0))
   req=dict(type="save",base_revision=0,client_revision=1,state=state)
   async def send(ws,msg):await ws.send(json.dumps(msg));return json.loads(await ws.recv())
   try:
    async with serve(svc.handler,"127.0.0.1",0,max_size=65536) as srv:
     uri=f"ws://127.0.0.1:{srv.sockets[0].getsockname()[1]}"
     async with connect(uri) as ws:self.assertEqual((await send(ws,{**hello,"token":"bad"}))["code"],"AUTH_FAILED")
     async with connect(uri) as ws:self.assertEqual((await send(ws,{**hello,"key":"RZXA1:1:XAUUSD"}))["code"],"IDENTITY_INVALID")
     async with connect(uri) as ws:
      self.assertEqual((await send(ws,hello))["revision"],0)
      async with connect(uri) as other:self.assertEqual((await send(other,hello))["code"],"LEASE_BUSY")
      self.assertEqual((await send(ws,dict(type="ping")))["type"],"pong")
      self.assertEqual((await send(ws,req))["revision"],1)
      self.assertEqual((await send(ws,req))["revision"],1)
     await asyncio.sleep(.05)
     async with connect(uri) as ws:
      got=await send(ws,hello);self.assertEqual(got["state"],state)
      self.assertEqual(got["revision"],1)
      self.assertEqual((await send(ws,dict(type="execute_order")))["code"],"MESSAGE_INVALID")
   finally:store.db.close()
if __name__=="__main__":unittest.main()
