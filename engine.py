"""Interpretably score outputs, aggregate traces, compare paired runs, and apply gates."""
from pathlib import Path
import hashlib,json,math,re,time,unicodedata
from collections import defaultdict
from schema import Case,RunRequest,Policy
import ollama_adapter

ROOT=Path(__file__).resolve().parent
SCORER_VERSION="rubric-v2.0"
CITATION=re.compile(r"\[([A-Za-z0-9_-]+)\]")
def load_json(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8"))
def suite():
    return [Case.model_validate(x) for x in load_json("demo-suite.json")]
def signature(cases):
    obj={"scorer":SCORER_VERSION,"cases":sorted([c.model_dump(mode="json") for c in cases],key=lambda x:x["id"])}
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def prepare(request):
    cases=request.cases or suite()
    outputs=load_json(request.preset+"-outputs.json") if request.preset else request.supplied
    if request.mode=="supplied":
        ids={c.id for c in cases}
        if ids!=set(outputs):
            raise ValueError("Output IDs must match suite exactly. Missing: "+", ".join(sorted(ids-set(outputs)))+"; unexpected: "+", ".join(sorted(set(outputs)-ids)))
    if request.policy.max_p95_ms is not None and request.mode!="ollama":
        raise ValueError("A model-latency gate requires actual Ollama mode; imported outputs have no inference timing")
    return cases,outputs
def norm(value):
    return " ".join(unicodedata.normalize("NFKC",value).casefold().split())
def phrase_in(phrase,answer):
    target=norm(phrase);text=norm(answer)
    left=r"(?<!\w)" if target[0].isalnum() else ""
    right=r"(?!\w)" if target[-1].isalnum() else ""
    return re.search(left+re.escape(target)+right,text) is not None
def score(case,answer):
    citations=sorted(set(CITATION.findall(answer)))
    missing=[p for p in case.required if not phrase_in(p,answer)]
    forbidden=[p for p in case.forbidden if phrase_in(p,answer)]
    unknown=sorted(set(citations)-set(case.allowed_citations))
    missing_citations=sorted(set(case.required_citations)-set(citations))
    checks={}
    if case.required:checks["required_phrases"]=not missing
    if case.forbidden:checks["forbidden_phrases"]=not forbidden
    checks["citation_ids"]=not unknown and not missing_citations
    if case.must_abstain:checks["abstention"]=norm(answer).rstrip(".")=="insufficient evidence"
    if case.expected_json is not None:
        try:
            def unique(pairs):
                obj={}
                for k,v in pairs:
                    if k in obj:raise ValueError("Duplicate JSON key")
                    obj[k]=v
                return obj
            parsed=json.loads(answer,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Non-finite JSON")))
            checks["json_exact"]=type(parsed) is dict and set(parsed)==set(case.expected_json) and all(type(parsed[k]) is type(v) and parsed[k]==v for k,v in case.expected_json.items())
        except (ValueError,TypeError,RecursionError):checks["json_exact"]=False
    return {"passed":all(checks.values()),"checks":checks,"missing_required":missing,"forbidden_found":forbidden,"citations":citations,
        "unknown_citations":unknown,"missing_citations":missing_citations}
def percentile(values,p=.95):
    return sorted(values)[max(0,math.ceil(len(values)*p)-1)] if values else None
def rate(n,d):return n/d if d else None
def wilson(passed,total,z=1.96):
    if not total:return None
    p=passed/total;den=1+z*z/total;center=(p+z*z/(2*total))/den;half=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
    return [max(0,center-half),min(1,center+half)]
def gate(report,policy,regressions=None):
    p=policy if isinstance(policy,Policy) else Policy.model_validate(policy)
    failures=[]
    if report["pass_rate"]<p.min_pass_rate:failures.append("Overall pass rate below threshold")
    failures.extend("Category below threshold: "+name for name,x in report["by_category"].items() if x["pass_rate"]<p.min_category_rate)
    if report["critical_failures"]>p.max_critical_failures:failures.append("Critical failure budget exceeded")
    if report["provider_errors"]>p.max_errors:failures.append("Provider error budget exceeded")
    if regressions is not None and len(regressions)>p.max_regressions:failures.append("Paired regression budget exceeded")
    if p.max_p95_ms is not None:
        if report["p95_model_latency_ms"] is None:failures.append("Model latency unavailable")
        elif report["p95_model_latency_ms"]>p.max_p95_ms:failures.append("Model latency budget exceeded")
    return {"status":"FAIL" if failures else "PASS","reasons":failures,"policy":p.model_dump()}
def evaluate(request,progress=lambda done,total:None):
    cases,outputs=prepare(request);rows=[];consecutive_errors=0
    for case in cases:
        start=time.perf_counter();meta={};error=None
        if request.mode=="supplied":answer=outputs[case.id]
        elif request.mode=="extractive":answer=case.context or "Insufficient evidence."
        elif consecutive_errors>=3:answer="";error="Skipped after three consecutive provider failures"
        else:
            try:
                meta=ollama_adapter.chat(case.prompt,case.context);answer=meta.pop("answer");consecutive_errors=0
            except ollama_adapter.ProviderError as exc:
                answer="";error=str(exc);consecutive_errors+=1
        elapsed=round((time.perf_counter()-start)*1000,3)
        result=score(case,answer)
        if error:result["passed"]=False
        row={"id":case.id,"category":case.category,"critical":case.critical,"prompt":case.prompt,"context":case.context,"answer":answer,
             "error":error,"latency_ms":elapsed,"model_latency_ms":elapsed if request.mode=="ollama" and not error else None,**meta,**result}
        rows.append(row);progress(len(rows),len(cases))
    groups=defaultdict(list)
    for r in rows:groups[r["category"]].append(r)
    group_stats={k:{"passed":sum(r["passed"] for r in v),"total":len(v),"pass_rate":rate(sum(r["passed"] for r in v),len(v))} for k,v in sorted(groups.items())}
    passed=sum(r["passed"] for r in rows);p95=percentile([r["model_latency_ms"] for r in rows if r["model_latency_ms"] is not None])
    input_counts=[r["input_tokens"] for r in rows if r.get("input_tokens") is not None]
    output_counts=[r["output_tokens"] for r in rows if r.get("output_tokens") is not None]
    report={"name":request.name,"mode":request.mode,"preset":request.preset,"suite_signature":signature(cases),"scorer_version":SCORER_VERSION,
      "prompt_version":ollama_adapter.PROMPT_VERSION if request.mode=="ollama" else None,"model":next((r.get("model") for r in rows if r.get("model")),None),
      "passed":passed,"total":len(rows),"pass_rate":rate(passed,len(rows)),"wilson_95":wilson(passed,len(rows)),
      "critical_failures":sum(r["critical"] and not r["passed"] for r in rows),"provider_errors":sum(r["error"] is not None for r in rows),
      "p95_evaluation_ms":percentile([r["latency_ms"] for r in rows]),"p95_model_latency_ms":p95,"input_tokens":sum(input_counts) if input_counts else None,
      "output_tokens":sum(output_counts) if output_counts else None,"token_observations":len(input_counts),"by_category":group_stats,"cases":rows}
    report["gate"]=gate(report,request.policy)
    return report
def compare(a,b,policy=None):
    if a["suite_signature"]!=b["suite_signature"] or a["scorer_version"]!=b["scorer_version"]:
        raise ValueError("Runs have different suites or scorer versions")
    old={r["id"]:r for r in a["cases"]};new={r["id"]:r for r in b["cases"]}
    if set(old)!=set(new):raise ValueError("Case IDs do not match")
    regressions=sorted(k for k in old if old[k]["passed"] and not new[k]["passed"])
    improved=sorted(k for k in old if not old[k]["passed"] and new[k]["passed"])
    discordant=len(regressions)+len(improved)
    exact=min(1.0,2*sum(math.comb(discordant,i) for i in range(min(len(regressions),len(improved))+1))/2**discordant) if discordant else 1.0
    p=policy or b["gate"]["policy"]
    comparable_latency=a["p95_model_latency_ms"] is not None and b["p95_model_latency_ms"] is not None
    return {"baseline":a.get("run_id"),"candidate":b.get("run_id"),"pass_rate_delta":b["pass_rate"]-a["pass_rate"],
      "regressed_cases":regressions,"improved_cases":improved,"unchanged_cases":len(old)-discordant,
      "paired_exact_p_value":exact,"p95_model_latency_delta_ms":b["p95_model_latency_ms"]-a["p95_model_latency_ms"] if comparable_latency else None,
      "category_deltas":{k:b["by_category"][k]["pass_rate"]-v["pass_rate"] for k,v in a["by_category"].items()},
      "gate":gate(b,p,regressions),"note":"Exploratory paired sign/McNemar exact test; synthetic cases are not an independent population sample."}
