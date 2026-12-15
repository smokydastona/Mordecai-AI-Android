"""Phase 5 -- persistent memory & knowledge (SQLite-first, phone-friendly).

Deliberately starts where the mission says to start: evaluate lightweight
SQLite-backed storage before deploying a heavyweight vector service to
older Android hardware. Retrieval is hybrid:
* lexical TF-IDF-ish scoring over stored text, plus
* a deterministic feature-hashing vector (stdlib only) with cosine
  similarity -- no embedding model download, fully offline.
Records carry provenance (source, project, who/when), support dedup by
normalised-content hash, TTL pruning (pinned records exempt), export and
hard deletion (user-controlled retention). sqlite-vec / Qdrant remain
catalogued future options for a Linux host; nothing here precludes them.
"""
from __future__ import annotations

import hashlib
import math
import re
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

_TOKEN_RX = re.compile(r"[a-z0-9_]{2,}")
VECTOR_DIMS = 256


def _tokens(text: str) -> list[str]:
    return _TOKEN_RX.findall(text.lower())


def _normalised(text: str) -> str:
    return " ".join(_tokens(text))


def hash_vector(text: str, dims: int = VECTOR_DIMS) -> list[float]:
    vec = [0.0] * dims
    for tok in _tokens(text):
        digest = hashlib.md5(tok.encode("utf-8")).digest()  # noqa: S324 - non-crypto fingerprint
        idx = int.from_bytes(digest[:4], "little") % dims
        sign = 1.0 if digest[4] % 2 == 0 else -1.0  # signed hashing reduces collisions
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))  # both pre-normalised


@dataclass
class MemoryRecord:
    record_id: str
    content: str
    category: str = "fact"
    project: str = ""
    source: str = ""
    pinned: bool = False
    created_at: float = 0.0
    expires_at: float | None = None
    content_hash: str = ""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


class KnowledgeStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memory (
                record_id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'fact',
                project TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT '',
                pinned INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                expires_at REAL,
                content_hash TEXT NOT NULL UNIQUE,
                vector TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_memory_project ON memory(project);
            CREATE INDEX IF NOT EXISTS idx_memory_category ON memory(category);
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def add(self, content: str, *, category: str = "fact", project: str = "",
            source: str = "", pinned: bool = False, ttl_seconds: float | None = None,
            now: float | None = None) -> tuple[MemoryRecord, bool]:
        """Insert; returns (record, created). Duplicates return existing."""
        now = time.time() if now is None else now
        normalized = _normalised(content).encode("utf-8")
        project_bytes = project.encode("utf-8")
        digest = hashlib.sha256(
            b"mordecai:project-memory:v1\0"
            + len(project_bytes).to_bytes(8, "big")
            + project_bytes
            + normalized
        ).hexdigest()
        legacy_digest = hashlib.sha256(normalized).hexdigest()
        existing = self._conn.execute(
            "SELECT * FROM memory WHERE project = ? AND content_hash IN (?, ?)",
            (project, digest, legacy_digest),
        ).fetchone()
        if existing is not None:
            return self._row_to_record(existing), False
        record = MemoryRecord(
            record_id=uuid.uuid4().hex[:16], content=content, category=category,
            project=project, source=source, pinned=pinned, created_at=now,
            expires_at=(now + ttl_seconds if ttl_seconds else None), content_hash=digest)
        import json as _json
        self._conn.execute(
            "INSERT INTO memory VALUES (?,?,?,?,?,?,?,?,?,?)",
            (record.record_id, record.content, record.category, record.project,
             record.source, int(pinned), record.created_at, record.expires_at,
             digest, _json.dumps(hash_vector(content))))
        self._conn.commit()
        return record, True

    def _row_to_record(self, row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            record_id=row["record_id"], content=row["content"], category=row["category"],
            project=row["project"], source=row["source"], pinned=bool(row["pinned"]),
            created_at=row["created_at"], expires_at=row["expires_at"],
            content_hash=row["content_hash"])

    def search(self, query: str, *, limit: int = 10, project: str | None = None,
               category: str | None = None, now: float | None = None) -> list[dict]:
        """Hybrid lexical + hashed-vector retrieval with provenance."""
        import json as _json
        now = time.time() if now is None else now
        q_tokens = set(_tokens(query))
        q_vec = hash_vector(query)
        sql = ("SELECT * FROM memory WHERE (expires_at IS NULL OR expires_at > ?)")
        params: list = [now]
        if project is not None:
            sql += " AND project = ?"; params.append(project)
        if category is not None:
            sql += " AND category = ?"; params.append(category)
        rows = self._conn.execute(sql, params).fetchall()
        # document frequency for a light IDF term
        df: dict[str, int] = {}
        tokenised = []
        for row in rows:
            toks = _tokens(row["content"])
            tokenised.append((row, toks))
            for t in set(toks):
                df[t] = df.get(t, 0) + 1
        results = []
        n = max(len(rows), 1)
        for row, toks in tokenised:
            matched_tokens = sorted(q_tokens.intersection(toks))
            lexical = sum(math.log(1 + n / (1 + df.get(t, 0))) for t in matched_tokens)
            vec_score = cosine(q_vec, _json.loads(row["vector"]))
            score = lexical + 3.0 * max(vec_score, 0.0)
            if score <= 0:
                continue
            rec = self._row_to_record(row)
            results.append({"record": rec.to_dict(), "score": round(score, 4),
                            "lexical": round(lexical, 4), "vector": round(vec_score, 4),
                            "matched_tokens": matched_tokens})
        results.sort(key=lambda r: -r["score"])
        return results[:limit]

    def prune_expired(self, now: float | None = None) -> int:
        now = time.time() if now is None else now
        cur = self._conn.execute(
            "DELETE FROM memory WHERE expires_at IS NOT NULL AND expires_at <= ? AND pinned = 0",
            (now,))
        self._conn.commit()
        return cur.rowcount

    def delete(self, record_id: str) -> bool:
        cur = self._conn.execute("DELETE FROM memory WHERE record_id = ?", (record_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def export(self, *, project: str | None = None) -> list[dict]:
        if project is not None:
            rows = self._conn.execute("SELECT * FROM memory WHERE project = ?", (project,)).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM memory").fetchall()
        return [self._row_to_record(r).to_dict() for r in rows]

    def count(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM memory").fetchone()[0])
