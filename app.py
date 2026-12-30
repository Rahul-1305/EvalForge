"""FastAPI evaluation workspace with persistent jobs, paired comparison and export."""
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv,io,json,os,hmac
from fastapi import FastAPI,HTTPException,Request,Depends
from fastapi.responses import FileResponse,Response
from schema import RunRequest,Policy
import engine,store
ROOT=Path(__file__).resolve().parent
executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="evalforge")
@asynccontextmanager
async def lifespan(app):
    store.restart_recovery()
    yield
app=FastAPI(title="EvalForge",version="2.0.0",description="Deterministic rubric evaluation, real optional model inference and paired release gates.",lifespan=lifespan)
def auth(request:Request):
    secret=os.getenv("EVAL_TOKEN","")
    if secret:
        value=request.headers.get("authorization","")
        if len(secret)<16 or not secret.isascii():raise HTTPException(503,"EVAL_TOKEN must be ASCII and >=16 characters")
        if not value.startswith("Bearer ") or not value[7:].isascii() or not hmac.compare_digest(value[7:],secret):raise HTTPException(401,"Bearer token required")
@app.middleware("http")
async def security(request,call_next):
    response=await call_next(request)
    for k,v in {"X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Cache-Control":"no-store","Referrer-Policy":"no-referrer"}.items():response.headers[k]=v
    if request.url.path not in {"/docs","/redoc"}:response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
    return response
@app.get("/",include_in_schema=False)
def home():return FileResponse(ROOT/"dashboard.html")
@app.get("/dashboard.css",include_in_schema=False)
def css():return FileResponse(ROOT/"dashboard.css",media_type="text/css")
@app.get("/dashboard.js",include_in_schema=False)
def js():return FileResponse(ROOT/"dashboard.js",media_type="application/javascript")
@app.get("/api/health")
def health():return {"status":"ok","version":"2.0.0","scorer":engine.SCORER_VERSION,"token_required":bool(os.getenv("EVAL_TOKEN",""))}
@app.get("/api/cases",dependencies=[Depends(auth)])
def cases():return {"cases":[c.model_dump() for c in engine.suite()],"suite_signature":engine.signature(engine.suite())}
def worker(id,request):
    try:
        store.update(id,"running",0)
        report=engine.evaluate(request,lambda done,total:store.update(id,"running",done))
        store.update(id,"complete",report["total"],report)
    except Exception as exc:
        store.update(id,"failed",error="Evaluation failed: "+type(exc).__name__)
@app.post("/api/runs",status_code=202,dependencies=[Depends(auth)])
def run(request:RunRequest):
    try:
        cases,_=engine.prepare(request)
        id=store.enqueue(request,len(cases))
    except ValueError as exc:raise HTTPException(400,str(exc))
    except store.Busy as exc:raise HTTPException(429,str(exc))
    try:executor.submit(worker,id,request)
    except RuntimeError:store.update(id,"failed",error="Worker unavailable")
    return store.get(id)
@app.get("/api/runs",dependencies=[Depends(auth)])
def history():return {"runs":store.history()}
@app.get("/api/runs/{id}",dependencies=[Depends(auth)])
def get(id:str):
    try:return store.get(id)
    except store.Missing as exc:raise HTTPException(404,str(exc))
def completed(id):
    item=get(id)
    if item["status"]!="complete":raise HTTPException(409,"Run has not completed")
    return item["report"]
@app.get("/api/compare",dependencies=[Depends(auth)])
def compare(baseline:str,candidate:str):
    try:return engine.compare(completed(baseline),completed(candidate))
    except ValueError as exc:raise HTTPException(400,str(exc))
@app.get("/api/runs/{id}/json",dependencies=[Depends(auth)])
def export_json(id:str):
    return Response(json.dumps(completed(id),indent=2,ensure_ascii=False),media_type="application/json",headers={"Content-Disposition":f"attachment; filename=eval-{id}.json"})
def safe_csv(v):
    if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")):return "'"+v
    if isinstance(v,str) and v.startswith(("\t","\r","\n")):return "'"+v
    return v
@app.get("/api/runs/{id}/csv",dependencies=[Depends(auth)])
def export_csv(id:str):
    buf=io.StringIO(newline="");w=csv.writer(buf);w.writerow(["case","category","critical","passed","evaluation_ms","model_latency_ms","answer","failed_checks","error"])
    for r in completed(id)["cases"]:
        w.writerow([safe_csv(v) for v in [r["id"],r["category"],r["critical"],r["passed"],r["latency_ms"],r["model_latency_ms"],r["answer"],",".join(k for k,v in r["checks"].items() if not v),r["error"]]])
    return Response(buf.getvalue(),media_type="text/csv",headers={"Content-Disposition":f"attachment; filename=eval-{id}.csv"})
