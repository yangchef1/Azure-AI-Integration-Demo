"""E: materialize Search definitions, or use them only after both source containers pass read-back."""
import argparse
import json
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

from baseline import ROOT, batch, check_or_upload, deployment

API = "2026-10-01"
IDX, SRC, SKILL, IXR = "cps-layout-v1", "cps-layout-blob", "cps-layout-skill", "cps-layout-indexer"
SIMPLE, LAYOUT, KB = "cps-simple", "cps-layout", "cps-design-kb"


def definitions(storage_id, foundry):
    conn = "ResourceId=" + storage_id + ";"
    endpoint = f"https://{foundry}.services.ai.azure.com"
    fields = [
        {"name":"chunk_id","type":"Edm.String","key":True,"searchable":True,"analyzer":"keyword"},
        {"name":"parent_id","type":"Edm.String","filterable":True},
        *[{"name":name,"type":"Edm.String","retrievable":True,"filterable":True}
          for name in ("doc_id","revision","source_uri","input_hash","clause","sheet","cells")],
        {"name":"source_name","type":"Edm.String","searchable":True,"retrievable":True},
        {"name":"page_print","type":"Edm.Int32","filterable":True,"retrievable":True},
        *[{"name":name,"type":"Edm.String","searchable":True,"retrievable":True,"analyzer":"ko.microsoft"}
          for name in ("content","cell_evidence")],
    ]
    mappings = {"content":"/document/text_sections/*/content","page_print":"/document/text_sections/*/locationMetadata/pageNumber",
                "doc_id":"/document/doc_id","revision":"/document/revision","source_uri":"/document/metadata_storage_path",
                "input_hash":"/document/sha256","source_name":"/document/metadata_storage_name"}
    return {
        "datasources": {"name":SRC,"type":"azureblob","credentials":{"connectionString":conn},"container":{"name":"active-layout"}},
        "indexes": {"name":IDX,"fields":fields,"semantic":{"defaultConfiguration":"cps-semantic","configurations":[
            {"name":"cps-semantic","prioritizedFields":{"titleField":{"fieldName":"source_name"},
             "prioritizedContentFields":[{"fieldName":"content"},{"fieldName":"cell_evidence"}]}}]}},
        "skillsets": {"name":SKILL,
            "cognitiveServices":{"@odata.type":"#Microsoft.Azure.Search.AIServicesByIdentity","subdomainUrl":endpoint},
            "skills":[{"@odata.type":"#Microsoft.Skills.Util.DocumentIntelligenceLayoutSkill","name":"layout","context":"/document",
                       "outputMode":"oneToMany","outputFormat":"text","extractionOptions":["locationMetadata"],
                       "inputs":[{"name":"file_data","source":"/document/file_data"}],
                       "outputs":[{"name":"text_sections","targetName":"text_sections"}]}],
            "indexProjections":{"selectors":[{"targetIndexName":IDX,"parentKeyFieldName":"parent_id","sourceContext":"/document/text_sections/*",
                "mappings":[{"name":k,"source":v} for k,v in mappings.items()]}],
                "parameters":{"projectionMode":"skipIndexingParentDocuments"}}},
        "indexers":{"name":IXR,"dataSourceName":SRC,"targetIndexName":IDX,"skillsetName":SKILL,
                    "parameters":{"maxFailedItems":0,"maxFailedItemsPerBatch":0,
                                  "configuration":{"allowSkillsetToReadFileData":True,"dataToExtract":"contentAndMetadata","indexedFileNameExtensions":".pdf"}}},
        "blob-ks":{"name":SIMPLE,"kind":"azureBlob","description":"현행 보관 지침, 양식과 도면 개정 읽기",
                   "azureBlobParameters":{"connectionString":conn,"containerName":"active-simple","isADLSGen2":False,"ingestionParameters":{
                       "contentExtractionMode":"minimal","disableImageVerbalization":True,"embeddingModel":{"kind":"azureOpenAI",
                       "azureOpenAIParameters":{"resourceUri":f"https://{foundry}.openai.azure.com","deploymentId":"design-embedding","modelName":"text-embedding-3-large"}}}}},
        "index-ks":{"name":LAYOUT,"kind":"searchIndex","description":"한국어 기준서, OCR 규격 및 체크리스트: 인쇄 쪽과 조항 포함",
                    "searchIndexParameters":{"searchIndexName":IDX,"semanticConfigurationName":"cps-semantic",
                    "sourceDataFields":[{"name":f} for f in ("chunk_id","doc_id","revision","clause","page_print","source_name","source_uri","content","sheet","cells","cell_evidence")]}},
        "knowledgebases":{"name":KB,"knowledgeSources":[{"name":SIMPLE},{"name":LAYOUT}],
                          "retrievalReasoningEffort":{"kind":"minimal"},"outputMode":"extractiveData"}}


