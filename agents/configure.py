"""F/G: render a no-secret contract. Creating an agent/toolbox additionally requires a verified live KB."""
import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import urlparse

from azure.ai.projects import AIProjectClient, models
from azure.core.exceptions import ResourceNotFoundError

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ingestion"))
from search_pipeline import KB, LAYOUT, SIMPLE, Search, audit, batch, check_or_upload, deployment

BOX, AGENT = "cps-design-tools", "cps-design-a"
WRITER="plm_write.createEcr"
READERS=("iq.knowledge_base_retrieve","erp.getMaterial","erp.getAlternates",
         "plm_read.getDrawingRevisions","plm_read.getBom","plm_read.getEcr")


def contract(project_endpoint, project_id, search, gateway, api_id):
    for value, suffix in ((project_endpoint,".services.ai.azure.com"),(gateway,".azure-api.net")):
        u=urlparse(value)
        if u.scheme!="https" or not u.hostname or not u.hostname.endswith(suffix) or u.username or u.password or u.query or u.fragment or u.port:
            raise ValueError("Untrusted endpoint")
    if urlparse(project_endpoint).path!="/api/projects/design" or urlparse(gateway).path not in ("","/"):
        raise ValueError("Unexpected project or APIM path")
    if not re.fullmatch(r"[a-z][a-z0-9-]+",search) or not re.fullmatch(
            r"/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/rg-cpsrag-demo/providers/Microsoft\.CognitiveServices/accounts/[a-z0-9-]+/projects/design",project_id):
        raise ValueError("Unexpected project resource ID or Search name")
    api_id=str(uuid.UUID(api_id))
    kb=f"https://{search}.search.windows.net/knowledgebases/{KB}/mcp?api-version=2026-10-01"
    toolbox=f"{project_endpoint}/toolboxes/{BOX}/mcp?api-version=v1"
    targets={"cps-iq":(kb,"https://search.azure.com/"),"cps-plm-read":(gateway+"/plm-read/mcp","api://"+api_id),
             "cps-plm-write":(gateway+"/plm-write/mcp","api://"+api_id),"cps-agent-tools":(toolbox,"https://ai.azure.com")}
    links={k:f"{project_id}/connections/{k}" for k in (*targets, "cps-erp")}
    spec=json.loads((ROOT/"gateway"/"erp.json").read_text(encoding="utf-8"))
    spec["servers"]=[{"url":gateway+"/erp"}]
    operations={op["operationId"] for methods in spec["paths"].values() for verb,op in methods.items() if verb=="get"}
    if operations!={"getMaterial","getAlternates"} or any(set(methods)!={"get"} for methods in spec["paths"].values()):
        raise ValueError("ERP spec is not the approved read-only surface")
    tools=[models.MCPToolboxTool(server_label=label,server_url=targets[connection][0],
           project_connection_id=links[connection],allowed_tools=names,require_approval=approval)
           for label,connection,names,approval in (("iq","cps-iq",["knowledge_base_retrieve"],"never"),
              ("plm_read","cps-plm-read",["getDrawingRevisions","getBom","getEcr"],"never"),
              ("plm_write","cps-plm-write",["createEcr"],"always"))]
    tools.append(models.OpenApiToolboxTool(openapi=models.OpenApiFunctionDefinition(name="erp",spec=spec,
        description="가상 자재와 대체 후보 읽기 전용 API",
        auth=models.OpenApiProjectConnectionAuthDetails(security_scheme=models.OpenApiProjectConnectionSecurityScheme(project_connection_id=links["cps-erp"])))))
    prompt=models.PromptAgentDefinition(model="design-chat",instructions=(ROOT/"agents"/"instructions.ko.txt").read_text(encoding="utf-8"),
        tools=[models.MCPTool(server_label="design_tools",server_url=toolbox,project_connection_id=links["cps-agent-tools"],
            allowed_tools=[*READERS,WRITER],require_approval=models.MCPToolRequireApproval(
                always=models.MCPToolFilter(tool_names=[WRITER]),never=models.MCPToolFilter(tool_names=list(READERS))))])
    # RemoteTool connections: the documented azd flow binds the *agent* identity, not an end-user credential.
    remote=[["azd","ai","connection","create",name,"--kind","remote-tool","--target",target,"--auth-type","agentic-identity","--audience",aud]
            for name,(target,aud) in targets.items()]
    erp={"id":links["cps-erp"],"api_version":"2025-06-01","properties":{"category":"OpenAPI","authType":"ProjectManagedIdentity",
         "target":gateway+"/erp/","audience":"api://"+api_id,"metadata":{"type":"openapi"}}}
    return tools,prompt,{"remote_commands":remote,"erp_arm":erp,"ids":links}


