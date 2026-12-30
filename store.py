"""Durable run history and bounded single-process job queue."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3,json,os,time,uuid
DB=Path(os.getenv("EVAL_DB","local_data/evalforge.sqlite3"))
class Missing(Exception):pass
class Busy(Exception):pass
@contextmanager
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=15,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA busy_timeout=15000")
    db.execute("""CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,name TEXT NOT NULL,mode TEXT NOT NULL,
        created REAL NOT NULL,status TEXT NOT NULL,done INTEGER NOT NULL,total INTEGER NOT NULL,
        request TEXT NOT NULL,report TEXT,error TEXT)""")
    try:yield db
    finally:db.close()
def restart_recovery():
    with connect() as db:db.execute("UPDATE runs SET status='interrupted',error='Process restarted before run completed' WHERE status IN ('queued','running')")
def enqueue(request,total):
    id=uuid.uuid4().hex[:16]
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            active=db.execute("SELECT COUNT(*) FROM runs WHERE status IN ('queued','running')").fetchone()[0]
            if active>=3:raise Busy("Queue is full; wait for an active run")
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)",(id,request.name,request.mode,time.time(),"queued",0,total,request.model_dump_json(),None,None))
            db.execute("COMMIT")
        except BaseException:db.execute("ROLLBACK");raise
    return id
def update(id,status,done=None,report=None,error=None):
    with connect() as db:
        if done is None:db.execute("UPDATE runs SET status=?,report=?,error=? WHERE id=?",(status,json.dumps(report) if report else None,error,id))
        else:db.execute("UPDATE runs SET status=?,done=?,report=?,error=? WHERE id=?",(status,done,json.dumps(report) if report else None,error,id))
def detail(row):
    result={k:row[k] for k in ("id","name","mode","created","status","done","total","error")}
    if row["report"]:
        report=json.loads(row["report"]);report["run_id"]=row["id"];result["report"]=report
    return result
def get(id):
    with connect() as db:row=db.execute("SELECT * FROM runs WHERE id=?",(id,)).fetchone()
    if not row:raise Missing("Run not found")
    return detail(row)
def history():
    with connect() as db:rows=db.execute("SELECT * FROM runs ORDER BY created DESC LIMIT 100").fetchall()
    result=[]
    for row in rows:
        d=detail(row)
        if "report" in d:
            r=d.pop("report");d["summary"]={k:r[k] for k in ("passed","total","pass_rate","critical_failures","provider_errors","gate","preset","model","suite_signature")}
        result.append(d)
    return result