class Search:
    def __init__(self,name,credential):
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,58}[a-z0-9]",name):
            raise ValueError("Invalid Search name")
        self.base, self.cred = f"https://{name}.search.windows.net/",credential

    def request(self,method,path,body=None,*,missing=False,create_only=False):
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+",path) or ".." in path:
            raise ValueError("Invalid Search relative path")
        h={"Authorization":"Bearer "+self.cred.get_token("https://search.azure.com/.default").token}
        if create_only:
            h["If-None-Match"]="*"
        r=requests.request(method,self.base+path,params={"api-version":API},headers=h,json=body,timeout=(8,60),
                           allow_redirects=False)
        if r.status_code==404 and missing:
            return None
        if not 200<=r.status_code<300:
            raise RuntimeError(f"Search {method} {path}: HTTP {r.status_code}; no fallback credentials.")
        return r.json() if r.content else {}

    def create(self,kind,body):
        self.request("PUT",f"{kind}/{body['name']}",body,create_only=True)


def wait_for_run(client,name,timeout=600,previous_start=None):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        state=client.request("GET",f"indexers/{name}/status")
        run=state.get("lastResult") or {}
        if previous_start and run.get("startTime")==previous_start:
            time.sleep(6)
            continue
        if run.get("status")=="success" and not run.get("itemsFailed") and not run.get("errors"):
            return
        if run.get("status") in ("transientFailure","persistentFailure","reset") or run.get("errors"):
            raise RuntimeError(f"{name}: {run.get('status')}, {run.get('itemsFailed','?')} failures; inspect Indexer execution history")
        time.sleep(6)
    raise TimeoutError(f"{name}: no verified successful indexing run")


def scan(client,index,columns):
    docs=[]
    while len(docs)<500:
        page=client.request("POST",f"indexes/{index}/docs/search",{"search":"*","select":",".join(columns),"top":100,"skip":len(docs)})
        rows=page["value"]
        docs.extend(rows)
        if len(rows)<100:
            return docs
    raise RuntimeError("Unexpected demo index size; refusing a truncated audit")


def annotate(chunks,manifest,cell_map):
    sources={r["id"]:r for r,_ in manifest if r["route"]=="layout"}
    seen=set()
    page_text={}
    patches=[]
    for chunk in chunks:
        r=sources.get(chunk.get("doc_id"))
        page=chunk.get("page_print")
        if not r or chunk.get("input_hash")!=r["input_sha256"] or chunk.get("revision")!=r["revision"] or type(page) is not int or page not in range(1,r["pages"]+1):
            raise ValueError("Layout source hash/rev/page missing or stale; cannot issue citations")
        uri=urlparse(chunk.get("source_uri") or "")
        if (chunk.get("source_name")!=Path(r["input"]).name or not (chunk.get("content") or "").strip()
            or uri.scheme!="https" or not (uri.hostname or "").endswith(".blob.core.windows.net")
            or uri.query or uri.fragment or unquote(uri.path)!="/active-layout/"+Path(r["input"]).name):
            raise ValueError("Layout source name or text missing")
        patch={"@search.action":"merge","chunk_id":chunk["chunk_id"],"clause":r["page_map"][page-1]["clause"]}
        if r["id"]=="D03":
            patch["sheet"]={1:"안내",2:"출고점검",3:"보관예시"}[page]
            rows=[]
            line=re.sub(r"\s+","",unicodedata.normalize("NFKC",chunk["content"]))
            groups=re.split(r"("+"|".join(re.escape(row["id"]) for row in cell_map)+r")",line)
            segments=dict(zip(groups[1::2],groups[2::2]))
            for row in cell_map:
                if row["page"]==page and row["id"] in segments:
                    value=segments[row["id"]]
                    if re.sub(r"\s+","",row["item"]) not in value or row["requirement"] not in value:
                        raise ValueError("Printed cell does not agree with the source workbook; manual check required")
                    rows.append(row)
            patch["cells"]=", ".join(row["cells"] for row in rows)
            patch["cell_evidence"]="; ".join(f"{row['id']} {row['item']} {row['requirement']} ({row['sheet']}!{row['cells']})" for row in rows)
        patches.append(patch)
        seen.add((r["id"],page))
        page_text.setdefault((r["id"],page),[]).append(chunk["content"])
    expected={(r["id"],p) for r in sources.values() for p in range(1,r["pages"]+1)}
    if seen!=expected:
        raise ValueError(f"Missing physical pages: {sorted(expected-seen)}")
    def normalized(key):
        return unicodedata.normalize("NFKC"," ".join(page_text[key]))
    design_id=next(fid for fid in ("D01C","D01D") if fid in sources)
    margin="6" if design_id=="D01C" else "8"
    if (not re.search(r"(?:≥|>=)\s*"+margin+r"\s*mm|(?<![\d.])"+margin+r"\s*mm\s*이상",normalized((design_id,3)))
            or not re.search(r"(?<![\d.])42(?:\.0)?\s*±\s*0\.5\s*mm",normalized(("D02",2)))
            or not re.search(r"(?<![\d.])0\.1\s*mm",normalized(("D02",3)))
            or not re.search(r"(?<![A-Z0-9])T7(?![A-Z0-9])",normalized(("D04",2)))):
        raise ValueError("Critical print-table/OCR value missing from its physical page; review extraction before publication")
    text=" ".join(p.get("cell_evidence","") for p in patches)
    if not all(row["id"] in text for row in cell_map):
        raise ValueError("Original spreadsheet rows not matched to extracted page; no guessed row associations")
    return patches


