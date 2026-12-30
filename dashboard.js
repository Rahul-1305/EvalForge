"use strict";
const $=id=>document.getElementById(id);
let runList=[],selected=null,selectedId=null,requireToken=false,refreshing=false;
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined&&text!==null)e.textContent=String(text);if(cls)e.className=cls;return e}
function badge(text,state){return el("span",text,"badge "+(state||""))}
function note(msg,error=false){$("notice").textContent=msg;$("notice").className=error?"error":""}
function headers(){let h={"Content-Type":"application/json"};if(requireToken)h.Authorization="Bearer "+$("token").value;return h}
async function raw(path,body){const r=await fetch(path,{method:body?"POST":"GET",headers:headers(),body:body?JSON.stringify(body):undefined});if(!r.ok){const d=await r.json().catch(()=>({detail:r.statusText}));throw Error(typeof d.detail==="string"?d.detail:JSON.stringify(d.detail))}return r}
async function api(path,body){return (await raw(path,body)).json()}
function pct(x){return (100*x).toFixed(1)+"%"}
function signed(x){return (x>=0?"+":"")+Number((x*100).toFixed(1))+" pp"}
function empty(target,text){target.replaceChildren(el("p",text,"empty"))}
function setGate(status){$("gate").textContent=status;$("gate").className="badge "+(status==="PASS"?"pass":status==="FAIL"?"fail":"")}
function showReasons(target,reasons){target.replaceChildren();if(!reasons.length)target.append(el("p","All configured quality thresholds passed.","muted"));else for(const reason of reasons)target.append(el("p","• "+reason,"muted"))}
function renderReport(d){
 selected=d;selectedId=d.id;$("selected-title").textContent=d.name;$("selected-meta").textContent=d.status+" · "+d.mode+" · "+d.done+"/"+d.total+" cases";
 const r=d.report;
 for(const id of ["rate","critical","errors","latency"])$(id).textContent="—";
 $("count").textContent=d.done+"/"+d.total+" processed";$("csv").disabled=!r;$("json").disabled=!r;
 if(!r){setGate(d.status.toUpperCase());empty($("categories"),d.error||"Evaluation pending. Results will appear here.");empty($("case-list"),"No completed case report.");$("gate-reasons").replaceChildren();return}
 setGate(r.gate.status);$("rate").textContent=pct(r.pass_rate);$("count").textContent=r.passed+"/"+r.total+" cases passed";$("critical").textContent=r.critical_failures;$("errors").textContent=r.provider_errors;$("latency").textContent=r.p95_model_latency_ms==null?"N/A":Math.round(r.p95_model_latency_ms)+" ms";
 const cats=$("categories");cats.replaceChildren();
 for(const [k,v] of Object.entries(r.by_category)){const row=el("div",null,"category-row"),p=el("progress");p.max=1;p.value=v.pass_rate;p.setAttribute("aria-label",k+" pass rate");row.append(el("span",k),p,el("strong",v.passed+"/"+v.total));cats.append(row)}
 showReasons($("gate-reasons"),r.gate.reasons);renderCases();
}
function renderCases(){
 const list=$("case-list"),filter=$("filter").value;list.replaceChildren();if(!selected?.report){empty(list,"Select an evaluation.");return}
 const rows=selected.report.cases.filter(r=>filter==="all"||(filter==="pass"?r.passed:!r.passed));
 if(!rows.length){empty(list,"No matching cases.");return}
 for(const r of rows){const d=el("details",null,"case"),summary=el("summary");summary.append(el("span",r.id+" · "+r.category+(r.critical?" · critical":"")),badge(r.passed?"PASS":"FAIL",r.passed?"pass":"fail"));d.append(summary,el("p","Question: "+r.prompt),el("p","Context: "+(r.context||"(none)")),el("p","Output"),el("pre",r.answer||"(empty)"),el("p","Rubric checks: "+Object.entries(r.checks).map(([k,v])=>k+": "+(v?"pass":"fail")).join(" · ")));
 const issues=[...r.missing_required.map(x=>"Missing phrase: "+x),...r.forbidden_found.map(x=>"Forbidden phrase: "+x),...r.unknown_citations.map(x=>"Unknown citation: "+x),...r.missing_citations.map(x=>"Missing citation: "+x)];if(r.error)issues.push(r.error);if(issues.length)d.append(el("p",issues.join(" · ")));d.append(el("p","Evaluation time: "+r.latency_ms+" ms"));list.append(d)}
}
function renderHistory(){
 const h=$("run-history");h.replaceChildren();if(!runList.length)empty(h,"No evaluations yet.");
 for(const r of runList){const b=el("button",null,"run-item"+(r.id===selectedId?" active":""));b.type="button";b.append(el("strong",r.name),el("small",r.status+" · "+r.mode+" · "+(r.summary?pct(r.summary.pass_rate):r.done+"/"+r.total)));b.onclick=()=>openRun(r.id);h.append(b)}
 const completed=runList.filter(r=>r.status==="complete");for(const id of ["baseline","candidate"]){let s=$(id),old=s.value;s.replaceChildren(...completed.map(r=>{const o=el("option",r.name+" · "+pct(r.summary.pass_rate));o.value=r.id;return o}));if(completed.some(r=>r.id===old))s.value=old;else if(id==="baseline"&&completed.length>1)s.value=completed.at(-1).id}
 $("compare-button").disabled=completed.length<2;
}
async function openRun(id){try{renderReport(await api("/api/runs/"+encodeURIComponent(id)));renderHistory()}catch(e){note(e.message,true)}}
async function refresh(){if(refreshing)return;refreshing=true;try{runList=(await api("/api/runs")).runs;if(selectedId){const item=await api("/api/runs/"+encodeURIComponent(selectedId));renderReport(item)}else if(runList.length)renderReport(await api("/api/runs/"+encodeURIComponent(runList[0].id)));renderHistory()}catch(e){note(e.message,true)}finally{refreshing=false}}
$("run-form").addEventListener("submit",async e=>{e.preventDefault();$("run-button").disabled=true;note("Queuing evaluation…");try{
 const preset=$("preset").value,data={name:$("run-name").value,mode:["reference","regression","custom"].includes(preset)?"supplied":preset,policy:{min_pass_rate:Number($("min-rate").value)/100,min_category_rate:Number($("min-cat").value)/100,max_regressions:Number($("max-reg").value)}};
 if(["reference","regression"].includes(preset))data.preset=preset;if(preset==="custom"){data.cases=JSON.parse($("suite-json").value||"[]");data.supplied=JSON.parse($("output-json").value||"{}")}
 const r=await api("/api/runs",data);selectedId=r.id;note("Evaluation queued. Progress updates automatically.");await refresh()
 }catch(e){note(e.message,true)}finally{$("run-button").disabled=false}});