def verify_surface(entries):
    # Reject duplicates, missing names and extra tools regardless of model instructions.
    expected={*READERS,WRITER}
    if len(entries)!=len(expected) or {e["name"] for e in entries}!=expected:
        raise ValueError("Discovered Toolbox surface differs from the seven approved operations")
    for e in entries:
        policy=e.get("_meta",{}).get("tool_configuration",{}).get("require_approval")
        if e["name"].startswith("erp.") and policy is None:
            continue  # metadata is optional for the two independently constrained HTTP GETs
        if policy!=("always" if e["name"]==WRITER else "never"):
            raise ValueError("Approval mismatch: "+e["name"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["render","connections","toolbox","candidate-a","candidate-b","agent-a","agent-b"])
    p.add_argument("--surface",type=Path,help="Live tools/list receipt for the candidate identity and Toolbox version")
    p.add_argument("--image",help="B only: immutable cps-agent-b image in this demo's ACR")
    a=p.parse_args()
    if a.action=="render":
        demo="00000000-0000-0000-0000-000000000000"
        t,agent,con=contract("https://demo.services.ai.azure.com/api/projects/design",
            f"/subscriptions/{demo}/resourceGroups/rg-cpsrag-demo/providers/Microsoft.CognitiveServices/accounts/demo/projects/design",
            "demo-search","https://demo.azure-api.net",demo)
        print(json.dumps({"example_only":True,"tools":[x.as_dict() for x in t],"prompt":agent.as_dict(),"connections":con},ensure_ascii=False,indent=2))
        return
    cfg,store,cred=deployment()
    refs=batch()
    check_or_upload("verify-uploaded",refs,store,cred)
    search=Search(cfg["DEMO_SEARCH_NAME"],cred)
    ks=search.request("GET",f"knowledgesources/{SIMPLE}")
    audit(search,ks,refs)
    actual=search.request("GET",f"knowledgebases/{KB}")
    if {x["name"] for x in actual["knowledgeSources"]}!={LAYOUT,SIMPLE}:
        raise ValueError("Incorrect KB membership")
    host=urlparse(cfg["DEMO_PROJECT_ENDPOINT"]).hostname.split(".")[0]
    rid=store["id"].split("/providers/")[0]+f"/providers/Microsoft.CognitiveServices/accounts/{host}/projects/design"
    tools,agent,connections=contract(cfg["DEMO_PROJECT_ENDPOINT"],rid,cfg["DEMO_SEARCH_NAME"],
                                      f"https://{cfg['DEMO_APIM_NAME']}.azure-api.net",cfg["DEMO_API_APP_ID"])
    if a.action=="connections":
        print(json.dumps(connections,indent=2))
        return
    with AIProjectClient(endpoint=cfg["DEMO_PROJECT_ENDPOINT"],credential=cred,allow_preview=True) as client:
        for name,link in connections["ids"].items():
            if a.action=="toolbox" and name=="cps-agent-tools":
                continue
            if client.connections.get(name).id.lower()!=link.lower():
                raise ValueError("Project connection not verified: "+name)
        if a.action=="toolbox":
            try:
                client.toolboxes.get(BOX)
            except ResourceNotFoundError:
                created=client.toolboxes.create_version(BOX,tools=tools,description="설계 검색과 승인 분리 기간계")
                print("Toolbox version:",created.version)
            else:
                raise ValueError("Toolbox already exists; do not replace the default version implicitly")
        else:
            name=AGENT
            definition=agent
            if a.action.endswith("-b"):
                name="cps-design-b"
                if not re.fullmatch(re.escape(cfg["DEMO_REGISTRY_NAME"]+".azurecr.io/cps-agent-b@sha256:")+r"[0-9a-f]{64}",a.image or ""):
                    raise ValueError("B requires the verified image digest in the demo registry")
                definition=models.HostedAgentDefinition(cpu="1",memory="2Gi",
                    container_configuration=models.ContainerConfiguration(image=a.image),
                    protocol_versions=[models.ProtocolVersionRecord(protocol="responses",version="2.0.0")],
                    environment_variables={"DEMO_PROJECT_ENDPOINT":cfg["DEMO_PROJECT_ENDPOINT"],
                        "TOOLBOX_ENDPOINT":cfg["DEMO_PROJECT_ENDPOINT"]+f"/toolboxes/{BOX}/mcp?api-version=v1"})
            if a.action.startswith("candidate-"):
                try:
                    client.agents.get(name)
                except ResourceNotFoundError:
                    v=client.agents.create_version(agent_name=name,definition=definition,draft=True,description="격리 검증 후보")
                    if not v.draft:
                        client.agents.disable(name)
                        raise RuntimeError("Subscription did not honor draft creation; endpoint disabled. Do not grant access.")
                    print(name,"candidate:",v.version)
                    return
                raise ValueError("Candidate already exists; do not replace it")
            if not a.surface:
                raise ValueError("Production routing requires discovery from this agent's verified candidate")
            receipt=json.loads(a.surface.read_text(encoding="utf-8"))
            box=client.toolboxes.get(BOX)
            if (receipt.get("project"),receipt.get("toolbox"),receipt.get("version"),receipt.get("agent"))!=(
                    cfg["DEMO_PROJECT_ENDPOINT"],BOX,box.default_version,name):
                raise ValueError("Discovery receipt is not for this agent/default version")
            verify_surface(receipt["tools"])
            candidate=client.agents.get_version(name,receipt["candidate"])
            if not candidate.draft or candidate.definition.as_dict()!=definition.as_dict():
                raise ValueError("Candidate is not the tested immutable configuration")
            if list(client.agents.list_versions(name)):
                raise ValueError("Release version exists; no implicit reroute")
            v=client.agents.create_version(agent_name=name,definition=definition,description="가상 설계 검토")
            print(name,"release:",v.version)


if __name__=="__main__":
    main()
