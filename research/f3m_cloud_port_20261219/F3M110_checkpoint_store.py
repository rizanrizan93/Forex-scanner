"""Lease-fenced, bounded checkpoint sidecar. Never writes replay/financial journal."""
import base64
import datetime as dt
import hashlib
import json
import re
import struct
import time

MAX_CHUNK = 128 * 1024
MAX_BYTES = 16 * 1024 * 1024
SCAN_ROWS = 16384
SCAN_BYTES = 8 * 1024 * 1024
SCAN_SECONDS = .20
ZERO = bytes(32).hex()

def require(ok, code):
    if not ok:
        raise ValueError(code)

def hex64(x):
    return isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x) is not None

def utc(value):
    require(isinstance(value, str), "CHECKPOINT_TIME")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as e:
        raise ValueError("CHECKPOINT_TIME") from e
    require(parsed.tzinfo is not None and parsed.utcoffset() == dt.timedelta(0), "CHECKPOINT_TIME")
    return parsed

def clock7(value):
    # System.Text.Json uses up to seven fractional digits; never round a
    # 100 ns observation to Python's microsecond resolution.
    require(isinstance(value,str),"CHECKPOINT_TIME")
    m=re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,7}))?(?:Z|\+00:00)",value)
    require(m is not None,"CHECKPOINT_TIME")
    utc(value)
    return m[1]+"."+(m[2] or "").ljust(7,"0")+"Z"

def next_hash(previous, seq, payload):
    b = payload.encode("utf-8")
    return hashlib.sha256(bytes.fromhex(previous) + struct.pack(">QI", seq, len(b)) + b).hexdigest()

