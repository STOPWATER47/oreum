"""DB 연결 계층
- Turso 접속 정보(TURSO_DATABASE_URL, TURSO_AUTH_TOKEN)가 있으면 → Turso 클라우드 DB (HTTP API)
- 없으면 → 내 컴퓨터의 SQLite 파일(oreum.db) 로 동작 (로컬 테스트용)
두 방식 모두 같은 SQL(SQLite 문법)을 그대로 사용한다.
"""
import os
import sqlite3
import threading
from pathlib import Path

BASE = Path(__file__).parent


class DBError(Exception):
    pass


# ---------------------------------------------------------------- 로컬 SQLite
class LocalDB:
    kind = "로컬 SQLite"

    def __init__(self, path):
        # isolation_level=None → 트랜잭션을 BEGIN/COMMIT 으로 직접 관리
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")   # 외래키 제약 활성화
        self.lock = threading.Lock()
        self.version = 0                                # 쓰기를 할 때마다 1씩 증가 (화면 캐시 갱신용)

    def query(self, sql, params=()):
        with self.lock:
            try:
                return [dict(r) for r in self.conn.execute(sql, params).fetchall()]
            except sqlite3.Error as e:
                raise DBError(str(e)) from e

    def execute(self, sql, params=()):
        with self.lock:
            try:
                cur = self.conn.execute(sql, params)
                self.conn.commit()
                self.version += 1
                return cur.rowcount, cur.lastrowid
            except sqlite3.Error as e:
                self.conn.rollback()
                raise DBError(str(e)) from e

    def transaction(self, statements):
        """[(sql, params), ...] 를 하나의 트랜잭션으로 실행 (하나라도 실패하면 전부 취소)"""
        with self.lock:
            try:
                self.conn.execute("BEGIN")
                for sql, params in statements:
                    self.conn.execute(sql, params)
                self.conn.execute("COMMIT")
                self.version += 1
            except sqlite3.Error as e:
                self.conn.execute("ROLLBACK")
                raise DBError(str(e)) from e


# ---------------------------------------------------------------- Turso (HTTP)
class TursoDB:
    kind = "Turso 클라우드"

    def __init__(self, url, token):
        import requests
        self.base = url.replace("libsql://", "https://").rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {token}"})
        self.version = 0                                # 쓰기를 할 때마다 1씩 증가 (화면 캐시 갱신용)

    @staticmethod
    def _enc(v):
        if v is None:
            return {"type": "null"}
        if isinstance(v, bool):
            return {"type": "integer", "value": str(int(v))}
        if isinstance(v, int):
            return {"type": "integer", "value": str(v)}
        if isinstance(v, float):
            return {"type": "float", "value": v}
        return {"type": "text", "value": str(v)}

    @staticmethod
    def _dec(v):
        t = v.get("type")
        if t == "null":
            return None
        if t == "integer":
            return int(v["value"])
        if t == "float":
            return float(v["value"])
        return v.get("value")

    def _stmt(self, sql, params=()):
        return {"sql": sql, "args": [self._enc(p) for p in params]}

    def _pipeline(self, reqs):
        body = {"requests": [{"type": "execute", "stmt": {"sql": "PRAGMA foreign_keys = ON"}}]
                + reqs + [{"type": "close"}]}
        try:
            r = self.session.post(f"{self.base}/v2/pipeline", json=body, timeout=90)
        except Exception as e:
            raise DBError(f"Turso 연결 실패: {e}") from e
        if r.status_code != 200:
            raise DBError(f"Turso 응답 오류 {r.status_code}: {r.text[:200]}")
        results = r.json()["results"][1:-1]
        for res in results:
            if res["type"] == "error":
                raise DBError(res["error"]["message"])
        return results

    def query(self, sql, params=()):
        res = self._pipeline([{"type": "execute", "stmt": self._stmt(sql, params)}])[0]
        result = res["response"]["result"]
        cols = [c["name"] for c in result["cols"]]
        return [dict(zip(cols, [self._dec(v) for v in row])) for row in result["rows"]]

    def execute(self, sql, params=()):
        res = self._pipeline([{"type": "execute", "stmt": self._stmt(sql, params)}])[0]
        self.version += 1
        result = res["response"]["result"]
        lid = result.get("last_insert_rowid")
        return result.get("affected_row_count", 0), int(lid) if lid else None

    def transaction(self, statements):
        # BEGIN → 문장들(앞 단계 성공 시에만 실행) → COMMIT, 실패하면 ROLLBACK
        steps = [{"stmt": {"sql": "BEGIN"}}]
        for sql, params in statements:
            steps.append({"stmt": self._stmt(sql, params),
                          "condition": {"type": "ok", "step": len(steps) - 1}})
        commit_idx = len(steps)
        steps.append({"stmt": {"sql": "COMMIT"},
                      "condition": {"type": "ok", "step": commit_idx - 1}})
        steps.append({"stmt": {"sql": "ROLLBACK"},
                      "condition": {"type": "not", "cond": {"type": "ok", "step": commit_idx}}})
        res = self._pipeline([{"type": "batch", "batch": {"steps": steps}}])[0]
        self.version += 1
        errors = [e for e in res["response"]["result"]["step_errors"] if e]
        if errors:
            raise DBError(errors[0]["message"])


