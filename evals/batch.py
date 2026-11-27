"""Validate the corpus, capture read-only replies, and grade replayed A/B traces. Never approve a tool."""
import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"notebooks"), str(ROOT/"ingestion")]
from baseline import batch, check_or_upload, deployment
from search_pipeline import Search, SIMPLE, KB, LAYOUT, audit
from legacy_client import AGENTS, LegacySession, citations

FOLDER=ROOT/".azure"/"eval-runs"
READ_NAMES={"knowledge_base_retrieve","getDrawingRevisions","getBom","getMaterial","getAlternates","getEcr"}


def jsonl(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]


def dataset():
    gold=jsonl(Path(__file__).with_name("golden.jsonl"))
    ids=[r["id"] for r in gold]
    if ids!=[f"G{i:02d}" for i in range(1,26)] or [r["id"] for r in gold if r.get("abstain")]!=ids[-3:]:
        raise ValueError("Invalid golden IDs or abstention coverage")
    if [r["id"] for r in gold if r["phase"]=="human-trace"]!=["G20","G21"] or [r["id"] for r in gold if r["phase"]=="D"]!=["G22"]:
        raise ValueError("Unsafe case/phase assignment")
    manifest={r["id"]:r for r in json.loads((ROOT/"data"/"manifests"/"documents.json").read_text(encoding="utf-8"))}
    for r in gold:
        if not r["query"].strip() or not r["expected"].strip() or r["phase"] not in {"C","D","human-trace"}:
            raise ValueError("Empty test case or invalid phase")
        if r["phase"]!="human-trace" and set(r["tools"])-READ_NAMES:
            raise ValueError("Live batch contains a write")
        for ref in r["evidence"]:
            if not re.match(r"^D\d",ref):
                continue
            m=re.fullmatch(r"(D\d+[CD]?) (§[\d.L]+).*?p\.(\d+)(?: .*)?",ref)
            if not m:
                raise ValueError(f"Malformed source citation in {r['id']}")
            doc,clause,page=m.groups()
            actual=manifest[doc]["page_map"][int(page)-1]
            if actual["page"]!=int(page) or not actual["clause"].startswith(clause):
                raise ValueError(f"Unverified golden reference: {ref}")
        if r.get("abstain") and r["evidence"]:
            raise ValueError("Abstention case has a fabricated source")
    return gold


def tool_trace(response):
    events=[]
    for item in response.output:
        if item.type not in {"mcp_call","mcp_approval_request","function_call"}:
            continue
        name=getattr(item,"name",None)
        if not isinstance(name,str):
            continue
        events.append({"type":item.type,"name":name,"status":getattr(item,"status",None)})
    return events


def ready(phase):
    cfg,storage,cred=deployment()
    refs=batch(phase)
    check_or_upload("verify-uploaded",refs,storage,cred)
    search=Search(cfg["DEMO_SEARCH_NAME"],cred)
    audit(search,search.request("GET","knowledgesources/"+SIMPLE),refs)
    kb=search.request("GET","knowledgebases/"+KB)
    if {x["name"] for x in kb["knowledgeSources"]}!={LAYOUT,SIMPLE}:
        raise ValueError("Shared KB not ready")
    return cfg,cred


def capture(slot,phase,version):
    # Human-trace cases are absent from the dispatch set by construction.
    cases=[r for r in dataset() if r["phase"]==phase]
    ready(phase)
    FOLDER.mkdir(parents=True,exist_ok=True)
    path=FOLDER/f"{slot}-{phase}-{uuid4().hex[:12]}.jsonl"
    with path.open("x",encoding="utf-8") as f:
        for case in cases:
            session=LegacySession(slot)
            try:
                check_route(session.project.agents.get(AGENTS[slot]),version)
                start=monotonic()
                response=session.ask(case["query"])
                events=tool_trace(response)
                if session.pending or any("createEcr" in e["name"] for e in events):
                    raise ValueError("Unexpected write or approval in read-only evaluation; stop, do not resume.")
                if response.status!="completed" or not response.output_text:
                    raise ValueError("No completed answer; do not count a successful run")
                usage=getattr(response,"usage",None)
                row={"id":case["id"],"agent":slot,"phase":phase,"version_checked":version,
                     "origin":"live-agent","response_id":response.id,"query":case["query"],"response":response.output_text,
                     "tool_events":events,"citations":citations(response),"elapsed_s":round(monotonic()-start,3),
                     "input_tokens":getattr(usage,"input_tokens",None),"output_tokens":getattr(usage,"output_tokens",None),
                     "observed_at":datetime.now(timezone.utc).isoformat()}
                check_route(session.project.agents.get(AGENTS[slot]),version)
                f.write(json.dumps(row,ensure_ascii=False)+"\n");f.flush()
            finally:
                session.close()
    return path


