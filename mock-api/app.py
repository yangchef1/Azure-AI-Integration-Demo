import logging
import os
from functools import lru_cache
from typing import Annotated, Literal
from uuid import UUID

import jwt
from azure.core.exceptions import AzureError
from azure.identity import ManagedIdentityCredential
from azure.storage.blob import BlobClient
from fastapi import Depends, FastAPI, Header, HTTPException, Path as RoutePath, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from store import Catalog, Rejected, Store, get_ecr, record, register, rows

app = FastAPI(title="Contoso Power Systems · 가상 데이터", version="1.0.0",
              docs_url=None, redoc_url=None, openapi_url=None)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    drawing_id: str = Field(pattern=r"^DR-[0-9]{3}$")
    rev: str = Field(pattern=r"^[A-Z]$")
    line_no: int = Field(ge=1, le=9999)
    from_id: str = Field(pattern=r"^MAT-[0-9]{3}$")
    to_id: str = Field(pattern=r"^MAT-[0-9]{3}$")
    evidence_ref: str = Field(min_length=5, max_length=300)
    reason: str = Field(min_length=1, max_length=300)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    change: Change
    approved: bool = Field(strict=True)
    agent: Literal["A", "B"]


@app.exception_handler(Rejected)
async def rejected(_: Request, exc: Rejected):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


@app.exception_handler(AzureError)
async def unavailable(_: Request, exc: AzureError):
    code = getattr(exc, "error_code", None)
    code = getattr(code, "value", code)
    safe = code if isinstance(code,str) and code.isalnum() and len(code) <= 48 else "unclassified"
    logging.getLogger("cps.mock").warning("CPS_STORE_FAILURE kind=%s code=%s",type(exc).__name__,safe)
    return JSONResponse(status_code=503, content={"detail":"상태 저장소를 확인할 수 없습니다. 변경 성공으로 처리하지 마세요."})


@lru_cache(maxsize=1)
def keys():
    tenant = str(UUID(os.environ["DEMO_TENANT_ID"]))
    return jwt.PyJWKClient(f"https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys", timeout=5)


def claims(token: str):
    tenant = str(UUID(os.environ["DEMO_TENANT_ID"]))
    audience = str(UUID(os.environ["DEMO_API_APP_ID"]))
    try:
        key = keys().get_signing_key_from_jwt(token).key
        return jwt.decode(token, key, algorithms=["RS256"], audience=[audience, f"api://{audience}"],
                          issuer=[f"https://login.microsoftonline.com/{tenant}/v2.0", f"https://sts.windows.net/{tenant}/"],
                          options={"require":["iss","aud","exp","nbf","oid","tid"]})
    except jwt.PyJWKClientConnectionError as exc:
        logging.getLogger("cps.mock").warning("CPS_AUTH_KEYS_UNAVAILABLE")
        raise HTTPException(503,"인증 서비스 일시 사용 불가") from exc
    except (jwt.InvalidTokenError, jwt.PyJWKClientError) as exc:
        raise HTTPException(401,"유효하지 않은 API 토큰") from exc


def gateway(authorization: Annotated[str | None, Header()] = None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "APIM 인증 필요")
    c = claims(authorization[7:])
    if c["tid"] != os.environ["DEMO_TENANT_ID"] or c["oid"] != os.environ["DEMO_APIM_OID"] or c.get("scp"):
        raise HTTPException(403,"허용된 APIM 관리 ID가 아닙니다.")
    return c["oid"]


def reviewer(_: Annotated[str, Depends(gateway)], x_cps_reviewer_token: Annotated[str | None, Header()] = None):
    if not x_cps_reviewer_token:
        raise HTTPException(401,"승인자 로그인이 필요합니다.")
    c = claims(x_cps_reviewer_token)
    if ("Ecr.Review" not in c.get("scp","").split() or c["tid"] != os.environ["DEMO_TENANT_ID"]
            or c["oid"] not in os.environ.get("DEMO_REVIEWER_OIDS","").split(",")):
        raise HTTPException(403,"지정된 승인자가 아닙니다.")
    return c["oid"]