class CheckpointStore:
    def initialize_checkpoints(self):
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS f3m_checkpoint_scan(
          key TEXT NOT NULL, stream TEXT NOT NULL, seq INTEGER NOT NULL, digest TEXT NOT NULL,
          PRIMARY KEY(key,stream));
        CREATE TABLE IF NOT EXISTS f3m_checkpoint_meta(
          key TEXT NOT NULL, stream TEXT NOT NULL, upload TEXT NOT NULL, lease TEXT NOT NULL,
          seq INTEGER NOT NULL, digest TEXT NOT NULL, boundary TEXT NOT NULL, observed TEXT NOT NULL,
          schema_id TEXT NOT NULL, size INTEGER NOT NULL, sha TEXT NOT NULL, parts INTEGER NOT NULL,
          published INTEGER NOT NULL, PRIMARY KEY(key,stream,upload));
        CREATE TABLE IF NOT EXISTS f3m_checkpoint_parts(
          key TEXT NOT NULL, stream TEXT NOT NULL, upload TEXT NOT NULL,
          part INTEGER NOT NULL, payload BLOB NOT NULL, PRIMARY KEY(key,stream,upload,part));
        """)
        self.db.commit()

    def _ck_scan(self, key, stream, target):
        # Called within short lease-checked write transaction, checkpoint scan
        # advances by bounded rows, bytes and wall clock. It retains no payload list.
        row = self.db.execute("SELECT seq,digest FROM f3m_checkpoint_scan WHERE key=? AND stream=?",
                              (key,stream)).fetchone()
        cursor, digest = row if row else (0,ZERO)
        require(cursor <= target, "CHECKPOINT_SCAN_REGRESSION")
        deadline = time.monotonic() + SCAN_SECONDS
        seen = 0
        rows = self.db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? "
                               "AND sequence>? AND sequence<=? ORDER BY sequence LIMIT ?",
                               (key,stream,cursor,target,SCAN_ROWS))
        try:
            for seq, payload in rows:
                require(seq == cursor+1, "CHECKPOINT_JOURNAL_GAP")
                digest = next_hash(digest,seq,payload)
                cursor=seq
                seen += len(payload.encode("utf-8"))
                if seen >= SCAN_BYTES or time.monotonic() >= deadline:
                    break
        finally:
            rows.close()
        require(cursor == target or seen > 0, "CHECKPOINT_JOURNAL_GAP")
        self.db.execute("INSERT INTO f3m_checkpoint_scan VALUES(?,?,?,?) "
                        "ON CONFLICT(key,stream) DO UPDATE SET seq=excluded.seq,digest=excluded.digest",
                        (key,stream,cursor,digest))
        return cursor,digest

    def _ck_closed_group(self,key,stream,target):
        """Require complete terminal Close transaction group, no unresolved Claim or PaperReceipt."""
        rows = self.db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? "
                               "AND sequence<=? ORDER BY sequence DESC LIMIT 4097",
                               (key,stream,target))
        tail=[]
        size=0
        event=None
        try:
            for seq,payload in rows:
                size+=len(payload.encode("utf-8"))
                require(size<=8*1024*1024,"CHECKPOINT_GROUP_TOO_LARGE")
                r=json.loads(payload)
                if r["Kind"]=="Event":
                    event=r["Data"]
                    break
                tail.append((r["Kind"],{k:r["Data"].get(k) for k in ("Request","Wallet","Due","Part","Last")}))
        finally:
            rows.close()
        require(event is not None and event.get("Kind")=="Close","CHECKPOINT_REQUIRES_CLOSE")
        pending=None
        paper=None
        for kind,data in reversed(tail):
            if kind=="Claim":
                require(pending is None and paper is None and isinstance(data.get("Request"),str) and data["Request"],"CHECKPOINT_CLAIM_SEQUENCE")
                pending=data["Request"]
            elif kind=="Result":
                require(pending is not None and pending==data.get("Request"),"CHECKPOINT_RESULT_MISMATCH")
                pending=None
            elif kind=="PaperReceipt":
                wallet,due,part,last=data.get("Wallet"),data.get("Due"),data.get("Part"),data.get("Last")
                require(pending is None and isinstance(wallet,str) and isinstance(due,str) and type(part)is int and type(last)is bool,"CHECKPOINT_PAPER_FORMAT")
                if paper is None:
                    require(part==0,"CHECKPOINT_PAPER_PART")
                else:
                    require(paper==(wallet,due,part),"CHECKPOINT_PAPER_SEQUENCE")
                paper=None if last else (wallet,due,part+1)
            else:
                raise ValueError("CHECKPOINT_GROUP_KIND")
        require(pending is None and paper is None,"CHECKPOINT_UNRESOLVED_RECEIPT")
        minute=clock7(event.get("Minute"))
        logical=utc(minute)+dt.timedelta(minutes=1)
        require(minute.endswith(":00.0000000Z"),"CHECKPOINT_CLOSE_CLOCK")
        boundary=clock7(logical.isoformat())
        observed=clock7(event.get("Observed"))
        require(observed>=boundary,"CHECKPOINT_CLOSE_CLOCK")
        return boundary,observed

    def checkpoint_certify(self,key,lease,stream,target):
        self._journal_address(stream,target)
        require(target>0,"CHECKPOINT_EMPTY")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            require(target==self._journal_head(key,stream),"CHECKPOINT_NOT_HEAD")
            cursor,digest=self._ck_scan(key,stream,target)
            result={"through":cursor,"target":target,"complete":cursor==target}
            if cursor==target:
                boundary,observed=self._ck_closed_group(key,stream,target)
                result.update(digest=digest,boundary=boundary,observed=observed)
        return result

    def _ck_remove(self,key,stream,where,args):
        query="SELECT upload FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND "+where
        ids=self.db.execute(query,(key,stream,*args)).fetchall()
        for (upload,) in ids:
            self.db.execute("DELETE FROM f3m_checkpoint_parts WHERE key=? AND stream=? AND upload=?",(key,stream,upload))
            self.db.execute("DELETE FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND upload=?",(key,stream,upload))

    def checkpoint_begin(self,key,lease,stream,sequence,digest,boundary,observed,schema_id,size,sha,upload):
        self._journal_address(stream,sequence)
        require(sequence>0 and hex64(digest) and hex64(sha) and hex64(schema_id),"CHECKPOINT_IDENTITY")
        require(type(size)is int and 0<size<=MAX_BYTES,"CHECKPOINT_SIZE")
        require(isinstance(upload,str) and re.fullmatch("[0-9a-f]{32}",upload),"CHECKPOINT_UPLOAD_ID")
        boundary,observed=clock7(boundary),clock7(observed)
        parts=(size+MAX_CHUNK-1)//MAX_CHUNK
        fields=(key,stream,upload,lease,sequence,digest,boundary,observed,schema_id,size,sha,parts,0)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            require(sequence==self._journal_head(key,stream),"CHECKPOINT_NOT_HEAD")
            require(self.db.execute("SELECT seq,digest FROM f3m_checkpoint_scan WHERE key=? AND stream=?",(key,stream)).fetchone()==(sequence,digest),"CHECKPOINT_UNCERTIFIED_PREFIX")
            require(self._ck_closed_group(key,stream,sequence)==(boundary,observed),"CHECKPOINT_CLOCK_MISMATCH")
            existing=self.db.execute("SELECT * FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND upload=?",(key,stream,upload)).fetchone()
            if existing:
                require(existing==fields,"CHECKPOINT_UPLOAD_CONFLICT")
            else:
                prior=self.db.execute("SELECT seq FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND published=1",(key,stream)).fetchone()
                require(prior is None or sequence>prior[0],"CHECKPOINT_NOT_NEWER")
                self._ck_remove(key,stream,"published=0",())
                self.db.execute("INSERT INTO f3m_checkpoint_meta VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",fields)
        return {"upload":upload,"parts":parts}

    def _ck_upload(self,key,lease,stream,upload):
        row=self.db.execute("SELECT lease,seq,digest,size,sha,parts,published FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND upload=?",(key,stream,upload)).fetchone()
        require(row is not None and row[0]==lease,"CHECKPOINT_UPLOAD_OWNER")
        return row

    def checkpoint_put(self,key,lease,stream,upload,part,data):
        self._journal_address(stream,0)
        require(type(part)is int and part>=0 and isinstance(data,str) and len(data)<=((MAX_CHUNK+2)//3)*4,"CHECKPOINT_PART")
        try:
            blob=base64.b64decode(data,validate=True)
        except (ValueError,TypeError) as exc:
            raise ValueError("CHECKPOINT_BASE64") from exc
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            _,sequence,_,size,_,parts,published=self._ck_upload(key,lease,stream,upload)
            require(sequence<=self._journal_head(key,stream),"CHECKPOINT_HEAD_REGRESSION")
            require(part<parts and len(blob)==min(MAX_CHUNK,size-part*MAX_CHUNK),"CHECKPOINT_PART_LENGTH")
            previous=self.db.execute("SELECT payload FROM f3m_checkpoint_parts WHERE key=? AND stream=? AND upload=? AND part=?",(key,stream,upload,part)).fetchone()
            if previous:
                require(previous[0]==blob,"CHECKPOINT_PART_CONFLICT")
            else:
                require(not published,"CHECKPOINT_ALREADY_PUBLISHED")
                self.db.execute("INSERT INTO f3m_checkpoint_parts VALUES(?,?,?,?,?)",(key,stream,upload,part,blob))
        return {"upload":upload,"part":part}

    def checkpoint_publish(self,key,lease,stream,upload):
        self._journal_address(stream,0)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            _,seq,digest,size,sha,parts,published=self._ck_upload(key,lease,stream,upload)
            if not published:
                # The manifest's prefix was independently certified at begin.
                # Appends after that immutable prefix are allowed between chunks,
                # never require the trading loop to pause until upload completes.
                require(self._journal_head(key,stream)>=seq,"CHECKPOINT_HEAD_REGRESSION")
                proof=self.db.execute("SELECT seq,digest FROM f3m_checkpoint_scan WHERE key=? AND stream=?",(key,stream)).fetchone()
                require(proof is not None and (proof[0]>seq or proof==(seq,digest)),"CHECKPOINT_UNCERTIFIED_PREFIX")
                prior=self.db.execute("SELECT seq FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND published=1",(key,stream)).fetchone()
                require(prior is None or seq>prior[0],"CHECKPOINT_NOT_NEWER")
                self._ck_closed_group(key,stream,seq)
                h=hashlib.sha256()
                count=total=0
                for part,blob in self.db.execute("SELECT part,payload FROM f3m_checkpoint_parts WHERE key=? AND stream=? AND upload=? ORDER BY part",(key,stream,upload)):
                    require(part==count,"CHECKPOINT_PART_GAP")
                    h.update(blob)
                    count+=1
                    total+=len(blob)
                require(count==parts and total==size and h.hexdigest()==sha,"CHECKPOINT_PAYLOAD_MISMATCH")
                self.db.execute("UPDATE f3m_checkpoint_meta SET published=1 WHERE key=? AND stream=? AND upload=?",(key,stream,upload))
                self._ck_remove(key,stream,"upload<>?",(upload,))
        return {"upload":upload,"sequence":seq,"digest":digest,"published":True}

    def checkpoint_latest(self,key,lease,stream):
        self._journal_address(stream,0)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            head=self._journal_head(key,stream)
            row=self.db.execute("SELECT upload,seq,digest,boundary,observed,schema_id,size,sha,parts FROM f3m_checkpoint_meta "
                                "WHERE key=? AND stream=? AND published=1",(key,stream)).fetchone()
            if row:
                require(row[1]<=head,"CHECKPOINT_HEAD_REGRESSION")
                return {"head":head,"checkpoint":dict(zip(("upload","sequence","digest","boundary","observed","schema_id","size","sha","parts"),row))}
        return {"head":head,"checkpoint":None}

    def checkpoint_part(self,key,lease,stream,upload,part):
        self._journal_address(stream,0)
        require(type(part)is int and part>=0,"CHECKPOINT_PART")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key,lease)
            row=self.db.execute("SELECT p.payload FROM f3m_checkpoint_parts p JOIN f3m_checkpoint_meta m "
                "USING(key,stream,upload) WHERE p.key=? AND p.stream=? AND p.upload=? AND p.part=? AND m.published=1",(key,stream,upload,part)).fetchone()
            require(row is not None,"CHECKPOINT_PART_NOT_PUBLISHED")
            return {"upload":upload,"part":part,"data":base64.b64encode(row[0]).decode("ascii")}