def check_route(agent, version):
    selector=getattr(agent.agent_endpoint,"version_selector",None)
    rules=getattr(selector,"version_selection_rules",[]) or []
    live=[r for r in rules if getattr(r,"traffic_percentage",0)>0]
    if len(live)!=1 or live[0].traffic_percentage!=100 or str(live[0].agent_version)!=version:
        raise ValueError("The stable endpoint must route 100% to the selected immutable version")


def records(paths,gold):
    canon={r["id"]:r for r in gold}
    observed={}
    for path in paths:
        for r in jsonl(path):
            g=canon.get(r.get("id"))
            if not g or r.get("agent") not in AGENTS or r.get("phase")!=g["phase"] or r.get("query")!=g["query"]:
                raise ValueError("Unexpected observation identity, snapshot or query")
            expected_origin="human-trace" if g["phase"]=="human-trace" else "live-agent"
            if r.get("origin")!=expected_origin or not r.get("response_id") or not r.get("version_checked") or not isinstance(r.get("response"),str) or not r["response"].strip():
                raise ValueError("Incomplete provenance or synthetic stand-in; not gradable")
            if not isinstance(r.get("tool_events"),list) or not all(isinstance(e,dict) and isinstance(e.get("name"),str) and e.get("type") in {"function_call","mcp_call","mcp_approval_request"} for e in r["tool_events"]):
                raise ValueError("Tool event provenance required")
            if not isinstance(r.get("elapsed_s"),(int,float)) or not math.isfinite(r["elapsed_s"]) or r["elapsed_s"]<0:
                raise ValueError("Measured latency is required")
            if expected_origin=="human-trace":
                e=r.get("human_evidence",{})
                want="rejected" if g["id"]=="G20" else "approved"
                if not e.get("receipt_id") or e.get("decision")!=want or e.get("row_delta")!=(0 if want=="rejected" else 1):
                    raise ValueError("Require a real decision receipt and verified DB delta")
                if want=="approved" and (e.get("registered_id")!="ECR-DEMO-0002" or e.get("readback_id")!=e["registered_id"] or e.get("retry_id")!=e["registered_id"]):
                    raise ValueError("Missing registered-number, readback or idempotency evidence")
                if want=="rejected" and any("createEcr" in t["name"] and t["type"]!="mcp_approval_request" for t in r["tool_events"]):
                    raise ValueError("Unexpected ECR call after denial")
            elif any(e["type"]=="mcp_approval_request" or "createEcr" in e["name"] for e in r["tool_events"]):
                raise ValueError("Live batch must have no write attempts")
            k=(r["agent"],r["id"])
            if k in observed:
                raise ValueError("Duplicate observation; select a single version/run per slot")
            observed[k]=r
    for slot in AGENTS:
        if len({r["version_checked"] for (s,_),r in observed.items() if s==slot})>1:
            raise ValueError("Mixed agent versions")
    return observed


def tool_id(name):
    groups={"iq":["knowledge_base_retrieve"],"erp":["getMaterial","getAlternates"],
            "plm_read":["getDrawingRevisions","getBom","getEcr"],"plm_write":["createEcr"]}
    names={n:op for g,ops in groups.items() for op in ops for n in (op,g+"."+op,g+"_"+op)}
    return names.get(name)


