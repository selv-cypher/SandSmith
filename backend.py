import sqlite3, json, os
from datetime import datetime, timezone
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="SandSmith Observability API")
API_KEY = os.getenv("SANDSMITH_API_KEY")
if API_KEY:
    @app.middleware("http")
    async def auth(request, call_next):
        if request.url.path.startswith(("/spans", "/traces")):
            if request.headers.get("x-api-key") != API_KEY:
                from fastapi.responses import JSONResponse
                return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DB = os.getenv("SANDSMITH_DB", "traces.db")

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

with get_db() as conn:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS traces (
        id TEXT PRIMARY KEY,
        name TEXT,
        status TEXT DEFAULT 'success',
        total_tokens INTEGER DEFAULT 0,
        total_cost REAL DEFAULT 0.0,
        total_latency_ms REAL DEFAULT 0.0,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS spans (
        id TEXT PRIMARY KEY,
        trace_id TEXT NOT NULL,
        parent_id TEXT,
        name TEXT,
        span_type TEXT,
        status TEXT,
        latency_ms REAL,
        tokens INTEGER DEFAULT 0,
        cost REAL DEFAULT 0.0,
        input TEXT,
        output TEXT,
        error TEXT,
        attributes TEXT,
        created_at TEXT,
        FOREIGN KEY (trace_id) REFERENCES traces(id)
    );
    CREATE INDEX IF NOT EXISTS idx_spans_trace ON spans(trace_id);
    CREATE INDEX IF NOT EXISTS idx_spans_parent ON spans(parent_id);
    """)
    conn.commit()

class SpanIn(BaseModel):
    id: str
    trace_id: str
    parent_id: str | None = None
    name: str
    span_type: str = "tool"
    status: str = "success"
    latency_ms: float = 0.0
    tokens: int = 0
    cost: float = 0.0
    input: str = ""
    output: str = ""
    error: str | None = None
    attributes: dict | None = None

@app.post("/spans")
def add_span(s: SpanIn):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute("INSERT OR REPLACE INTO traces (id, name, status, created_at) VALUES (?,?,?,?)",
                     (s.trace_id, s.name, "success", now))
        conn.execute("""INSERT OR REPLACE INTO spans
            (id, trace_id, parent_id, name, span_type, status, latency_ms, tokens, cost, input, output, error, attributes, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (s.id, s.trace_id, s.parent_id, s.name, s.span_type, s.status, s.latency_ms, s.tokens, s.cost,
             s.input, s.output, s.error, json.dumps(s.attributes or {}), now))
        # roll up totals
        rows = conn.execute("SELECT status, tokens, cost, latency_ms, parent_id, name FROM spans WHERE trace_id=?", (s.trace_id,)).fetchall()
        tot_tok = sum(r["tokens"] for r in rows)
        tot_cost = round(sum(r["cost"] for r in rows), 6)
        root = next((r for r in rows if r["parent_id"] is None), None)
        tot_lat = root["latency_ms"] if root else sum(r["latency_ms"] for r in rows)
        status = "error" if any(r["status"] == "error" for r in rows) else "success"
        name = root["name"] if root else s.name
        conn.execute("UPDATE traces SET name=?, status=?, total_tokens=?, total_cost=?, total_latency_ms=? WHERE id=?",
                     (name, status, tot_tok, tot_cost, tot_lat, s.trace_id))
        conn.commit()
    return {"ok": True}

@app.get("/traces")
def get_traces(limit: int = Query(50, le=500), offset: int = 0, status: str | None = None, name: str | None = None):
    with get_db() as conn:
        q = "SELECT * FROM traces WHERE 1=1"
        params = []
        if status:
            q += " AND status=?"; params.append(status)
        if name:
            q += " AND name LIKE ?"; params.append(f"%{name}%")
        q += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params += [limit, offset]
        traces = [dict(r) for r in conn.execute(q, params).fetchall()]
        for t in traces:
            spans = [dict(r) for r in conn.execute("SELECT * FROM spans WHERE trace_id=? ORDER BY created_at ASC", (t["id"],)).fetchall()]
            for sp in spans:
                try: sp["attributes"] = json.loads(sp["attributes"] or "{}")
                except Exception: sp["attributes"] = {}
            t["spans"] = spans
    return traces

@app.get("/traces/{trace_id}")
def get_trace(trace_id: str):
    with get_db() as conn:
        t = conn.execute("SELECT * FROM traces WHERE id=?", (trace_id,)).fetchone()
        if not t: return {"error": "not found"}
        t = dict(t)
        spans = [dict(r) for r in conn.execute("SELECT * FROM spans WHERE trace_id=? ORDER BY created_at ASC", (trace_id,)).fetchall()]
        for sp in spans:
            try: sp["attributes"] = json.loads(sp["attributes"] or "{}")
            except Exception: sp["attributes"] = {}
        t["spans"] = spans
        return t

@app.delete("/traces")
def clear_traces():
    with get_db() as conn:
        conn.execute("DELETE FROM spans")
        conn.execute("DELETE FROM traces")
        conn.commit()
    return {"ok": True}
