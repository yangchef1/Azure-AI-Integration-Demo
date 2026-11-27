"""Verify the seven baseline files; upload only over an authorized Blob data-plane path."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from azure.core.exceptions import HttpResponseError
from azure.identity import AzureCliCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

ROOT = Path(__file__).resolve().parents[1]
GROUP = "rg-cpsrag-demo"
BASE = (ROOT/"data"/"docs").resolve()
PLAN = {"D01C":"layout","D02":"layout","D03":"layout","D04":"layout","D05":"simple","D06":"simple","D07":"simple"}
MIME = {".pdf":"application/pdf",".pptx":"application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".doc":"application/msword",".xls":"application/vnd.ms-excel"}


def batch(phase="C"):
    if phase not in ("C","D"):
        raise ValueError("Only approved corpus revisions C and D exist")
    plan=dict(PLAN)
    if phase=="D":
        plan["D01D"]=plan.pop("D01C")
    manifest = json.loads((ROOT/"data"/"manifests"/"documents.json").read_text(encoding="utf-8"))
    items = []
    for row in manifest:
        if phase=="D" and row["id"]=="D01C":
            continue
        if phase=="D" and row["id"]=="D01D" and row["route"]=="holdout":
            row={**row,"route":"layout"}
        elif row["route"] in ("holdout","quarantine"):
            continue
        if plan.get(row["id"]) != row["route"]:
            raise ValueError("Unexpected non-baseline document or route")
        path = (BASE/row["input"]).resolve(strict=True)
        allowed=(BASE/"holdout",) if row["id"]=="D01D" else (BASE/"source", BASE/"rendered")
        if path.parent not in allowed or not 0 < path.stat().st_size < 3_000_000:
            raise ValueError("Input outside approved corpus/size")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["input_sha256"]:
            raise ValueError(f"Manifest mismatch: {row['id']}")
        items.append((row,path))
    if len(items) != len(plan) or {r["id"] for r,_ in items} != plan.keys():
        raise ValueError("Baseline membership mismatch")
    return items


def cli(*args):
    return json.loads(subprocess.check_output(["az.cmd",*args,"--only-show-errors","-o","json"],
                                              encoding="utf-8",cwd=ROOT))


def deployment():
    cfg = json.loads(subprocess.check_output(["azd","env","get-values","-e","cpsrag","-o","json","--no-prompt"],
                                             encoding="utf-8",cwd=ROOT))
    acct = cli("account","show")
    if (cfg["AZURE_SUBSCRIPTION_ID"] != acct["id"] or cfg["AZURE_RESOURCE_GROUP"] != GROUP
            or cfg.get("AZURE_LOCATION") != "koreacentral"):
        raise ValueError("CLI subscription or RG mismatches approved azd environment")
    # Tie every endpoint used by downstream clients to the naming rule in foundation.bicep.
    suffix = re.fullmatch(r"stcpsrag([a-z0-9]{10})", cfg["DEMO_STORAGE_NAME"])
    if not suffix:
        raise ValueError("Unexpected storage name")
    tail = suffix[1][:7]
    expected = {"DEMO_SEARCH_NAME":f"srch-cpsrag-{tail}","DEMO_APIM_NAME":f"apim-cpsrag-{tail}",
                "DEMO_REGISTRY_NAME":f"crcpsrag{suffix[1]}",
                "DEMO_PROJECT_ENDPOINT":f"https://ai-cpsrag-{tail}.services.ai.azure.com/api/projects/design"}
    if any(cfg.get(k) != v for k,v in expected.items()):
        raise ValueError("Endpoint and registry do not belong to this demo environment")
    storage = cli("storage","account","show","-g",GROUP,"-n",cfg["DEMO_STORAGE_NAME"],"--subscription",acct["id"])
    if storage["location"] != "koreacentral" or storage["tags"].get("azd-env-name") != "cpsrag":
        raise ValueError("Unexpected storage target")
    from datetime import datetime, timezone
    if (storage["tags"]["delete-after"] != cfg["DEMO_DELETE_AFTER"]
            or datetime.fromisoformat(storage["tags"]["delete-after"]) <= datetime.now(timezone.utc)):
        raise ValueError("Approved demo lifetime expired")
    endpoint = f"https://{storage['name']}.blob.core.windows.net/"
    if storage["primaryEndpoints"]["blob"] != endpoint:
        raise ValueError("Unexpected Blob endpoint")
    return cfg, storage, AzureCliCredential(tenant_id=acct["tenantId"])


def check_or_upload(mode, items, storage, credential):
    service = BlobServiceClient(storage["primaryEndpoints"]["blob"], credential=credential, retry_total=0)
    names = {}
    for route in ("simple","layout"):
        c = service.get_container_client("active-"+route)
        existing = {b.name:b for b in c.list_blobs(include=["metadata"])}
        planned = {f.name:row for row,f in items if row["route"] == route}
        if set(existing)-set(planned):
            raise ValueError(f"Unexpected objects in active-{route}; refusing a mixed corpus")
        for name,b in existing.items():
            if (b.metadata or {}).get("sha256") != planned[name]["input_sha256"]:
                raise ValueError(f"Would replace different content: {name}")
        names[route] = existing
    print("Both active containers readable under Entra ID; no unexpected content.")
    if mode == "verify-access":
        return
    for row,path in items:
        client = service.get_blob_client("active-"+row["route"],path.name)
        if path.name not in names[row["route"]]:
            if mode != "upload":
                raise ValueError(f"Baseline object missing, not publishing: {row['id']}")
            with path.open("rb") as f:
                client.upload_blob(f,overwrite=False,metadata={"sha256":row["input_sha256"],"doc_id":row["id"],"revision":row["revision"]},
                                   content_settings=ContentSettings(content_type=MIME[path.suffix]))
        actual = hashlib.sha256(client.download_blob().readall()).hexdigest()
        if actual != row["input_sha256"]:
            raise ValueError(f"Blob read-back mismatch: {row['id']}")
        print(f"{row['id']}: read-back verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["verify-local","verify-access","verify-uploaded","upload"])
    args = parser.parse_args()
    items = batch()
    print(f"Local baseline verified: {len(items)} files. Holdout and quarantine excluded.")
    if args.mode != "verify-local":
        _, storage, credential = deployment()
        check_or_upload(args.mode,items,storage,credential)


if __name__ == "__main__":
    try:
        main()
    except HttpResponseError as exc:
        code=str(getattr(exc,"error_code","unknown"))
        print(f"Blob data-plane request rejected: HTTP {exc.status_code}, {code if re.fullmatch(r'[A-Za-z_.]{1,80}',code) else 'unspecified'}; stop.",file=sys.stderr)
        sys.exit(2)
