"""Append-only engine replay inputs; independent of broker order receipts."""
import json
import re


class ReplayJournal:
    def initialize_journal(self):
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS f3m_replay_journal("
            "key TEXT NOT NULL, stream TEXT NOT NULL, sequence INTEGER NOT NULL, "
            "payload TEXT NOT NULL, PRIMARY KEY(key,stream,sequence))"
        )
        self.db.commit()

    @staticmethod
    def _journal_address(stream, after):
        if not isinstance(stream, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,96}", stream):
            raise ValueError("JOURNAL_STREAM_INVALID")
        if type(after) is not int or not 0 <= after < 2**63 - 128:
            raise ValueError("JOURNAL_CURSOR_INVALID")

    def _journal_head(self, key, stream):
        return self.db.execute(
            "SELECT COALESCE(MAX(sequence),0) FROM f3m_replay_journal WHERE key=? AND stream=?",
            (key, stream),
        ).fetchone()[0]

    def append_journal(self, key, lease, stream, after, records):
        self._journal_address(stream, after)
        if not isinstance(records, list) or not 1 <= len(records) <= 128:
            raise ValueError("JOURNAL_BATCH_INVALID")
        allowed = {"Header", "Daily", "Warm", "Ready", "Event", "Claim", "Result", "Bootstrap", "PaperReceipt"}
        encoded = []
        for record in records:
            if (not isinstance(record, dict) or set(record) != {"Kind", "Data"}
                or not isinstance(record["Kind"], str) or record["Kind"] not in allowed
                or not isinstance(record["Data"], dict)):
                raise ValueError("JOURNAL_RECORD_INVALID")
            encoded.append(json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":")))
        if sum(len(value.encode("utf-8")) for value in encoded) > 512 * 1024:
            raise ValueError("JOURNAL_BATCH_TOO_LARGE")
        end = after + len(encoded)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            head = self._journal_head(key, stream)
            if after < head:
                existing = self.db.execute(
                    "SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? "
                    "AND sequence>? AND sequence<=? ORDER BY sequence", (key, stream, after, end)
                ).fetchall()
                # An ACK-loss retry is accepted only when the ENTIRE original
                # batch already exists byte-for-byte after canonicalization.
                if [row[0] for row in existing] != encoded:
                    raise ValueError("JOURNAL_RETRY_CONFLICT")
            elif after == head:
                self.db.executemany("INSERT INTO f3m_replay_journal VALUES(?,?,?,?)",
                                    [(key, stream, after + i + 1, value) for i, value in enumerate(encoded)])
                head = end
            else:
                raise ValueError("JOURNAL_CURSOR_GAP")
        return {"committed_through": end, "head": head}

    def read_journal(self, key, lease, stream, after, limit):
        self._journal_address(stream, after)
        if type(limit) is not int or not 1 <= limit <= 128:
            raise ValueError("JOURNAL_LIMIT_INVALID")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._touch(key, lease)
            head = self._journal_head(key, stream)
            if after > head:
                raise ValueError("JOURNAL_CURSOR_GAP")
            rows = self.db.execute(
                "SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? "
                "AND sequence>? ORDER BY sequence LIMIT ?", (key, stream, after, limit)
            ).fetchall()
            # Bound each response independently of row count, below wire limits.
            page, size = [], 0
            for sequence, payload in rows:
                length = len(payload.encode("utf-8"))
                if page and size + length > 512 * 1024:
                    break
                page.append({"sequence": sequence, "record": json.loads(payload)})
                size += length
        return {"head": head, "records": page}
