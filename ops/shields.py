"""K (model configuration only). Retain the live baseline protections and add document-input blocking."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ingestion"))
from baseline import deployment

BASE="Microsoft.DefaultV2"
CUSTOM="cps-design-shields"
EXTRA=("Indirect Attack","Prompt")


def filters(policy):
    settings=policy["properties"]
    if str(settings.get("mode","")).lower()!="blocking":
        raise ValueError("Only a blocking policy is eligible")
    if any(settings.get(k) for k in ("customBlocklists","promptBlocklists","completionBlocklists")):
        raise ValueError("Existing blocklists require individual review")
    result={}
    for f in settings["contentFilters"]:
        if not set(f).issubset({"name","source","action","enabled","blocking","severityThreshold"}) or str(f.get("action","NONE")).upper()!="NONE":
            raise ValueError("Unrecognized protection/action; do not omit it when cloning")
        key=f["name"],f["source"]
        if key in result or type(f.get("enabled")) is not bool or type(f.get("blocking")) is not bool:
            raise ValueError("Missing or duplicate filter settings")
        result[key]={k:v for k,v in f.items() if k!="action" and v is not None}
    return result


def check_clone(original,new):
    before=filters(original)
    after=filters(new)
    expected={**before,EXTRA:{"name":EXTRA[0],"source":EXTRA[1],"enabled":True,"blocking":True}}
    if after!=expected or new["properties"].get("basePolicyName")!=BASE:
        raise ValueError("The new policy does not preserve all base protections; not binding")
    return len(before),len(after)


def deploy(cfg,template,name,params,resource,allowed):
    with tempfile.TemporaryDirectory() as folder:
        param_file=Path(folder)/"guard.parameters.json"
        param_file.write_text(json.dumps({"$schema":"https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
            "contentVersion":"1.0.0.0","parameters":{k:{"value":v} for k,v in params.items()}}),encoding="utf-8")
        common=["-g",cfg["AZURE_RESOURCE_GROUP"],"--subscription",cfg["AZURE_SUBSCRIPTION_ID"],"-n",name,
                "--template-file",str(Path(__file__).with_name(template)),"--parameters","@"+str(param_file),"--only-show-errors","-o","json"]
        def group(action,flags):
            proc=subprocess.run(["az.cmd","deployment","group",action,*common,*flags],cwd=ROOT,
                                capture_output=True,timeout=330,env={**os.environ,"AZURE_CORE_COLLECT_TELEMETRY":"no"})
            if proc.returncode:
                raise RuntimeError(f"ARM {action} failed for {name} (exit {proc.returncode}); inspect deployment history")
            return json.loads(proc.stdout)
        preview=group("what-if",["--no-pretty-print"])
        changes=[x for x in preview.get("changes",[]) if x["changeType"] not in ("Ignore","NoChange")]
        if preview.get("status")!="Succeeded" or len(changes)!=1 or (changes[0]["changeType"],changes[0]["resourceId"].lower())!=(allowed,resource.lower()):
            raise ValueError("What-if was not limited to the expected demo resource")
        if allowed=="Modify":
            deltas=changes[0].get("delta") or []
            if not deltas or any(x["path"].lower()!="properties.raipolicyname" or x.get("after")!=CUSTOM for x in deltas):
                raise ValueError("Unexpected deployment property change; leave model unmodified")
        result=group("create",[])
        if result["properties"]["provisioningState"]!="Succeeded":
            raise RuntimeError("Guardrail deployment did not succeed")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["inspect","create","bind"])
    action=parser.parse_args().action
    cfg,storage,cred=deployment()
    account=urlparse(cfg["DEMO_PROJECT_ENDPOINT"]).hostname.split(".")[0]
    rgid=storage["id"].split("/providers/")[0]
    rid=rgid+"/providers/Microsoft.CognitiveServices/accounts/"+account
    subid=rgid.split("/resourceGroups/")[0]
    def read(path):
        r=requests.get("https://management.azure.com"+path,params={"api-version":"2025-06-01"},
            headers={"Authorization":"Bearer "+cred.get_token("https://management.azure.com/.default").token},allow_redirects=False,timeout=(8,45))
        if r.status_code!=200:
            raise RuntimeError(f"Read-only ARM policy check failed: HTTP {r.status_code}")
        return r.json()
    if read(rid).get("tags",{}).get("azd-env-name")!="cpsrag":
        raise ValueError("Unexpected account")
    model_id=rid+"/deployments/design-chat"
    def check_model():
        d=read(model_id)
        m=d["properties"]["model"]
        if (d["sku"]["name"],d["sku"]["capacity"],d["properties"].get("currentCapacity"),m["name"],m["version"],d["properties"].get("versionUpgradeOption"))!=(
                "GlobalStandard",1,1,"gpt-5.4-mini","2026-03-17","NoAutoUpgrade"):
            raise ValueError("Different model/SKU/version; do not reconfigure")
        return d["properties"].get("raiPolicyName")
    assigned=check_model()
    if assigned not in (BASE,CUSTOM):
        raise ValueError("Unexpected attached policy; do not replace it")
    catalog=read(subid+"/providers/Microsoft.CognitiveServices/locations/koreacentral/raiContentFilters")
    if not any(r["properties"].get("name")==EXTRA[0] and r["properties"].get("source")==EXTRA[1] for r in catalog["value"]):
        raise ValueError("Indirect input filter not supported by this regional catalog")
    def policies():
        return {r["name"]:r for r in read(rid+"/raiPolicies")["value"]}
    available=policies()
    original=available[BASE]
    before=filters(original)
    direct=before.get(("Jailbreak","Prompt"),{})
    if not direct.get("blocking") or not direct.get("enabled") or EXTRA in before:
        raise ValueError("Base definition changed; do not modify this deployment")
    if action=="create" and CUSTOM not in available:
        deploy(cfg,"shields.bicep","stage-k-additive-shields",{"accountName":account,"baseFilters":list(before.values())},
               rid+"/raiPolicies/"+CUSTOM,"Create")
        available=policies()
    if CUSTOM in available:
        old_count,new_count=check_clone(original,available[CUSTOM])
        print(f"Verified policy {CUSTOM}: {old_count} unchanged protections + 1 enabled blocking indirect filter ({new_count} total)")
    if action=="bind":
        if CUSTOM not in available:
            raise ValueError("Create and verify custom policy first")
        if assigned!=CUSTOM:
            deploy(cfg,"bind-shields.bicep","stage-k-bind-shields",{"accountName":account},model_id,"Modify")
        if check_model()!=CUSTOM:
            raise RuntimeError("Cannot confirm effective custom policy")
    print(f"Model: design-chat; assigned: {check_model()}. Configuration verification only. No prompt or tool call.")


if __name__=="__main__":
    main()
