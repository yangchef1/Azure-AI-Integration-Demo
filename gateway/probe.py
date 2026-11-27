"""Fixed read-only MCP contract check in an isolated manual job. No tokens in logs."""
import json
import os
import sys
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main():
    endpoint = os.environ["DEMO_GATEWAY"] + "/plm-read/mcp"
    token = json.load(urlopen(Request(
        os.environ["IDENTITY_ENDPOINT"]+"?api-version=2019-08-01&resource=api%3A%2F%2F"+os.environ["DEMO_API_APP_ID"],
        headers={"X-IDENTITY-HEADER":os.environ["IDENTITY_HEADER"]}),timeout=20))["access_token"]
    headers = {"Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
    try:
        request = Request(os.environ["DEMO_GATEWAY"]+"/plm/drawings/DR-410/revisions/C/bom",headers={"Authorization":"Bearer "+token})
        with urlopen(request,timeout=70) as direct:
            print(f"REST_BOM http={direct.status} rows={len(json.load(direct))}", flush=True)
    except HTTPError as exc:
        print(f"REST_BOM http={exc.code}",flush=True)
    except TimeoutError:
        print("REST_BOM timeout",flush=True)
    def rpc(method, params, number=None):
        msg = {"jsonrpc":"2.0","method":method,"params":params}
        if number is not None:
            msg["id"] = number
        try:
            with urlopen(Request(endpoint,data=json.dumps(msg).encode(),headers=headers),timeout=45) as resp:
                if resp.headers.get("Mcp-Session-Id"):
                    headers["Mcp-Session-Id"] = resp.headers["Mcp-Session-Id"]
                if number is None or resp.status == 202:
                    return None
                if "text/event-stream" in resp.headers.get("Content-Type",""):
                    for raw in resp:
                        if raw.startswith(b"data:"):
                            candidate=json.loads(raw[5:])
                            if candidate.get("id")==number:
                                body=candidate
                                break
                    else:
                        raise RuntimeError("incomplete MCP stream")
                else:
                    body=json.load(resp)
        except HTTPError as exc:
            raise RuntimeError(f"{method}: HTTP {exc.code}") from None
        if "error" in body:
            raise RuntimeError(f"{method}: MCP error {body['error'].get('code')}")
        return body["result"]
    init = rpc("initialize",{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"cps-read-check","version":"1"}},1)
    headers["MCP-Protocol-Version"]=init["protocolVersion"]
    rpc("notifications/initialized",{})
    tools=rpc("tools/list",{},2)["tools"]
    names={t["name"] for t in tools}
    if names!={"getDrawingRevisions","getBom","getEcr"}:
        raise RuntimeError("read surface mismatch: "+",".join(sorted(names)))
    schema=next(t["inputSchema"] for t in tools if t["name"]=="getBom")
    print("MCP_LIST names="+",".join(sorted(names))+" getBom_field_names="+",".join(schema.get("properties",{})),flush=True)
    result=rpc("tools/call",{"name":"getBom","arguments":{"id":"DR-410","rev":"C"}},3)
    data=json.dumps(result)
    if result.get("isError") or not all(s in data for s in ("MAT-110","MAT-310")):
        codes=sorted(set(re.findall(r"(?<!\d)(?:400|401|403|404|405|409|422|429|500|502|503|504)(?!\d)",data)))
        raise RuntimeError("getBom: no confirmed bill of materials; HTTP hints="+",".join(codes)+"; flags="+
                           ",".join(k for k in ("unauthorized","forbidden","not found","required","backend","invalid","Internal Server Error","timeout") if k.lower() in data.lower()))
    print("MCP_OK tools=getBom,getDrawingRevisions,getEcr getBom=DR-410/C:MAT-110,MAT-310",flush=True)


if __name__=="__main__":
    try:
        main()
    except (RuntimeError, TimeoutError, KeyError) as error:
        print("MCP_CHECK_FAILED",type(error).__name__,str(error)[:240],file=sys.stderr,flush=True)
        sys.exit(1)
