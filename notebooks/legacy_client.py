"""Legacy portal client. Tokens stay in memory. This module never auto-approves a change."""
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from time import monotonic
from uuid import UUID
from urllib.parse import urlsplit

import requests
from azure.ai.projects import AIProjectClient
from azure.identity import AzureCliCredential, InteractiveBrowserCredential

AGENTS = {"A":"cps-design-a", "B":"cps-design-b"}
CHANGE_FIELDS = {"request_id","drawing_id","rev","line_no","from_id","to_id","evidence_ref","reason"}


def settings():
    cfg=json.loads(subprocess.check_output(["azd","env","get-values","-e","cpsrag","-o","json","--no-prompt"],encoding="utf-8"))
    account=json.loads(subprocess.check_output(["az.cmd","account","show","--only-show-errors","-o","json"],encoding="utf-8"))
    if cfg["AZURE_RESOURCE_GROUP"]!="rg-cpsrag-demo" or cfg["AZURE_SUBSCRIPTION_ID"]!=account["id"]:
        raise ValueError("The active CLI subscription is not the demo environment")
    if datetime.fromisoformat(cfg["DEMO_DELETE_AFTER"]) <= datetime.now(timezone.utc):
        raise ValueError("Demo run window expired")
    endpoint=cfg["DEMO_PROJECT_ENDPOINT"]
    u=urlsplit(endpoint)
    if not re.fullmatch(r"https://ai-cpsrag-[a-z0-9]+\.services\.ai\.azure\.com/api/projects/design",endpoint) or u.query:
        raise ValueError("Unexpected Foundry endpoint")
    if not re.fullmatch(r"apim-cpsrag-[a-z0-9]+",cfg["DEMO_APIM_NAME"]):
        raise ValueError("Unexpected APIM endpoint")
    return cfg,account["tenantId"]


def normalize_change(arguments):
    body=json.loads(arguments) if isinstance(arguments,str) else arguments
    if isinstance(body,dict) and set(body) in ({"body"},{"change"},{"requestBody"}):
        body=body[next(iter(body))]
    if not isinstance(body,dict) or set(body)!=CHANGE_FIELDS:
        raise ValueError("Unexpected ECR argument schema; do not approve")
    change=dict(body)
    change["request_id"]=str(UUID(change["request_id"]))
    for k,pattern in (("drawing_id",r"DR-[0-9]{3}"),("rev",r"[A-Z]"),("from_id",r"MAT-[0-9]{3}"),("to_id",r"MAT-[0-9]{3}")):
        if not isinstance(change[k],str) or not re.fullmatch(pattern,change[k]):
            raise ValueError("Invalid ECR field: "+k)
    if type(change["line_no"]) is not int or not 1<=change["line_no"]<=9999:
        raise ValueError("Invalid BOM line")
    for k,lowest in (("reason",1),("evidence_ref",5)):
        t=change[k]
        if not isinstance(t,str) or t!=t.strip() or not lowest<=len(t)<=300 or not t.isprintable():
            raise ValueError("Unreviewable multiline/control characters or invalid ECR text")
    return change


