"""Verify real Uvicorn HTTP workflow in an isolated SQLite database."""
import json,os,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
def main():
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        with open(Path(tmp)/"server.log","w+") as log:
            server=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],env={**os.environ,"EVAL_DB":str(Path(tmp)/"smoke.db"),"EVAL_TOKEN":""},stdout=log,stderr=log)
            def api(path,data=None):
                req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
            def run(preset):
                id=api("/api/runs",{"mode":"supplied","preset":preset})["id"]
                for _ in range(100):
                    d=api("/api/runs/"+id)
                    if d["status"]=="complete":return d
                    if d["status"] in {"failed","interrupted"}:raise RuntimeError(d)
                    time.sleep(.05)
                raise RuntimeError("Evaluation did not complete")
            try:
                for _ in range(60):
                    try:api("/api/health");break
                    except OSError:time.sleep(.2)
                else:raise RuntimeError("Server did not start")
                with urllib.request.urlopen(base+"/") as r:assert b"Model quality, measured." in r.read()
                a,b=run("reference"),run("regression");assert a["report"]["passed"]==30 and b["report"]["passed"]==24
                result=api("/api/compare?baseline="+a["id"]+"&candidate="+b["id"]);assert result["gate"]["status"]=="FAIL" and len(result["regressed_cases"])==6
                with urllib.request.urlopen(base+"/api/runs/"+a["id"]+"/csv") as r:assert b"ground-refund" in r.read()
                print("PASS: live HTTP dashboard, queued runs, 30/30 reference, 24/30 candidate, paired gate and CSV export.")
            finally:
                server.terminate()
                try:server.wait(10)
                except subprocess.TimeoutExpired:server.kill();server.wait()
if __name__=="__main__":main()
