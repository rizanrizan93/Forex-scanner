"""A/B exact premaintenance backup vs exact installed bridge. Synthetic stores only."""
import asyncio, hashlib, importlib.util, json, pathlib, secrets, sys, tempfile, time, re, base64, subprocess
ROOT=pathlib.Path("/opt/rizan-f3m")
sys.path.insert(0,str(ROOT))
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
MOD=ROOT/"research/f3m_a9/portfolio_bridge/server.py"
OLD_BLOB="157296a25ddbe47411f3e4d578231f7f1d6417ba"
NEW_SHA="024d0e726f1d0887e8aaaa7e13d4ba4423596a81d307f6d10053caa46c524623"
SIDECAR_SHA="4d99fa9470fc2cd2d576ea12903717ef9f90920dc689694a7443e7533a16f973"
def ram():
    m=re.search(r"^MemAvailable:\s+(\d+) kB",pathlib.Path("/proc/meminfo").read_text(),re.M)
    return int(m.group(1))//1024 if m else 0
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def load(name,path):
    spec=importlib.util.spec_from_file_location("research.f3m_a9.portfolio_bridge."+name,path)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m
def unit():
    p=subprocess.run(["systemctl","show","rizan-f3m-bridge.service","-p","ExecMainPID","-p","ActiveState"],capture_output=True,text=True,timeout=5)
    return tuple(p.stdout.splitlines()) if p.returncode==0 else None
async def branch(mod,db,checkpoint):
    out={"status":"NOT_VERIFIED","healthPass":0,"helloPingPass":0,"reconnectPass":False,"checkpointRoundtrip":None}
    stage="store"
    store=mod.PortfolioStore(db)
    try:
        # Arbitrary credentials generated inside disposable test, never logged.
        account="123456";dummy=secrets.token_hex(32)
        bridge=mod.Bridge(store,dummy,[account])
        stage="listen_loopback"
        async with serve(bridge.handle,"127.0.0.1",0,max_size=1024*1024) as server:
            port=server.sockets[0].getsockname()[1]
            uri=f"ws://127.0.0.1:{port}/f3m/portfolio"
            stage="health_handshake"
            elapsed=[]
            for _ in range(5):
                start=time.monotonic()
                async with connect(uri,open_timeout=3,close_timeout=1) as ws:
                    await ws.send('{"type":"health"}')
                    reply=json.loads(await asyncio.wait_for(ws.recv(),3))
                    assert reply==mod.HEALTH
                elapsed.append(round((time.monotonic()-start)*1000,3))
                out["healthPass"]+=1
            out["healthMsMax"]=max(elapsed)
            stage="synthetic_hello_ping"
            lease="a"*32
            for i in range(2):
                async with connect(uri,open_timeout=3,close_timeout=1) as ws:
                    await ws.send(json.dumps({"type":"hello","account":account,"token":dummy,"lease":lease,"contract":mod.FROZEN_NATIVE}))
                    ready=json.loads(await asyncio.wait_for(ws.recv(),3))
                    assert ready["type"]=="ready"
                    await ws.send('{"type":"ping"}')
                    pong=json.loads(await asyncio.wait_for(ws.recv(),3))
                    assert pong=={"type":"pong"}
                    out["helloPingPass"]+=1
                # Same lease is valid after disconnect; wait for cleanup without touching any real lease.
                deadline=time.monotonic()+2
                while bridge.active and time.monotonic()<deadline:await asyncio.sleep(.02)
                assert not bridge.active
            out["reconnectPass"]=out["helloPingPass"]==2
            if checkpoint:
                stage="synthetic_checkpoint"
                key="F3M:"+account+":PORTFOLIO";stream="synthetic_Yes_V4"
                store.acquire(key,lease)
                store.append_journal(key,lease,stream,0,[{"Kind":"Event","Data":{"Kind":"Close","Minute":"2026-12-26T00:00:00Z","Observed":"2026-12-26T00:01:00.0000659Z"}}])
                c=store.checkpoint_certify(key,lease,stream,1)
                assert c["complete"]
                data=b"AB-synthetic-only";upload="b"*32
                store.checkpoint_begin(key,lease,stream,1,c["digest"],c["boundary"],c["observed"],"c"*64,len(data),hashlib.sha256(data).hexdigest(),upload)
                store.checkpoint_put(key,lease,stream,upload,0,base64.b64encode(data).decode())
                store.checkpoint_publish(key,lease,stream,upload)
                assert store.checkpoint_latest(key,lease,stream)["checkpoint"]["sequence"]==1
                assert base64.b64decode(store.checkpoint_part(key,lease,stream,upload,0)["data"])==data
                assert store._journal_head(key,stream)==1
                out["checkpointRoundtrip"]=True
        out["status"]="PASS"
    except Exception as e:
        out["failedStage"]=stage;out["errorType"]=type(e).__name__
    finally:store.db.close()
    return out
async def main():
    before=unit();memory=ram()
    result={"ramBeforeMiB":memory,"syntheticOnly":True}
    if memory<256:
        result["status"]="RAM_PRECONDITION";return result
    backups=sorted(pathlib.Path("/var/backups/rizan-f3m-release").glob("durable-checkpoint-*/server.py"),key=lambda p:p.parent.name,reverse=True)
    if not backups or blob(backups[0].read_bytes())!=OLD_BLOB or hashlib.sha256(MOD.read_bytes()).hexdigest()!=NEW_SHA or hashlib.sha256(MOD.with_name("checkpoint_store.py").read_bytes()).hexdigest()!=SIDECAR_SHA:
        result["status"]="SOURCE_IDENTITY_MISMATCH";return result
    result["exactOldAndNewVerified"]=True
    old=load("ab_old_server",backups[0]);new=load("ab_new_server",MOD)
    with tempfile.TemporaryDirectory(prefix="f3m-ab-isolated-") as tmp:
        result["old"]=await asyncio.wait_for(branch(old,pathlib.Path(tmp)/"old.sqlite3",False),18)
        result["new"]=await asyncio.wait_for(branch(new,pathlib.Path(tmp)/"new.sqlite3",True),18)
    result["ramAfterMiB"]=ram();result["productionPidStateUnchanged"]=before==unit()
    result["status"]="PASS" if result["old"]["status"]==result["new"]["status"]=="PASS" and result["productionPidStateUnchanged"] else "NOT_VERIFIED"
    return result
try:
    result=asyncio.run(asyncio.wait_for(main(),45))
except Exception as e:
    result={"status":"NOT_VERIFIED","errorType":type(e).__name__,"syntheticOnly":True}
print("F3M110_BRIDGE_AB "+json.dumps(result,sort_keys=True),flush=True)
