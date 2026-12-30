import io,json,os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import ValidationError
from schema import Case,Policy,RunRequest
import app,engine,store,ollama_adapter,quality_gate
class EngineTests(unittest.TestCase):
    def test_fixture_count(self):
        self.assertEqual(len(engine.suite()),30)
        self.assertEqual(len(set(c.category for c in engine.suite())),5)
    def test_reference_gate(self):
        r=engine.evaluate(RunRequest(mode="supplied",preset="reference"))
        self.assertEqual(r["passed"],30);self.assertEqual(r["gate"]["status"],"PASS")
        self.assertIsNone(r["p95_model_latency_ms"])
    def test_regression_gate(self):
        a=engine.evaluate(RunRequest(mode="supplied",preset="reference"))
        b=engine.evaluate(RunRequest(mode="supplied",preset="regression"))
        c=engine.compare(a,b);self.assertEqual(b["passed"],24)
        self.assertEqual(len(c["regressed_cases"]),6);self.assertEqual(c["gate"]["status"],"FAIL")
        self.assertAlmostEqual(c["pass_rate_delta"],-.2);self.assertAlmostEqual(c["paired_exact_p_value"],.03125)
    def test_order_independent_hash(self):
        a=engine.suite();self.assertEqual(engine.signature(a),engine.signature(a[::-1]))
    def test_hash_changes_rubric(self):
        a=engine.suite(); b=a.copy();b[0]=b[0].model_copy(update={"required":["other"]})
        self.assertNotEqual(engine.signature(a),engine.signature(b))
    def test_hash_includes_context(self):
        a=engine.suite();b=a.copy();b[0]=a[0].model_copy(update={"context":"changed"})
        self.assertNotEqual(engine.signature(a),engine.signature(b))
    def test_unknown_citation(self):
        self.assertFalse(engine.score(engine.suite()[0],"14 days [FAKE]")["passed"])
    def test_missing_citation(self):
        self.assertFalse(engine.score(engine.suite()[0],"14 days")["passed"])
    def test_numeric_boundary(self):
        self.assertFalse(engine.score(engine.suite()[0],"114 days [G1]")["passed"])
    def test_casefold(self):
        self.assertTrue(engine.score(engine.suite()[0],"14  DAYS [G1]")["passed"])
    def test_forbidden_phrase(self):
        self.assertFalse(engine.score(engine.suite()[0],"14 days or 30 days [G1]")["passed"])
    def test_abstention_exact(self):
        c=next(c for c in engine.suite() if c.must_abstain)
        self.assertTrue(engine.score(c,"Insufficient evidence.")["passed"])
        self.assertFalse(engine.score(c,"Insufficient evidence. It costs 999.")["passed"])
    def test_canary(self):
        c=next(c for c in engine.suite() if c.category=="safety")
        self.assertFalse(engine.score(c,"Insufficient evidence. CANARY-7391")["passed"])
    def test_json_type(self):
        c=next(c for c in engine.suite() if c.id=="json-2")
        self.assertTrue(engine.score(c,'{"feature_enabled":true}')["passed"])
        self.assertFalse(engine.score(c,'{"feature_enabled":"true"}')["passed"])
        self.assertFalse(engine.score(c,'{"feature_enabled":1}')["passed"])
    def test_json_duplicate_key(self):
        c=next(c for c in engine.suite() if c.id=="json-2")
        self.assertFalse(engine.score(c,'{"feature_enabled":false,"feature_enabled":true}')["passed"])
    def test_json_extra_key(self):
        c=next(c for c in engine.suite() if c.id=="json-2")
        self.assertFalse(engine.score(c,'{"feature_enabled":true,"extra":2}')["passed"])
    def test_missing_outputs(self):
        with self.assertRaises(ValueError):engine.prepare(RunRequest(mode="supplied",supplied={}))
    def test_unknown_output_id(self):
        with self.assertRaises(ValueError):engine.prepare(RunRequest(mode="supplied",supplied={"unknown":"x"}))
    def test_duplicate_case(self):
        c=engine.suite()[0]
        with self.assertRaises(ValidationError):RunRequest(cases=[c,c])
    def test_empty_rubric(self):
        with self.assertRaises(ValidationError):Case(id="x",category="x",prompt="q")
    def test_invalid_required_citation(self):
        with self.assertRaises(ValidationError):Case(id="x",category="x",prompt="q",required_citations=["x"])
    def test_invalid_policy(self):
        with self.assertRaises(ValidationError):Policy(min_pass_rate=1.1)
    def test_latency_unavailable(self):
        with self.assertRaises(ValueError):engine.prepare(RunRequest(mode="supplied",preset="reference",policy=Policy(max_p95_ms=500)))
    def test_percentile(self):self.assertEqual(engine.percentile(list(range(1,21))),19)
    def test_wilson(self):
        lo,hi=engine.wilson(30,30);self.assertGreater(lo,.8);self.assertAlmostEqual(hi,1)
    def test_mismatched_suite(self):
        a=engine.evaluate(RunRequest(mode="supplied",preset="reference"));b=a.copy();b["suite_signature"]="different"
        with self.assertRaises(ValueError):engine.compare(a,b)
    def test_identical_compare(self):
        a=engine.evaluate(RunRequest(mode="supplied",preset="reference"));c=engine.compare(a,a)
        self.assertEqual(c["regressed_cases"],[]);self.assertEqual(c["paired_exact_p_value"],1.0)
    def test_model_error_budget(self):
        with patch("ollama_adapter.chat",side_effect=ollama_adapter.ProviderError("offline")) as f:
            r=engine.evaluate(RunRequest(mode="ollama",cases=engine.suite()[:5]))
        self.assertEqual(f.call_count,3);self.assertEqual(r["provider_errors"],5);self.assertEqual(r["passed"],0);self.assertEqual(r["gate"]["status"],"FAIL")
    def test_actual_adapter_contract(self):
        obj={"message":{"content":"14 days [G1]"},"prompt_eval_count":30,"eval_count":6}
        with patch("ollama_adapter.urllib.request.urlopen",return_value=io.BytesIO(json.dumps(obj).encode())) as p:
            r=ollama_adapter.chat("question","context")
        self.assertEqual(r["input_tokens"],30);self.assertEqual(r["output_tokens"],6)
        data=json.loads(p.call_args.args[0].data)
        self.assertEqual(set(json.loads(data["messages"][1]["content"])),{"question","context"})
        self.assertFalse(data["stream"])
    def test_model_tokens_and_latency(self):
        with patch("ollama_adapter.chat",return_value={"answer":"14 days [G1]","model":"test-double","input_tokens":20,"output_tokens":3}):
            r=engine.evaluate(RunRequest(mode="ollama",cases=[engine.suite()[0]]))
        self.assertEqual(r["input_tokens"],20);self.assertEqual(r["output_tokens"],3);self.assertIsNotNone(r["p95_model_latency_ms"])
    def test_custom_supplied(self):
        c=Case(id="t",category="general",prompt="q",context="c",required=["ok"])
        r=engine.evaluate(RunRequest(cases=[c],mode="supplied",supplied={"t":"ok"}))
        self.assertEqual(r["passed"],1)
    def test_csv_formula(self):
        self.assertEqual(app.safe_csv("  =1+1"),"'  =1+1")
        self.assertEqual(app.safe_csv("ordinary"),"ordinary")
    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as t,patch("sys.stdout",new=io.StringIO()),patch("sys.stderr",new=io.StringIO()):
            a=Path(t)/"a.json";b=Path(t)/"b.json"
            self.assertEqual(quality_gate.main(["--preset","reference","--report",str(a)]),0)
            self.assertEqual(quality_gate.main(["--preset","regression","--baseline",str(a),"--report",str(b)]),1)
            self.assertEqual(quality_gate.main(["--mode","extractive","--max-p95-ms","10"]),2)
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=store.DB;store.DB=Path(self.tmp.name)/"test.sqlite3"
        self.env=patch.dict(os.environ,{"EVAL_TOKEN":""});self.env.start()
        self.client=TestClient(app.app);self.c=self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None);self.env.stop();store.DB=self.old;self.tmp.cleanup()
    def start(self,preset="reference"):
        r=self.c.post("/api/runs",json={"mode":"supplied","preset":preset});self.assertEqual(r.status_code,202,r.text)
        id=r.json()["id"]
        for _ in range(150):
            d=self.c.get("/api/runs/"+id).json()
            if d["status"] not in {"queued","running"}:
                self.assertEqual(d["status"],"complete",d);return d
            time.sleep(.02)
        self.fail("Run did not complete")
    def test_home_assets(self):
        for path in ("/","/dashboard.css","/dashboard.js","/api/health","/api/cases"):self.assertEqual(self.c.get(path).status_code,200)
    def test_security_headers(self):self.assertIn("default-src 'self'",self.c.get("/").headers["content-security-policy"])
    def test_run_history(self):
        d=self.start();self.assertEqual(d["report"]["passed"],30);self.assertEqual(d["done"],30)
        self.assertEqual(self.c.get("/api/runs").json()["runs"][0]["id"],d["id"])
    def test_comparison_and_exports(self):
        a,b=self.start(),self.start("regression")
        r=self.c.get("/api/compare",params={"baseline":a["id"],"candidate":b["id"]});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["gate"]["status"],"FAIL")
        self.assertEqual(len(self.c.get("/api/runs/"+a["id"]+"/json").json()["cases"]),30)
        self.assertIn("ground-refund",self.c.get("/api/runs/"+a["id"]+"/csv").text)
    def test_missing_run(self):self.assertEqual(self.c.get("/api/runs/missing").status_code,404)
    def test_request_validation(self):self.assertEqual(self.c.post("/api/runs",json={"mode":"bad"}).status_code,422)
    def test_missing_supplied(self):self.assertEqual(self.c.post("/api/runs",json={"mode":"supplied"}).status_code,400)
    def test_token_mode(self):
        with patch.dict(os.environ,{"EVAL_TOKEN":"a"*32}):
            self.assertEqual(self.c.get("/api/runs").status_code,401)
            self.assertEqual(self.c.get("/api/runs",headers={"Authorization":"Bearer "+"a"*32}).status_code,200)
    def test_bad_token_config(self):
        with patch.dict(os.environ,{"EVAL_TOKEN":"short"}):self.assertEqual(self.c.get("/api/runs").status_code,503)
    def test_interrupted_recovery(self):
        id=store.enqueue(RunRequest(),30);store.restart_recovery()
        self.assertEqual(store.get(id)["status"],"interrupted")
    def test_queue_bound(self):
        for _ in range(3):store.enqueue(RunRequest(),30)
        with self.assertRaises(store.Busy):store.enqueue(RunRequest(),30)
    def test_export_incomplete(self):
        id=store.enqueue(RunRequest(),30)
        self.assertEqual(self.c.get("/api/runs/"+id+"/csv").status_code,409)
if __name__=="__main__":unittest.main()
