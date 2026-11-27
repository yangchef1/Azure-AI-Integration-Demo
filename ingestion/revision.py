"""K: switch only the signed-off DG-LBL-01 revision, with both agents paused."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.core import MatchConditions
from azure.storage.blob import BlobServiceClient, ContentSettings

from baseline import ROOT, batch, check_or_upload, deployment
from search_pipeline import IDX, IXR, SIMPLE, Search, audit, scan, wait_for_run


def transition(old, new):
    if (old,new) not in (("C","D"),("D","C")):
        raise ValueError("Expected exactly one C/D revision transition")
    before,after=batch(old),batch(new)
    src=next((r,p) for r,p in before if r["id"]=="D01"+old)
    dst=next((r,p) for r,p in after if r["id"]=="D01"+new)
    keep=lambda items:{(r["id"],r["input_sha256"]) for r,_ in items if r["doc_key"]!="DG-LBL-01"}
    if keep(before)!=keep(after) or len(keep(before))!=6 or src[1].name==dst[1].name:
        raise ValueError("More than one document would change")
    return before,after,src,dst


def checked_keys(rows, row, filename):
    result=[]
    for chunk in rows:
        if chunk["doc_id"]!=row["id"]:
            if chunk["source_name"]==filename:
                raise ValueError("Conflicting document identity; do not remove any chunk")
            continue
        if (chunk["revision"],chunk["source_name"],chunk["input_hash"])!=(row["revision"],filename,row["input_sha256"]):
            raise ValueError("Unverified obsolete chunk; stop and inspect")
        result.append(chunk["chunk_id"])
    if len(result)!=len(set(result)) or any(not k for k in result):
        raise ValueError("Invalid chunk key set")
    return result


def execute(old,new,traces,confirmation):
    before,after,(src,src_path),(dst,dst_path)=transition(old,new)
    if confirmation!=f"replace-D01{old}-with-D01{new}":
        raise ValueError("Exact per-change maintenance confirmation required")
    if new=="D":
        sys.path.insert(0,str(ROOT/"evals"))
        from batch import dataset, records
        seen=records(traces,dataset())
        for slot in ("A","B"):
            for id_ in ("G01","G05","G08","G19","G20","G21"):
                r=seen.get((slot,id_))
                if not r or r.get("review",{}).get("correct") is not True:
                    raise ValueError(f"Missing reviewed baseline proof: {slot}/{id_}")
    cfg,storage,cred=deployment()
    with AIProjectClient(endpoint=cfg["DEMO_PROJECT_ENDPOINT"],credential=cred,allow_preview=True) as project:
        if any(project.agents.get(name).state!="disabled" for name in ("cps-design-a","cps-design-b")):
            raise ValueError("Both real agent endpoints must be disabled for maintenance")
    client=Search(cfg["DEMO_SEARCH_NAME"],cred)
    ixr=client.request("GET",f"indexers/{IXR}")
    status=client.request("GET",f"indexers/{IXR}/status").get("lastResult") or {}
    if ixr.get("schedule") or status.get("status")=="inProgress":
        raise ValueError("Expected an on-demand idle Layout indexer; no change made")
    managed=client.request("GET",f"knowledgesources/{SIMPLE}")
    store=BlobServiceClient(storage["primaryEndpoints"]["blob"],credential=cred,retry_total=0)
    bucket=store.get_container_client("active-layout")
    all_blobs={b.name:b for b in bucket.list_blobs(include=["metadata"])}
    allowed={p.name:r for r,p in before+after if r["route"]=="layout"}
    if set(all_blobs)-set(allowed) or not (set(allowed)-{src_path.name,dst_path.name}).issubset(all_blobs):
        raise ValueError("Unexpected maintenance source membership")
    if not {src_path.name,dst_path.name}.intersection(all_blobs):
        raise ValueError("Neither known revision is present")
    for name,b in all_blobs.items():
        if (b.metadata or {}).get("sha256")!=allowed[name]["input_sha256"]:
            raise ValueError("Source metadata does not match the known fixture")
        blob=bucket.get_blob_client(name)
        content=blob.download_blob(etag=b.etag,match_condition=MatchConditions.IfNotModified).readall()
        if hashlib.sha256(content).hexdigest()!=allowed[name]["input_sha256"]:
            raise ValueError("Source bytes changed; discard this change request")
    # Destination first; an interrupted run can be resumed, and no unverified revision is removed.
    target=bucket.get_blob_client(dst_path.name)
    if dst_path.name not in all_blobs:
        with dst_path.open("rb") as f:
            target.upload_blob(f,overwrite=False,metadata={"sha256":dst["input_sha256"],"doc_id":dst["id"],"revision":new},
                               content_settings=ContentSettings(content_type="application/pdf"))
    if hashlib.sha256(target.download_blob().readall()).hexdigest()!=dst["input_sha256"]:
        raise ValueError("Destination read-back failed; original revision retained")
    if src_path.name in all_blobs:
        bucket.get_blob_client(src_path.name).delete_blob(etag=all_blobs[src_path.name].etag,match_condition=MatchConditions.IfNotModified)
    check_or_upload("verify-uploaded",after,storage,cred)
    client.request("POST",f"indexers/{IXR}/run")
    wait_for_run(client,IXR,previous_start=status.get("startTime"))
    rows=scan(client,IDX,["chunk_id","doc_id","revision","source_name","input_hash"])
    if not any(r["doc_id"]==dst["id"] and r["input_hash"]==dst["input_sha256"] for r in rows):
        raise ValueError("New revision not indexed; leave agents paused")
    keys=checked_keys(rows,src,src_path.name)
    if keys:
        result=client.request("POST",f"indexes/{IDX}/docs/index",
                              {"value":[{"@search.action":"delete","chunk_id":k} for k in keys]})
        if {v.get("key") for v in result["value"] if v.get("status") is True}!=set(keys):
            raise RuntimeError("Obsolete-chunk removal incomplete; keep agents paused")
    print(json.dumps({"phase":new,"removed_keys":len(keys),"verified_chunks":audit(client,managed,after,write_citations=True)},ensure_ascii=False))
    print("Review source/citation evidence before manually re-enabling the two endpoints.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["inspect","apply"])
    p.add_argument("--to",choices=["C","D"],default="D")
    p.add_argument("--confirm",default="")
    p.add_argument("--baseline-traces",type=Path,nargs="*",default=[])
    a=p.parse_args()
    old="C" if a.to=="D" else "D"
    if a.mode=="inspect":
        _,_,src,dst=transition(old,a.to)
        print(f"LOCAL ONLY: {src[1].name} -> {dst[1].name}; six unchanged, seven active. No Azure request made.")
    else:
        execute(old,a.to,a.baseline_traces,a.confirm)
