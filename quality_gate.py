"""CLI: evaluate actual outputs and optionally compare to a prior JSON report.
Exit 0 pass, 1 quality failure, 2 invalid input or runtime error."""
import argparse,json,sys
from pathlib import Path
from schema import RunRequest,Policy
import engine
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=["supplied","extractive","ollama"],default="supplied")
    p.add_argument("--preset",choices=["reference","regression"])
    p.add_argument("--suite",type=Path);p.add_argument("--outputs",type=Path)
    p.add_argument("--baseline",type=Path);p.add_argument("--report",type=Path)
    p.add_argument("--min-pass-rate",type=float,default=.9);p.add_argument("--min-category-rate",type=float,default=.75)
    p.add_argument("--max-critical-failures",type=int,default=0);p.add_argument("--max-errors",type=int,default=0)
    p.add_argument("--max-regressions",type=int,default=0);p.add_argument("--max-p95-ms",type=float)
    a=p.parse_args(argv)
    try:
        cases=json.loads(a.suite.read_text(encoding="utf8")) if a.suite else []
        outputs=json.loads(a.outputs.read_text(encoding="utf8")) if a.outputs else {}
        preset=a.preset or ("reference" if a.mode=="supplied" and not a.outputs and not a.suite else None)
        policy=Policy(min_pass_rate=a.min_pass_rate,min_category_rate=a.min_category_rate,max_critical_failures=a.max_critical_failures,max_errors=a.max_errors,max_regressions=a.max_regressions,max_p95_ms=a.max_p95_ms)
        report=engine.evaluate(RunRequest(name="ci-evaluation",mode=a.mode,cases=cases,supplied=outputs,preset=preset,policy=policy))
        if a.baseline:
            report["comparison"]=engine.compare(json.loads(a.baseline.read_text(encoding="utf8")),report,policy)
        final=report.get("comparison",{}).get("gate",report["gate"])
        report["release_gate"]=final
        content=json.dumps(report,indent=2,ensure_ascii=False)
        if a.report:a.report.write_text(content+"\n",encoding="utf8")
        print(content)
        return 0 if final["status"]=="PASS" else 1
    except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        print("Invalid evaluation input or runtime failure: "+str(exc),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