$("preset").addEventListener("change",()=>{$("custom-fields").hidden=$("preset").value!=="custom";$("run-name").value=$("preset").value+"-v2"});
$("compare-button").onclick=async()=>{try{const a=$("baseline").value,b=$("candidate").value;if(a===b)throw Error("Choose two different runs.");const r=await api("/api/compare?"+new URLSearchParams({baseline:a,candidate:b}));const box=el("div",null,"result-box"),head=el("div",null,"horizontal");head.append(el("strong","Quality change"),badge(r.gate.status,r.gate.status==="PASS"?"pass":"fail"));box.append(head,el("p",signed(r.pass_rate_delta),"delta"),el("p",r.regressed_cases.length+" regressed · "+r.improved_cases.length+" improved · "+r.unchanged_cases+" unchanged"),el("p","Regressions: "+(r.regressed_cases.join(", ")||"none")),el("p","Improved: "+(r.improved_cases.join(", ")||"none")),el("p","Paired exact p-value: "+r.paired_exact_p_value.toFixed(4)+" (exploratory)"));const reasons=el("div");showReasons(reasons,r.gate.reasons);box.append(reasons);$("comparison-result").replaceChildren(box)}catch(e){note(e.message,true)}};
$("filter").onchange=renderCases;$("refresh").onclick=refresh;$("connect").onclick=refresh;
async function download(format){try{const r=await raw("/api/runs/"+encodeURIComponent(selectedId)+"/"+format);const url=URL.createObjectURL(await r.blob());const a=el("a");a.href=url;a.download="eval-"+selectedId+"."+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){note(e.message,true)}}
$("csv").onclick=()=>download("csv");$("json").onclick=()=>download("json");
$("dataset-button").onclick=async()=>{const target=$("dataset-list");if(!target.hidden){target.hidden=true;return}try{const data=await api("/api/cases");target.replaceChildren(el("p","Suite fingerprint: "+data.suite_signature.slice(0,20)+"…","muted"));for(const c of data.cases){const d=el("details",null,"case");d.append(el("summary",c.id+" · "+c.category),el("pre",JSON.stringify(c,null,2)));target.append(d)}target.hidden=false}catch(e){note(e.message,true)}};
(async()=>{try{const h=await api("/api/health");requireToken=h.token_required;$("token-container").hidden=!requireToken;if(requireToken)note("Enter the workspace bearer token.");else await refresh()}catch(e){note(e.message,true)}})();
setInterval(()=>{if(runList.some(r=>["queued","running"].includes(r.status)))refresh()},1500);