# ---------------------------------------------------------------- 연결 선택
def connect(secrets=None):
    secrets = secrets or {}
    url = secrets.get("TURSO_DATABASE_URL") or os.environ.get("TURSO_DATABASE_URL")
    token = secrets.get("TURSO_AUTH_TOKEN") or os.environ.get("TURSO_AUTH_TOKEN")
    if url and token:
        return TursoDB(url, token)
    return LocalDB(str(BASE / "oreum.db"))


def ensure_schema(db):
    """테이블이 없으면 만들고 샘플 데이터를 넣는다 (처음 한 번)"""
    exists = db.query("SELECT name FROM sqlite_master WHERE type='table' AND name='peaks'")
    if exists:
        return False
    sql = (BASE / "schema.sql").read_text(encoding="utf-8")
    body = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    stmts = [(s.strip(), ()) for s in body.split(";") if s.strip()]
    db.transaction(stmts)
    from seed_data import seed_statements
    db.transaction(seed_statements())
    return True



def migrate(db):
    """예전 버전으로 만든 DB 에 새 열(형태, 높이 출처, 경로)을 추가하고 채운다. 이미 있으면 아무것도 안 함."""
    import json
    cols = {r["name"] for r in db.query("PRAGMA table_info(peaks)")}
    ccols = {r["name"] for r in db.query("PRAGMA table_info(courses)")}
    if {"shape", "height_source"} <= cols and "path" in ccols:
        return False
    from seed_data import read_peaks, read_routes
    stmts = []
    if "shape" not in cols:
        stmts.append(("ALTER TABLE peaks ADD COLUMN shape TEXT", ()))
    if "height_source" not in cols:
        stmts.append(("ALTER TABLE peaks ADD COLUMN height_source TEXT", ()))
    if "path" not in ccols:
        stmts.append(("ALTER TABLE courses ADD COLUMN path TEXT", ()))
    for p in read_peaks():
        stmts.append(("UPDATE peaks SET shape = ?, height_source = ?, elevation_m = ?, prominence_m = ?"
                      " WHERE kakao_place_id = ?",
                      (p.get("shape") or None, p.get("height_src") or None, int(p["elevation_m"]),
                       int(p["prominence_m"]), p["kakao_id"])))
    routes = read_routes()
    for name, path in routes.get("hallasan", {}).items():
        stmts.append(("UPDATE courses SET path = ? WHERE name = ? AND is_estimated = 0", (json.dumps(path), name)))
    for kid, path in routes.get("oreum", {}).items():
        stmts.append(("UPDATE courses SET path = ? WHERE is_estimated = 1 AND peak_id ="
                      " (SELECT peak_id FROM peaks WHERE kakao_place_id = ?)", (json.dumps(path), kid)))
    db.transaction(stmts)
    return True