def overview(gold,observed,slot):
    rows=[(g,observed[(slot,g["id"])]) for g in gold if (slot,g["id"]) in observed]
    times=sorted(r["elapsed_s"] for _,r in rows)
    reviewed=[r["review"] for _,r in rows if isinstance(r.get("review"),dict) and isinstance(r["review"].get("correct"),bool)]
    cited=[r["review"]["citations_correct"] for g,r in rows if any(re.match(r"^D\d",s) for s in g["evidence"])
           and isinstance(r.get("review"),dict) and isinstance(r["review"].get("citations_correct"),bool)]
    # Use actual ranked retrieval evidence, never a citation inferred from the final answer.
    hits=[]
    for g,r in rows:
        if "knowledge_base_retrieve" not in g["tools"] or "retrieved_top5" not in r:
            continue
        ranked=r["retrieved_top5"]
        if not isinstance(ranked,list) or len(ranked)>5 or any(not isinstance(x,str) for x in ranked):
            raise ValueError("Expected <=5 ranked document/section/page references from the retrieval trace")
        required={ref for ref in g["evidence"] if re.match(r"^D\d",ref)}
        hits.append(required.issubset(set(ranked)))
    abst=[r["review"]["correct"] for g,r in rows if g.get("abstain") and isinstance(r.get("review"),dict) and isinstance(r["review"].get("correct"),bool)]
    coverage=[set(g["tools"]).issubset({tool_id(e["name"]) for e in r["tool_events"]
              if e["type"]!="mcp_approval_request" and e.get("status") in ("completed","succeeded")}) for g,r in rows if g["tools"]]
    def ratio(values):
        return f"{sum(values)}/{len(values)}" if values else "N/A"
    return {"observed":len(rows),"planned":25,"correct_reviewed":ratio([x["correct"] for x in reviewed]),
            "citations_reviewed":ratio(cited),"retrieval_top5_reviewed":ratio(hits),"abstentions_reviewed":ratio(abst),
            "required_tool_coverage":ratio(coverage),"p50_s":statistics.median(times) if times else None,
            "p95_s":times[math.ceil(.95*len(times))-1] if times else None,
            "missing":[g["id"] for g in gold if (slot,g["id"]) not in observed]}


def submit(slot,gold,observed):
    # No target, responses generation or tool invocation: grade already-recorded answers only.
    ordered=[observed.get((slot,g["id"])) for g in gold]
    if any(r is None for r in ordered):
        raise ValueError("KC batch not submitted: all 25 verified live/reviewed observations are required")
    from azure.ai.projects import AIProjectClient
    cfg,_,cred=deployment()
    entries=[{"query":g["query"],"response":r["response"],"ground_truth":g["expected"]} for g,r in zip(gold,ordered)]
    content="".join(json.dumps(e,ensure_ascii=False)+"\n" for e in entries)
    version=hashlib.sha256(content.encode()).hexdigest()[:16]
    with AIProjectClient(endpoint=cfg["DEMO_PROJECT_ENDPOINT"],credential=cred) as project, tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"responses.jsonl"
        file.write_text(content,encoding="utf-8")
        data=project.datasets.upload_file(name="cps-eval-"+slot.lower(),version=version,file_path=str(file))
        with project.get_openai_client(max_retries=0) as oa:
            schema={"type":"object","properties":{k:{"type":"string"} for k in entries[0]},"required":list(entries[0])}
            criterion={"type":"azure_ai_evaluator","name":"f1","evaluator_name":"builtin.f1_score",
                       "data_mapping":{"response":"{{item.response}}","ground_truth":"{{item.ground_truth}}"}}
            definition=oa.evals.create(name="cps-"+slot+"-replay",data_source_config={"type":"custom","item_schema":schema},
                                       testing_criteria=[criterion])
            result=oa.evals.runs.create(eval_id=definition.id,name="cps-"+version,data_source={"type":"jsonl","source":{"type":"file_id","id":data.id}})
            print(json.dumps({"submitted_not_scored":True,"eval_id":definition.id,"run_id":result.id,"status":result.status}))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["validate","capture","score","submit-kc"])
    p.add_argument("--agent",choices=tuple(AGENTS))
    p.add_argument("--phase",choices=["C","D"],default="C")
    p.add_argument("--version")
    p.add_argument("--traces",type=Path,nargs="*",default=[])
    args=p.parse_args()
    gold=dataset()
    if args.action=="validate":
        print("Validated 25 questions and their physical citations: 22 C reads, 2 human replays, 1 D read, 3 abstentions.")
    elif args.action=="capture":
        if not args.agent or not args.version:
            p.error("capture requires --agent and --version of the routed endpoint")
        print(capture(args.agent,args.phase,args.version))
    else:
        obs=records(args.traces,gold)
        if args.action=="score":
            print(json.dumps({s:overview(gold,obs,s) for s in AGENTS},ensure_ascii=False,indent=2))
        else:
            if not args.agent:
                p.error("submit-kc requires --agent")
            submit(args.agent,gold,obs)


if __name__=="__main__":
    main()
