import hashlib
import json
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError
from azure.storage.blob import BlobClient


class Rejected(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


def fingerprint(data: dict) -> str:
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


class Catalog:
    """Immutable source for materials, drawings and BOM. Contains no approval or ECR table."""

    def __init__(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(Path(__file__).with_name("seed.sql").read_text(encoding="utf-8"))
            self.image = db.serialize()

    def run(self, op):
        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            db.deserialize(self.image)
            db.execute("PRAGMA query_only=ON")
            return op(db)


class Store:
    """Each request works on a consistent SQLite image. Blob ETags arbitrate replicas and revisions."""

    def __init__(self, blob: BlobClient):
        self.blob = blob
        self.lock = threading.Lock()
        self.seed = "\n".join(Path(__file__).with_name(f).read_text(encoding="utf-8") for f in ("seed.sql","state.sql"))

    def run(self, op, *, write=False):
        with self.lock, closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            try:
                stream = self.blob.download_blob()
            except ResourceNotFoundError as exc:
                if exc.error_code != "BlobNotFound":
                    raise
                db.executescript(self.seed)
                etag = None
            else:
                db.deserialize(stream.readall())
                etag = stream.properties.etag
            db.execute("PRAGMA foreign_keys=ON")
            result = op(db)
            if write or etag is None:
                db.commit()
                opts = {} if etag is None else {"overwrite": True, "etag": etag, "match_condition": MatchConditions.IfNotModified}
                try:
                    self.blob.upload_blob(db.serialize(), **opts)
                except (ResourceModifiedError, ResourceExistsError) as exc:
                    raise Rejected(409, "상태가 갱신되었습니다. 다시 조회하세요.") from exc
            return result


def rows(db, query, args):
    return [dict(r) for r in db.execute(query, args)]


def record(db, pending_id, data, approved, actor):
    hashed = fingerprint(data)
    current = db.execute("SELECT * FROM approval_decisions WHERE pending_id=?", (pending_id,)).fetchone()
    if current:
        if (current["payload_hash"], current["actor"], bool(current["approved"])) != (hashed,actor,approved):
            raise Rejected(409, "기존 결정과 일치하지 않습니다.")
    else:
        db.execute("INSERT INTO approval_decisions(pending_id,payload_hash,actor,approved,expires) VALUES(?,?,?,?,?)",
                   (pending_id,hashed,actor,approved,int(time.time())+300))
    return {"request_id":pending_id, "decision":"approved" if approved else "rejected", "payload_hash":hashed}


def get_ecr(db, seq):
    vals = rows(db, "SELECT drawing_id,rev,line_no,from_id,to_id,evidence_ref,reason,status FROM ecrs WHERE seq=?", (seq,))
    if not vals:
        raise Rejected(404, "해당 ECR이 없습니다.")
    return {**vals[0], "ecr_no":f"ECR-DEMO-{seq:04d}"}


def register(db, data):
    key, hashed = data["request_id"], fingerprint(data)
    existing = db.execute("SELECT seq,payload_hash FROM ecrs WHERE request_id=?", (key,)).fetchone()
    if existing:
        if existing["payload_hash"] != hashed:
            raise Rejected(409, "동일 요청 ID의 내용이 변경되었습니다.")
        return get_ecr(db, existing["seq"])
    decision = db.execute("SELECT * FROM approval_decisions WHERE pending_id=?", (key,)).fetchone()
    if not decision or not decision["approved"] or decision["consumed"] or decision["expires"] <= time.time() or decision["payload_hash"] != hashed:
        raise Rejected(403, "이 요청 본문에 대한 유효한 사람 승인이 없습니다.")
    latest = db.execute("SELECT rev FROM drawing_revisions WHERE drawing_id=? AND state='RELEASED' ORDER BY effective_on DESC,rev DESC LIMIT 1", (data["drawing_id"],)).fetchone()
    line = db.execute("SELECT material_id FROM bom_lines WHERE drawing_id=? AND rev=? AND line_no=?", (data["drawing_id"],data["rev"],data["line_no"])).fetchone()
    eligible = db.execute("""SELECT 1 FROM material_alternates a JOIN materials x ON x.id=a.base_id JOIN materials y ON y.id=a.alt_id
        WHERE x.id=? AND y.id=? AND x.spec_family='F42' AND y.spec_family=x.spec_family AND x.color_code='BL' AND y.color_code=x.color_code
        AND a.qa_result='PASS' AND a.passed_samples>=1""",(data["from_id"],data["to_id"])).fetchone()
    if not latest or latest["rev"] != data["rev"] or not line or line["material_id"] != data["from_id"] or not eligible:
        raise Rejected(409, "현행 도면/BOM 또는 대체 조건과 일치하지 않습니다.")
    cur = db.execute("""INSERT INTO ecrs(request_id,payload_hash,drawing_id,rev,line_no,from_id,to_id,evidence_ref,reason,status)
        VALUES(?,?,?,?,?,?,?,?,?, 'REGISTERED')""", (key,hashed,data["drawing_id"],data["rev"],data["line_no"],data["from_id"],data["to_id"],data["evidence_ref"],data["reason"]))
    db.execute("UPDATE approval_decisions SET consumed=1 WHERE pending_id=?",(key,))
    return get_ecr(db, cur.lastrowid)
