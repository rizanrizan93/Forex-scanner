"""Isolated SQLite regression; no VPS, network, or broker calls."""
import base64
import hashlib
import os
import sqlite3
import tempfile
import unittest
import checkpoint_store as cp
from journal import ReplayJournal

class Store(cp.CheckpointStore,ReplayJournal):
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS test_lease(key TEXT PRIMARY KEY,lease TEXT)")
        self.db.commit()
        self.initialize_journal()
        self.initialize_checkpoints()
    def _touch(self,key,lease):
        cp.require(self.db.execute("SELECT lease FROM test_lease WHERE key=?",(key,)).fetchone()==(lease,),"LEASE_EXPIRED")
    def acquire(self,key,lease):
        with self.db:self.db.execute("INSERT OR REPLACE INTO test_lease VALUES(?,?)",(key,lease))

class Tests(unittest.TestCase):
    key="f3m:123456:portfolio";lease="lease-a";stream="fixture_Yes_V4"
    schema="1"*64
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=os.path.join(self.tmp.name,"fixture.db")
        self.s=Store(self.path)
        self.s.acquire(self.key,self.lease)
        self.bytes=bytes(range(256))*1031
        self.seq=0
        self.close()
    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()
    def append(self,records):
        res=self.s.append_journal(self.key,self.lease,self.stream,self.seq,records)
        self.seq=res["head"]
    def close(self):
        self.append([{"Kind":"Event","Data":{"Kind":"Close","Minute":"2026-12-26T00:00:00Z","Observed":"2026-12-26T00:01:00.0000659Z"}}])
    def cert(self):
        while True:
            x=self.s.checkpoint_certify(self.key,self.lease,self.stream,self.seq)
            if x["complete"]:return x
    def begin(self,id="a"*32,cert=None,sha=None):
        c=cert or self.cert()
        return self.s.checkpoint_begin(self.key,self.lease,self.stream,self.seq,c["digest"],c["boundary"],c["observed"],self.schema,len(self.bytes),sha or hashlib.sha256(self.bytes).hexdigest(),id)
    def put(self,id,part,blob=None):
        b=self.bytes[part*cp.MAX_CHUNK:(part+1)*cp.MAX_CHUNK] if blob is None else blob
        return self.s.checkpoint_put(self.key,self.lease,self.stream,id,part,base64.b64encode(b).decode())
    def publish(self,id):
        return self.s.checkpoint_publish(self.key,self.lease,self.stream,id)
    def latest(self):
        return self.s.checkpoint_latest(self.key,self.lease,self.stream)["checkpoint"]
    def complete(self,id="a"*32):
        plan=self.begin(id)
        for i in range(plan["parts"]):self.put(id,i)
        return self.publish(id)
    def test_exact_clock_and_independent_digest(self):
        c=self.cert();self.assertEqual(c["observed"],"2026-12-26T00:01:00.0000659Z")
        payload=self.s.db.execute("SELECT payload FROM f3m_replay_journal").fetchone()[0].encode()
        import struct
        self.assertEqual(c["digest"],hashlib.sha256(bytes(32)+struct.pack(">QI",1,len(payload))+payload).hexdigest())
    def test_lease_fence(self):
        plan=self.begin()
        self.s.acquire(self.key,"lease-b")
        with self.assertRaisesRegex(ValueError,"LEASE_EXPIRED"):self.put(plan["upload"],0)
        with self.assertRaisesRegex(ValueError,"LEASE_EXPIRED"):self.latest()
    def test_incomplete_not_visible(self):
        p=self.begin();self.put(p["upload"],0)
        self.assertIsNone(self.latest())
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_PAYLOAD_MISMATCH"):self.publish(p["upload"])
        self.assertIsNone(self.latest())
    def test_atomic_persistence_and_unchanged_journal(self):
        original=self.s.db.execute("SELECT * FROM f3m_replay_journal").fetchall()
        r=self.complete();self.assertTrue(r["published"])
        self.assertEqual(self.publish(r["upload"]),r)
        self.assertEqual(self.s.db.execute("SELECT * FROM f3m_replay_journal").fetchall(),original)
        self.s.db.close();self.s=Store(self.path);self.s.acquire(self.key,self.lease)
        m=self.latest();self.assertEqual(m["sequence"],1)
        data=b"".join(base64.b64decode(self.s.checkpoint_part(self.key,self.lease,self.stream,m["upload"],p)["data"]) for p in range(m["parts"]))
        self.assertEqual(data,self.bytes)
    def test_retry_conflict(self):
        p=self.begin();id=p["upload"];self.put(id,0);self.put(id,0)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_PART_CONFLICT"):self.put(id,0,b"0"*cp.MAX_CHUNK)
    def test_bad_digest_and_payload(self):
        c=self.cert();c["digest"]="0"*64
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_UNCERTIFIED_PREFIX"):self.begin(cert=c)
        p=self.begin(sha="0"*64)
        for i in range(p["parts"]):self.put(p["upload"],i)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_PAYLOAD_MISMATCH"):self.publish(p["upload"])
    def test_suffix_grows_during_upload(self):
        p=self.begin()
        self.close()
        for i in range(p["parts"]):
            self.put(p["upload"],i)
            self.close()
        self.assertTrue(self.publish(p["upload"])["published"])
        m=self.s.checkpoint_latest(self.key,self.lease,self.stream)
        self.assertEqual(m["checkpoint"]["sequence"],1)
        self.assertEqual(m["head"],self.seq)
    def test_stale_prefix_cannot_begin(self):
        c=self.cert();self.close()
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_UNCERTIFIED_PREFIX"):self.begin(cert=c)
        self.cert()
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_NOT_HEAD"):
            self.s.checkpoint_begin(self.key,self.lease,self.stream,1,c["digest"],c["boundary"],c["observed"],self.schema,len(self.bytes),hashlib.sha256(self.bytes).hexdigest(),"b"*32)
    def test_unresolved_claim(self):
        self.append([{"Kind":"Claim","Data":{"Request":"synthetic-request"}}])
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_UNRESOLVED_RECEIPT"):self.cert()
        self.append([{"Kind":"Result","Data":{"Request":"synthetic-request"}}])
        self.assertTrue(self.cert()["complete"])
    def test_wrong_claim_result_identity(self):
        self.append([{"Kind":"Claim","Data":{"Request":"a"}},{"Kind":"Result","Data":{"Request":"b"}}])
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_RESULT_MISMATCH"):self.cert()
    def test_paper_partial(self):
        self.append([{"Kind":"PaperReceipt","Data":{"Wallet":"w","Due":"t","Part":0,"Last":False}}])
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_UNRESOLVED_RECEIPT"):self.cert()
        self.append([{"Kind":"PaperReceipt","Data":{"Wallet":"w","Due":"t","Part":1,"Last":True}}])
        self.assertTrue(self.cert()["complete"])
    def test_older_checkpoint_remains_during_stage(self):
        first=self.complete();self.close()
        second=self.begin("b"*32)
        self.put(second["upload"],0)
        self.assertEqual(self.latest()["upload"],first["upload"])
        for i in range(1,second["parts"]):self.put(second["upload"],i)
        self.publish(second["upload"])
        self.assertEqual(self.latest()["upload"],second["upload"])
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM f3m_checkpoint_meta").fetchone()[0],1)
    def test_bounded_scan_and_sequence_gap(self):
        self.close();self.close()
        orig=cp.SCAN_ROWS;cp.SCAN_ROWS=1
        try:
            a=self.s.checkpoint_certify(self.key,self.lease,self.stream,self.seq)
            self.assertEqual((a["through"],a["complete"]),(1,False))
            b=self.cert();self.assertTrue(b["complete"])
            self.assertEqual(b["through"],3)
        finally:cp.SCAN_ROWS=orig
        self.s.db.execute("DELETE FROM f3m_checkpoint_scan");self.s.db.execute("DELETE FROM f3m_replay_journal WHERE sequence=2");self.s.db.commit()
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_JOURNAL_GAP"):self.cert()
    def test_stream_isolation(self):
        r=self.complete()
        self.assertIsNone(self.s.checkpoint_latest(self.key,self.lease,"other_Yes_V4")["checkpoint"])
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_PART_NOT_PUBLISHED"):
            self.s.checkpoint_part(self.key,self.lease,"other_Yes_V4",r["upload"],0)
if __name__=="__main__":unittest.main(verbosity=2)
