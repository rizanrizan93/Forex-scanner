import base64,gzip,json,sqlite3
import pytest
from research.f3m_cloud_port_20261219.price_cache import PriceCache,EXPECTED,encoded

def cache(tmp_path):
    path=tmp_path/'prices.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE pages(symbol TEXT,seq INTEGER,first INTEGER,last INTEGER,count INTEGER,payload BLOB)')
        db.execute('CREATE TABLE metadata(name TEXT,value TEXT)')
        manifest={'schema':1,'source_kind':'frozen_research_m1','dataset_id':'a'*64,'from':100,'through':130,
                  'symbols':{s:{'sha256':digest} for s,digest in EXPECTED.items()}}
        db.execute('INSERT INTO metadata VALUES(?,?)',('manifest',json.dumps(manifest)))
        for symbol in EXPECTED:
            rows=[[100,1,2,.5,1,.01,0,False,False],[101,1,2,.5,1,.01,0,False,False]]
            db.execute('INSERT INTO pages VALUES(?,?,?,?,?,?)',(symbol,0,100,101,2,encoded(rows)))
            db.execute('INSERT INTO pages VALUES(?,?,?,?,?,?)',(symbol,1,120,120,1,encoded([[120,1,2,.5,1,.01,0,False,False]])))
    return PriceCache(path)

def test_page_cursor_preserves_closed_market_gaps(tmp_path):
    source=cache(tmp_path);one=source.query('EURUSD',100,130,'a'*64)
    assert one['next']==102 and one['count']==2
    two=source.query('EURUSD',102,130,'a'*64)
    assert two['next']==121 and two['count']==1
    last=source.query('EURUSD',121,130,'a'*64)
    assert last['next']==130 and last['count']==0
    assert json.loads(gzip.decompress(base64.b64decode(two['payload'])))[0][0]==120

def test_crops_partial_page_and_rejects_future(tmp_path):
    source=cache(tmp_path);page=source.query('BTCUSD',101,120,'a'*64)
    assert page['count']==1 and page['next']==102
    with pytest.raises(ValueError,match='PRICE_CACHE_RANGE'):source.query('BTCUSD',101,131,'a'*64)
    with pytest.raises(ValueError,match='PRICE_CACHE_RANGE'):source.query('BTCUSD',True,120,'a'*64)

def test_identity_and_missing_cache(tmp_path):
    source=cache(tmp_path)
    with pytest.raises(ValueError,match='PRICE_CACHE_IDENTITY'):source.query('EURUSD',100,130,'b'*64)
    with pytest.raises(ValueError,match='PRICE_CACHE_IDENTITY'):source.query('../EURUSD',100,130,'a'*64)
    assert PriceCache(tmp_path/'missing').manifest()['ready'] is False

def test_manifest_rejects_changed_source(tmp_path):
    source=cache(tmp_path)
    with sqlite3.connect(source.path) as db:
        manifest=json.loads(db.execute('SELECT value FROM metadata').fetchone()[0]);manifest['symbols']['EURUSD']['sha256']='0'*64
        db.execute('UPDATE metadata SET value=?',(json.dumps(manifest),))
    with pytest.raises(ValueError,match='PRICE_CACHE_SOURCE_IDENTITY'):source.manifest()

def test_authenticated_bridge_exposes_only_requested_price_page(tmp_path):
    import asyncio
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve
    from research.f3m_a9.portfolio_bridge.server import Bridge,PortfolioStore,FROZEN_NATIVE
    async def exercise():
        bridge=Bridge(PortfolioStore(tmp_path/'journal.sqlite3'),'test-only-price-cache-token-123456789',['1234'],price_provider=cache(tmp_path))
        async with serve(bridge.handle,'127.0.0.1',0) as server:
            port=server.sockets[0].getsockname()[1]
            async with connect(f'ws://127.0.0.1:{port}/f3m/portfolio') as socket:
                await socket.send(json.dumps({'type':'hello','account':'1234','token':'test-only-price-cache-token-123456789','lease':'a'*32,'contract':FROZEN_NATIVE}))
                assert json.loads(await socket.recv())['type']=='ready'
                await socket.send(json.dumps({'type':'price_manifest'}));manifest=json.loads(await socket.recv())
                assert manifest['ready'] and manifest['source_kind']=='frozen_research_m1'
                await socket.send(json.dumps({'type':'price_page','symbol':'EURUSD','start':101,'end':130,'dataset':manifest['dataset_id']}))
                page=json.loads(await socket.recv());assert page['count']==1 and page['next']==102
                assert bridge.store.pending('F3M:1234:PORTFOLIO') is None
    asyncio.run(exercise())