@lru_cache(maxsize=2)
def database(slot: Literal["A","B"]):
    name = os.environ["DEMO_STORAGE_NAME"]
    if not (3 <= len(name) <= 24 and name.isascii() and name.isalnum() and name == name.lower()):
        raise RuntimeError("Invalid storage account configuration")
    blob = BlobClient(f"https://{name}.blob.core.windows.net","mock-state",f"seed-C-{slot}.sqlite",
                      credential=ManagedIdentityCredential(client_id=os.environ["AZURE_CLIENT_ID"]))
    return Store(blob)


def agent_store(_: Annotated[str, Depends(gateway)], x_cps_agent: Annotated[Literal["A","B"],Header()]):
    # APIM overwrites this header only after verifying its calling project/agent identity.
    return database(x_cps_agent)


@lru_cache(maxsize=1)
def catalog_fixture():
    return Catalog()


def catalog(_: Annotated[str, Depends(gateway)]):
    return catalog_fixture()


ReferenceData = Annotated[Catalog, Depends(catalog)]
Data = Annotated[Store, Depends(agent_store)]
MaterialId = Annotated[str, RoutePath(pattern=r"^MAT-[0-9]{3}$")]
DrawingId = Annotated[str, RoutePath(pattern=r"^DR-[0-9]{3}$")]


@app.get("/health", include_in_schema=False)
def health():
    return {"status":"ok"}


@app.get("/erp/materials/{id}", operation_id="getMaterial", tags=["ERP"])
def material(id: MaterialId, store: ReferenceData):
    def read(db):
        found = rows(db,"SELECT * FROM materials WHERE id=?",(id,))
        if not found:
            raise Rejected(404,"자재 없음")
        return found[0]
    return store.run(read)


@app.get("/erp/materials/{id}/alternates", operation_id="getAlternates", tags=["ERP"])
def alternates(id: MaterialId, store: ReferenceData):
    return store.run(lambda db: rows(db,"SELECT * FROM material_alternates WHERE base_id=? ORDER BY alt_id",(id,)))


@app.get("/plm/drawings/{id}/revisions", operation_id="getDrawingRevisions", tags=["PLM"])
def revisions(id: DrawingId, store: ReferenceData):
    return store.run(lambda db: rows(db,"SELECT * FROM drawing_revisions WHERE drawing_id=? ORDER BY rev DESC",(id,)))


@app.get("/plm/drawings/{id}/revisions/{rev}/bom", operation_id="getBom", tags=["PLM"])
def bom(id: DrawingId, rev: Annotated[str, RoutePath(pattern=r"^[A-Z]$")], store: ReferenceData):
    return store.run(lambda db: rows(db,"SELECT * FROM bom_lines WHERE drawing_id=? AND rev=? ORDER BY line_no",(id,rev)))


@app.get("/plm/ecrs/{no}", operation_id="getEcr", tags=["PLM"])
def ecr(no: Annotated[str, RoutePath(pattern=r"^ECR-DEMO-[0-9]{4,9}$")], store: Data):
    return store.run(lambda db:get_ecr(db,int(no.split("-")[-1])))


@app.post("/plm/ecrs", operation_id="createEcr", tags=["PLM"], status_code=201)
def create_ecr(change: Change, store: Data):
    return store.run(lambda db:register(db,change.model_dump(mode="json")),write=True)


@app.post("/review/decisions/{pendingId}", operation_id="recordDecision", tags=["Human"])
def decision(pendingId: UUID, decision: Decision, actor: Annotated[str, Depends(reviewer)]):
    if pendingId != decision.change.request_id:
        raise HTTPException(422, "승인 대상 요청 ID가 다릅니다.")
    return database(decision.agent).run(
        lambda db:record(db,str(pendingId),decision.change.model_dump(mode="json"),decision.approved,actor),write=True)


def specification(group: Literal["ERP","PLM","Human"]):
    routes = [r for r in app.routes if group in getattr(r,"tags",[])]
    spec = get_openapi(title=f"CPS {group}", version="1.0.0", routes=routes)
    for entry in spec["paths"].values():
        for operation in entry.values():
            # These credentials and routing headers belong to the gateway, never the model.
            operation["parameters"] = [p for p in operation.get("parameters",[]) if p["in"] != "header"]
    return spec
