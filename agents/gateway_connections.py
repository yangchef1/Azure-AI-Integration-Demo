"""Create or verify only connections to the existing demo APIM. Does not grant roles or open the network."""
import argparse
import json
import os
import subprocess
from urllib.parse import urlparse

import requests

from configure import ROOT, contract, deployment


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["verify","apply"])
    args=parser.parse_args()
    cfg,storage,cred=deployment()
    account=urlparse(cfg["DEMO_PROJECT_ENDPOINT"]).hostname.split(".")[0]
    project_id=storage["id"].split("/providers/")[0]+f"/providers/Microsoft.CognitiveServices/accounts/{account}/projects/design"
    gateway=f"https://{cfg['DEMO_APIM_NAME']}.azure-api.net"
    _,_,configuration=contract(cfg["DEMO_PROJECT_ENDPOINT"],project_id,cfg["DEMO_SEARCH_NAME"],gateway,cfg["DEMO_API_APP_ID"])
    arm="https://management.azure.com"
    management_token=cred.get_token(arm+"/.default").token
    headers={"Authorization":"Bearer "+management_token}
    def get(resource,version):
        r=requests.get(arm+resource,params={"api-version":version},headers=headers,allow_redirects=False,timeout=(8,35))
        if r.status_code==404:
            return None
        if r.status_code!=200:
            raise RuntimeError(f"ARM metadata read: HTTP {r.status_code}")
        return r.json()
    parent=get(project_id,"2025-06-01")
    service=get(storage["id"].split("/providers/")[0]+"/providers/Microsoft.ApiManagement/service/"+cfg["DEMO_APIM_NAME"],"2024-05-01")
    if not parent or not service or parent["tags"].get("azd-env-name")!="cpsrag" or service["properties"].get("gatewayUrl")!=gateway:
        raise ValueError("Project/APIM does not match the tagged demo")
    version="2025-06-01"
    audience="api://"+cfg["DEMO_API_APP_ID"]
    targets={"cps-erp":("OpenAPI",gateway+"/erp/","ProjectManagedIdentity"),
             "cps-plm-read":("RemoteTool",gateway+"/plm-read/mcp","AgenticIdentityToken"),
             "cps-plm-write":("RemoteTool",gateway+"/plm-write/mcp","AgenticIdentityToken")}
    remote={cmd[4]:cmd for cmd in configuration["remote_commands"]}
    for name,(category,target,auth) in targets.items():
        resource=configuration["ids"][name]
        current=get(resource,version)
        if current is None and args.action=="apply":
            if name=="cps-erp":
                erp=configuration["erp_arm"]
                reply=requests.put(arm+resource,params={"api-version":version},
                    headers={**headers,"If-None-Match":"*"},json={"properties":erp["properties"]},timeout=(8,60),allow_redirects=False)
                if not 200<=reply.status_code<300:
                    raise RuntimeError(f"{name} create: HTTP {reply.status_code}")
            else:
                command=remote[name]+["--project-endpoint",cfg["DEMO_PROJECT_ENDPOINT"],"-e","cpsrag","--no-prompt"]
                proc=subprocess.run(command,cwd=ROOT,env={**os.environ,"AZD_CONFIG_DIR":str(ROOT/".azure"/"azd-cli-config")},
                                    capture_output=True,timeout=150)
                if proc.returncode:
                    raise RuntimeError(f"Supported azd connection create failed for {name} ({proc.returncode}); no alternative principal or credential was used")
            current=get(resource,version)
        if not current:
            raise RuntimeError(name+" absent; no credentials or secret requested")
        p=current["properties"]
        if (p.get("category"),p.get("target","").rstrip("/"),p.get("audience"),p.get("authType"))!=(category,target.rstrip("/"),audience,auth):
            raise ValueError(f"{name}: identity, target, audience or category differs; refusing to replace")
        print(f"{name}: {category} / {auth} / APIM endpoint and audience verified")


if __name__=="__main__":
    main()