def audit(client,managed,items,*,write_citations=False):
    # Use the actual generated names, not the portal naming convention.
    auto=managed["azureBlobParameters"]["createdResources"]
    for name in (IXR,auto["indexer"]):
        wait_for_run(client,name)
    schema=client.request("GET","indexes/"+auto["index"])
    possible={"metadata_storage_name","metadata_storage_path","source_uri","sourceurl","url","title","sourcename","docname","docurl","filename"}
    cols=[f["name"] for f in schema["fields"] if f.get("retrievable",True) and f["name"].lower() in possible]
    if not cols:
        raise ValueError("Generated simple index has no identifiable retrievable filename field; inspect Indexes")
    simple={path.name:r["id"] for r,path in items if r["route"]=="simple"}
    counts=Counter()
    for chunk in scan(client,auto["index"],cols):
        names={unquote(urlparse(str(chunk.get(k) or "")).path).rsplit("/",1)[-1] for k in cols}
        hits=set(simple).intersection(names)
        if len(hits)!=1:
            raise ValueError("Cannot prove the simple chunk's source; refuse an unattributed count")
        counts[simple[hits.pop()]]+=1
    layout=scan(client,IDX,["chunk_id","doc_id","revision","source_name","input_hash","page_print","content","clause","sheet","cells","cell_evidence"])
    cell_map=json.loads((ROOT/"data"/"manifests"/"checklist-rows.json").read_text(encoding="utf-8"))
    patches=annotate(layout,items,cell_map)
    by_key={x["chunk_id"]:x for x in layout}
    dirty=[p for p in patches if any(by_key[p["chunk_id"]].get(k)!=v for k,v in p.items() if k not in ("@search.action","chunk_id"))]
    if dirty and write_citations:
        result=client.request("POST",f"indexes/{IDX}/docs/index",{"value":dirty})
        if len(result["value"])!=len(dirty) or not all(x["status"] for x in result["value"]):
            raise RuntimeError("Citation merge was incomplete")
        for _ in range(10):
            current={r["chunk_id"]:r for r in scan(client,IDX,["chunk_id","clause","sheet","cells","cell_evidence"])}
            if all(all(current.get(p["chunk_id"],{}).get(k)==v for k,v in p.items()
                       if k not in {"@search.action","chunk_id"}) for p in dirty):
                return audit(client,managed,items)
            time.sleep(2)
        raise TimeoutError("Merged citation fields not visible; do not publish")
    if dirty:
        raise RuntimeError("Citation metadata not yet verified; index not ready for publication")
    counts.update(r["doc_id"] for r in layout)
    if set(counts)!={r["id"] for r,_ in items}:
        raise RuntimeError(f"Not every source has an indexed chunk: {dict(counts)}")
    return dict(sorted(counts.items()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["render","configure","audit","publish"])
    p.add_argument("--create-blob-source",action="store_true",help="SDK-equivalent path only if the portal source has not been created.")
    args=p.parse_args()
    items=batch()
    if args.action=="render":
        print(json.dumps(definitions("/subscriptions/{subscription}/resourceGroups/rg-cpsrag-demo/providers/Microsoft.Storage/storageAccounts/{storage}","{account}"),
                         ensure_ascii=False,indent=2))
        return
    cfg,storage,credential=deployment()
    check_or_upload("verify-uploaded",items,storage,credential)
    foundry=urlparse(cfg["DEMO_PROJECT_ENDPOINT"]).hostname.split(".")[0]
    client=Search(cfg["DEMO_SEARCH_NAME"],credential)
    defs=definitions(storage["id"],foundry)
    managed=client.request("GET",f"knowledgesources/{SIMPLE}",missing=True)
    if managed is None:
        if not (args.action=="configure" and args.create_blob_source):
            raise ValueError(f"Create portal Blob knowledge source {SIMPLE} with minimal extraction, or explicitly select the code equivalent")
        client.create("knowledgesources",defs["blob-ks"])
        managed=client.request("GET",f"knowledgesources/{SIMPLE}")
    bp=managed.get("azureBlobParameters",{})
    if managed.get("kind")!="azureBlob" or bp.get("containerName")!="active-simple" or bp.get("ingestionParameters",{}).get("contentExtractionMode","minimal")!="minimal":
        raise ValueError("Unexpected existing Blob knowledge source")
    if args.action=="configure":
        for kind in ("datasources","indexes","skillsets","indexers"):
            client.create(kind,defs[kind])
        return
    counts=audit(client,managed,items,write_citations=args.action=="publish")
    print(json.dumps({"verified_chunk_counts":counts},ensure_ascii=False))
    if args.action=="publish":
        client.create("knowledgesources",defs["index-ks"])
        client.create("knowledgebases",defs["knowledgebases"])


if __name__=="__main__":
    main()