def body_hash(body):
    return hashlib.sha256(json.dumps(body,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


class LegacySession:
    def __init__(self,slot):
        if slot not in AGENTS:
            raise ValueError("Select only A or B")
        self.slot=slot
        self.cfg,self.tenant=settings()
        self.credential=AzureCliCredential(tenant_id=self.tenant)
        self.project=AIProjectClient(endpoint=self.cfg["DEMO_PROJECT_ENDPOINT"],credential=self.credential,allow_preview=True)
        self.client=self.project.get_openai_client(agent_name=AGENTS[slot],timeout=90,max_retries=0)
        self.conversation=self.client.conversations.create().id
        self.pending=None
        self.last_decision=None

    def ask(self,prompt):
        if self.pending:
            raise ValueError("Finish or discard the pending interaction before asking a new question")
        result=self.client.responses.create(conversation=self.conversation,input=prompt,store=True)
        self._capture(result)
        return result

    def _capture(self,result):
        pending=[i for i in result.output if i.type=="mcp_approval_request"]
        if not pending:
            return
        if len(pending)!=1 or pending[0].name not in {"plm_write.createEcr","plm_write_createEcr"}:
            raise ValueError("Unrecognized or multiple pending tools: request not resumed")
        change=normalize_change(pending[0].arguments)
        self.pending=(pending[0].id, change, body_hash(change), monotonic()+300)

    def review(self):
        if not self.pending:
            raise ValueError("No pending ECR for this user/session")
        approval_id,change,digest,expires=self.pending
        if monotonic()>=expires or digest!=body_hash(change):
            raise ValueError("Proposal expired or changed. Start a new request.")
        print("검토 대상:",self.slot, json.dumps(change,ensure_ascii=False,indent=2))
        exact="승인 "+change["request_id"]
        answer=input("등록하려면 '"+exact+"' 입력. 그 외 입력은 거절: ")
        approved=answer==exact
        if monotonic()>=expires or digest!=body_hash(change):
            raise ValueError("Proposal expired or changed during human review.")
        if approved and not self.cfg.get("DEMO_REVIEW_CLIENT_ID"):
            raise ValueError("Dedicated delegated reviewer client is not configured; no write or continuation")
        if self.cfg.get("DEMO_REVIEW_CLIENT_ID"):
            with InteractiveBrowserCredential(tenant_id=self.tenant,client_id=str(UUID(self.cfg["DEMO_REVIEW_CLIENT_ID"]))) as reviewer:
                api_id=str(UUID(self.cfg["DEMO_API_APP_ID"]))
                token=reviewer.get_token(f"api://{api_id}/Ecr.Review").token
                url=f"https://{self.cfg['DEMO_APIM_NAME']}.azure-api.net/review/decisions/{change['request_id']}"
                if monotonic()>=expires:
                    raise ValueError("Review expired before the delegated decision")
                receipt=requests.post(url,json={"change":change,"agent":self.slot,"approved":approved},
                            headers={"Authorization":"Bearer "+token},timeout=(8,25),allow_redirects=False)
            if receipt.status_code!=200:
                raise RuntimeError(f"Independent review service returned {receipt.status_code}; do not resume")
            r=receipt.json()
            if (r.get("payload_hash"),r.get("request_id"),r.get("decision"))!=(digest,change["request_id"],"approved" if approved else "rejected"):
                raise ValueError("Receipt mismatch; do not resume")
            self.last_decision={"request_id":r["request_id"],"decision":r["decision"],"approval_request_id":approval_id}
        self.pending=None  # no blind replay when delivery of a continuation is uncertain
        result=self.client.responses.create(conversation=self.conversation,store=True,input=[
            {"type":"mcp_approval_response","approval_request_id":approval_id,"approve":approved}])
        self._capture(result)
        return result

    def close(self):
        self.pending=None
        self.client.close()
        self.project.close()


def summary(result):
    tools=[{"type":item.type,"name":item.name,"status":getattr(item,"status",None)}
           for item in result.output if item.type in {"mcp_call","function_call","mcp_approval_request"}]
    return {"status":result.status,"response_id":result.id,"answer":result.output_text,"tool_events":tools,
            "citations":citations(result),
            "pending":any(item.type=="mcp_approval_request" for item in result.output)}


def citations(result):
    """Keep reference labels, not signed URLs, secrets or authorization headers."""
    found=[]
    for item in result.output:
        if item.type!="message":
            continue
        for part in getattr(item,"content",[]):
            for annotation in getattr(part,"annotations",[]) or []:
                entry={"type":getattr(annotation,"type","unknown")}
                for attr in ("filename","title","page","index"):
                    val=getattr(annotation,attr,None)
                    if isinstance(val,int) or (isinstance(val,str) and len(val)<=240 and "://" not in val and val.isprintable()):
                        entry[attr]=val
                found.append(entry)
    return found
