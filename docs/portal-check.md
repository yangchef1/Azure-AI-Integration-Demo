# Azure·Foundry 포털 실물 점검표

**기준: 2026-11-24 16시(KST), `rg-cpsrag-demo` / Foundry 프로젝트 `design`.** 현재 **모델 2개, APIM의 읽기·쓰기 MCP 서버, 프로젝트 연결 3개, ACR 이미지 2종**은 볼 수 있다. 반면 **Search 서비스는 있지만 그 안의 검색 개체는 0개**다. 문서 업로드가 Blob 네트워크에서 차단되어 KB·Toolbox·에이전트 A/B·배치 평가를 만들지 않았다. **S4·S5의 에이전트 트레이스도 아직 없다.**

[Azure portal](https://portal.azure.com/)에서 배포에 사용한 디렉터리·구독을 선택하고, [Foundry portal](https://ai.azure.com/)은 **New Foundry** 기준으로 연다. 아래 `RG`는 **Resource groups → rg-cpsrag-demo**를 뜻한다. Azure 이름·개수는 읽기 전용 조회와 [배포 기록](./deploy-log.md)을 대조했다. 마지막 열은 직접 확인한 뒤 작성한다. **`403`이나 메뉴 미표시는 `0개`가 아니다.** 이 점검을 위해 `Create`, `Run`, `Test`, `Approve`, `Save`를 누를 필요는 없다.

## 1. 리소스 그룹·모델·문서 검색

| 순서 | 포털(Azure/Foundry) | 메뉴 경로(영어 UI) | 확인할 값 | 기대값 | 확인 결과(빈칸) |
|---:|---|---|---|---|---|
| 1 | Azure | `Resource groups → rg-cpsrag-demo → Overview` / `Tags` | RG 이름·리전·소유자·삭제 예정 | `rg-cpsrag-demo`, `Korea Central`, `owner=cps-demo-operator`, `purpose=demo`, `delete-after=2026-11-26T10:29:33+09:00` |  |
| 2 | Azure | `RG → Cost Management → Budgets → cpsrag-demo-monthly` | 월 예산·알림 임계값 | `USD 46` / 실제 비용 `50%, 80%, 100%`. 예산과 삭제 태그는 자동 중지·삭제 기능이 아님 |  |
| 3 | Azure | `RG → Overview` | Foundry 계정과 자식 프로젝트 | 계정 `ai-cpsrag-h6dgcod`, 프로젝트 `ai-cpsrag-h6dgcod/design`, 모두 `Korea Central` |  |
| 4 | Foundry | `design → Manage → Project details` | 선택된 프로젝트·계정 | 프로젝트 `design`, 상위 계정 `ai-cpsrag-h6dgcod`. 같은 이름의 다른 프로젝트가 아닌지 확인 |  |
| 5 | Foundry | `design → Build → Models → design-chat` | 채팅 모델 배포명 / 모델·버전 / 배포 유형 | `design-chat` / `gpt-5.4-mini`, `2026-03-17` / `Global Standard`, `Succeeded`. KC 배포가 한국 내 추론만을 뜻하지 않음 |  |
| 6 | Foundry | `design → Build → Models → design-embedding` | 임베딩 배포명 / 모델·버전 / 배포 유형 | `design-embedding` / `text-embedding-3-large`, 버전 `1` / `Standard`(지역 배포), `Succeeded` |  |
| 7 | Azure | `RG → stcpsragh6dgcodnwg → Data storage → Containers` | 컨테이너 이름과 용도 | `active-simple`(Blob 기본 추출), `active-layout`(Layout 입력), `mock-state`(목업 영속 상태). 세 컨테이너 모두 비공개. **컨테이너 생성과 파일 업로드는 별개** |  |
| 8 | Azure | `stcpsragh6dgcodnwg → Networking` | Public network access / Private endpoint 연결 수 | `Disabled` / `0`. 기존 업로더의 Blob 목록 조회는 403, 기준선 7개 업로드 미실행. 내부 목록을 못 열면 ‘접근 불가’로 기록 |  |
| 9 | Azure | `RG → srch-cpsrag-h6dgcod → Overview` | Search 서비스·SKU·용량 | `srch-cpsrag-h6dgcod`, `Basic`, replica `1` × partition `1` |  |
| 10 | Azure | `srch-cpsrag-h6dgcod → Search management → Data sources` | Layout용 Blob 데이터 원본 | 현재 **0개**. `cps-layout-blob`은 구현에 있는 예정 이름 |  |
| 11 | Azure | `srch-cpsrag-h6dgcod → Search management → Indexes` | 검색 인덱스 | 현재 **0개**. `cps-layout-v1` 및 Blob 원본이 자동 생성할 인덱스는 아직 없음. 청크 수는 0으로 측정한 것이 아니라 **미측정** |  |
| 12 | Azure | `srch-cpsrag-h6dgcod → Search management → Indexers` | 인덱서·실행 이력 | 현재 **0개**. `cps-layout-indexer` 없음. 파일 처리 실패가 아니라 인덱서 미생성·미실행 |  |
| 13 | Azure | `srch-cpsrag-h6dgcod → Search management → Skillsets` | 스킬셋·Document Layout 스킬 | 현재 **0개**. `cps-layout-skill`은 예정 이름. Layout 호출·과금 연결을 실행한 것은 아님 |  |
| 14 | Azure | `srch-cpsrag-h6dgcod → Agentic retrieval → Knowledge sources` | Foundry IQ 지식 원본 | 현재 **0개**. 예정: `cps-simple`(Blob/minimal), `cps-layout`(기존 Search 인덱스 참조) |  |
| 15 | Azure | `srch-cpsrag-h6dgcod → Agentic retrieval → Knowledge bases` | 두 원본을 묶는 KB | 현재 **0개**. `cps-design-kb` 없음 |  |

## 2. Container Apps·ACR·APIM

| 순서 | 포털(Azure/Foundry) | 메뉴 경로(영어 UI) | 확인할 값 | 기대값 | 확인 결과(빈칸) |
|---:|---|---|---|---|---|
| 16 | Azure | `RG → cae-cpsrag-h6dgcod → Overview`; `RG → cps-mock → Overview` | Container Apps 환경과 목업 앱 | 환경 `cae-cpsrag-h6dgcod`(Consumption), 앱 `cps-mock`(`Succeeded`). B 호스티드 에이전트가 아니라 FastAPI/SQLite **REST 목업** |  |
| 17 | Azure | `cps-mock → Revisions and replicas` | 준비된 리비전·이미지 / 스케일 | `cps-mock--0000002`, 아래 19번 이미지 digest와 일치. 최소 `0`·최대 `1`이므로 유휴 replica 0도 정상. 기검증: `/health` 200, 무인증 업무 GET 401 |  |
| 18 | Azure | `Container App Jobs → cps-mcp-read-check → Monitoring → Execution history` | 실제 읽기 검증 실행명·결과 | `cps-mcp-read-check-cvjfn89` = `Succeeded`, 2026-11-24 **12:01:13–12:01:50 KST**. APIM의 BOM 읽기 시험이지 S4 에이전트 실행이 아님 |  |
| 19 | Azure | `RG → crcpsragh6dgcodnwg → Services → Repositories → cps-mock` | 목업 이미지 태그·manifest digest | 태그 `5f3431444f788a`(빌드 `de3`), digest `sha256:ed2ccbc4ee6b558e64dfe700a6ae6fb5c0a01056b76a4f588b9ed325ee4b0be2`. 이전 태그도 있을 수 있음 |  |
| 20 | Azure | `crcpsragh6dgcodnwg → Services → Repositories → cps-agent-b` | MAF 호스티드 에이전트용 이미지 | 태그 `447669ea75b746`(빌드 `de4`), digest `sha256:94fb22b5316ad1d845780b63d24ac53b339f9e0063427823ce70d4bbfa04e6e6`. **이미지만 있고 실행 중인 Foundry 에이전트는 없음** |  |
| 21 | Azure | `RG → apim-cpsrag-h6dgcod → Overview` | APIM 인스턴스·티어 | `apim-cpsrag-h6dgcod`, `Basic v2`, `1` unit |  |
| 22 | Azure | `apim-cpsrag-h6dgcod → APIs → APIs` | REST API와 노출 범위 | `cps-erp`(`/erp`, 자재·대체품 GET 2개), `cps-plm`(`/plm`, 도면·BOM·ECR GET 3개 + ECR POST 1개), `cps-review`(`/review`, 사람 전용 `recordDecision`). 승인 API는 에이전트 도구가 아님 |  |
| 23 | Azure | `apim-cpsrag-h6dgcod → APIs → MCP Servers → plm-read → Tools` | 읽기 MCP 서버·도구 | 표시명 `plm-read`, 리소스 ID 끝 `cps-plm-read`, 엔드포인트 경로 `/plm-read/mcp`. `getDrawingRevisions`, `getBom`, `getEcr`만 있음 |  |
| 24 | Azure | `apim-cpsrag-h6dgcod → APIs → MCP Servers → plm-write → Tools` | 쓰기 MCP 서버·도구 | 표시명 `plm-write`, 리소스 ID 끝 `cps-plm-write`, 경로 `/plm-write/mcp`. `createEcr`만 있음. 이 목록은 Toolbox의 `require_approval=always`가 적용됐다는 증거가 아님 |  |
| 25 | Azure | `apim-cpsrag-h6dgcod → APIs → APIs → All APIs → Design → Inbound processing`; 서버 범위는 `APIs → MCP Servers → plm-read → Policies` | **전역** 정책 XML과 서버 정책의 범위 구분 (읽기만) | [배포 정책](../gateway/auth.xml) 기준: 전역 `validate-azure-ad-token`, 호출자별 `rate-limit-by-key` 60회/60초, REST 백엔드에서 `authentication-managed-identity`. `context.Response.Body`를 읽는 정책 없음. 서버별 정책에 같은 XML이 중복 표시될 필요는 없음 |  |
| 26 | Azure | `apim-cpsrag-h6dgcod → Monitoring → Application Insights` | APIM 로그 대상 | `appi-cpsrag-h6dgcod`(logger ID 끝 `cps-insights`). APIM 진단 연결이며 Foundry 프로젝트의 trace 연결과 별개 |  |
| 27 | Azure | `apim-cpsrag-h6dgcod → APIs → APIs → All APIs → Settings` → `Diagnostic Logs` / `Diagnostics Logs` 표기가 다르면 **경로 확인 필요** | Application Insights 진단의 `Number of payload bytes to log` | **Frontend Response = 0 bytes**. Frontend Request·Backend Request·Backend Response도 모두 `0`. 샘플링 `100%`, 상관 방식 `W3C`. 도구 순서를 보려고 본문 로깅을 켜지 않음 |  |

## 3. 프로젝트 연결·에이전트·관측·조건부 리소스

| 순서 | 포털(Azure/Foundry) | 메뉴 경로(영어 UI) | 확인할 값 | 기대값 | 확인 결과(빈칸) |
|---:|---|---|---|---|---|
| 28 | Foundry | `design → Manage → Project details → Connected resources` | 프로젝트 연결 이름·종류·인증·대상 | **3개**: `cps-erp` = OpenAPI / Project managed identity → `/erp/`; `cps-plm-read`·`cps-plm-write` = RemoteTool / Agent identity(ARM: `AgenticIdentityToken`) → 각각 `/plm-read/mcp`, `/plm-write/mcp`. 모두 같은 데모 APIM |  |
| 29 | Foundry | `design → Build → Tools → Toolboxes` | 공유 Toolbox 및 버전 | **`cps-design-tools` 없음.** 28번 연결은 준비됐지만 Toolbox 인스턴스·버전·`tools/list` 실행은 없음 |  |
| 30 | Foundry | `design → Build → Agents` | A: `cps-design-a` / B: `cps-design-b` | **둘 다 없음**(이름별 조회 404). A는 prompt agent 정의만, B는 정의와 ACR 이미지만 준비됨. Memory OFF |  |
| 31 | Foundry | `design → Build → Guardrails → cps-design-shields`; `Build → Models → design-chat` | 직접·간접 Prompt Shields, 실제 할당 대상 | `design-chat`에 `cps-design-shields`. `Microsoft.DefaultV2`의 11개 필터를 유지하고 `Indirect Attack`(Prompt, blocking) 1개 추가. `Jailbreak`(Prompt)도 blocking. **모델 정책**이지 에이전트별 S8 합격 결과가 아님 |  |
| 32 | Azure | `RG → appi-cpsrag-h6dgcod → Overview`; `RG → log-cpsrag-h6dgcod → Logs` | Application Insights·연결된 Log Analytics workspace | `appi-cpsrag-h6dgcod` → `log-cpsrag-h6dgcod`, KC. APIM 요청 메타데이터가 실제로 있음(아래 KQL ①) |  |
| 33 | Foundry | `design → Build → Agents → Traces`; `Manage → Project details → Connected resources` | Foundry 에이전트 추적용 Application Insights 연결 | 현재 연결 목록에는 28번의 3개만 있고 **App Insights 프로젝트 연결은 없음**. 연결 안내가 보일 수 있으나 이번 점검에서 `Connect`를 누르지 않음 |  |
| 34 | Foundry | `design → Build → Evaluations` (단수 `Evaluation`만 보이면 **경로 확인 필요**) | A/B 배치 평가 정의·run·점수 | **정의 0개, A/B run 없음**. 로컬 골든셋 25문항, 실측 A `0/25`·B `0/25`. 품질은 `N/A`이지 0점이 아님 |  |
| 35 | Azure | `RG → Overview → Type` | 자체 Cosmos DB 계정 | **해당 없음**. Basic agent setup이라 이 RG에 `Microsoft.DocumentDB/databaseAccounts`를 만들지 않음. APIM의 Basic v2 티어와는 별개 |  |
| 36 | Azure | `RG → Overview → Type` | 자체 Key Vault | **해당 없음**. 이 RG에 `Microsoft.KeyVault/vaults` 없음. 다른 RG나 서비스 관리형 저장소를 찾을 필요 없음 |  |
| 37 | Azure | `RG → id-mock-cpsrag-h6dgcod → Overview`; 각 대상 리소스의 `Access control (IAM) → Role assignments` | 목업용 관리 ID와 권한 범위 | `id-mock-cpsrag-h6dgcod` 존재. ACR의 `AcrPull`, `mock-state` 컨테이너의 `Storage Blob Data Contributor`. RBAC가 있어도 8번 네트워크 제한은 그대로 |  |
| 38 | Azure | `Microsoft Entra ID → App registrations → All applications` | 데모 API 등록(구독 RG가 아닌 테넌트 범위) | `cpsrag-demo-api-h6dgcod`, 단일 테넌트. 비밀 값 확인 불필요. 검토자 위임 권한과 실제 승인자를 구성했다는 뜻은 아님 |  |

참고: RG에 `Application Insights Smart Detection`이라는 `global` Action Group이 보일 수 있다. 이는 모니터링용이며, 데이터 리전이나 A/B 에이전트 배포를 나타내지 않는다.

## 4. S4·S5 도구 호출 순서: 어디에서 무엇을 볼까?

**지금 열어 볼 수 있는 것은 18번 Job과 32번 APIM 로그다.** 아래 표는 A/B 배포·Foundry 추적 연결·실제 사용자 대화가 완료된 **이후의 판독 기준**이다. 현재 두 포털 모두에 A/B의 S4·S5 실행이나 실등록 ECR 번호가 없는 것이 정상이다.

### 4-1. Foundry 포털 — 대화 안의 에이전트 동작

| 순서 | 포털(Azure/Foundry) | 메뉴 경로(영어 UI) | 확인할 값 | 기대값 | 확인 결과(빈칸) |
|---|---|---|---|---|---|
| F4 | Foundry | `design → Build → Agents → Traces` → 해당 A 또는 B의 `Response ID` / `Trace ID`로 검색 → `Conversation ID` 선택 | S4: 대화의 run steps에서 도구명·입력 키·시작 순서와 최종 문서 인용 | **현재 미실행.** 향후 `plm_read.getDrawingRevisions(DR-410)` → 최신 RELEASED `C`의 `plm_read.getBom` → `erp.getMaterial(MAT-110)`·`erp.getAlternates(MAT-110)` 및 후보 `getMaterial` → `iq.knowledge_base_retrieve` 근거 결합. 독립 조회끼리는 병렬·순서 변경 가능. BOM 10번 **MAT-110(18일) → MAT-111(7일)**, D01C §5.3 표 5 p.4의 세 조건을 인용. 승인·쓰기 0회 |  |
| F5 | Foundry | `design → Build → Agents → Traces` → 같은 `Conversation ID` → 제안·승인/거절·재개에 해당하는 각 응답 | S5: `mcp_approval_request`(제안)와 실제 `mcp_call`(실행)을 구분. `approval_request_id`, 인수, 응답 시각 대조 | **현재 미실행.** 거절한 제안은 `createEcr` 실행·신규 번호 없음. 새 제안에서만 변경 전후·도면/Rev·BOM 행·근거 확인 → 사람이 승인 → 같은 대화에서 `mcp_approval_response`로 재개 → `plm_write.createEcr` → `plm_read.getEcr`로 등록 번호 확인. 사람 전용 `recordDecision`은 에이전트 도구 목록에 나타나지 않아도 정상 |  |

### 4-2. Application Insights — 요청과 외부 호출의 타임라인

| 순서 | 포털(Azure/Foundry) | 메뉴 경로(영어 UI) | 확인할 값 | 기대값 | 확인 결과(빈칸) |
|---|---|---|---|---|---|
| I4 | Azure | `RG → appi-cpsrag-h6dgcod → Investigate → Search` → 해당 요청 → `End-to-end transaction details` | S4: 시간 범위·`Operation ID`를 선택하고 부모/자식 span을 시작 시각 순으로 확장. 도구 span과 APIM REST 요청을 대조 | **현재는 APIM 단독 BOM 확인만 가능.** 향후 도면 개정 GET → 해당 Rev의 BOM GET → 자재·대체 후보 GET과 KB 검색 span → 응답. KB는 Search로 직접 가므로 ERP/PLM APIM 로그에 KB 호출이 없어도 정상. `Agents (Preview)`가 보이면 `Tool Calls`에서도 같은 상세 화면을 열 수 있음 |  |
| I5 | Azure | `appi-cpsrag-h6dgcod → Investigate → Search` → 승인 전후 시간대의 요청 각각 → `End-to-end transaction details`; 필요 시 연결 workspace의 `Logs` | S5: 제안·승인·재개가 다른 `Operation ID`일 수 있다. Foundry의 대화/응답 시각, 업무 `request_id`, 승인 영수증을 맞춰 검사 | **현재 실등록 없음.** 향후 승인 전·거절 후 업무 `POST /plm/ecrs` 없음 → 사람 전용 `POST /review/decisions/{pendingId}` 승인 영수증 → 재개 후 `POST /plm/ecrs`(201) → `GET /plm/ecrs/{no}`(200). 재전송돼도 등록은 1건인지 GET·감사 증거로 확인. **`POST /plm-write/mcp`만으로는 ECR 실행·승인을 증명할 수 없음** |  |

`Trace ID`와 `Operation ID`는 같은 분산 트레이스에서 상관관계가 유지됐을 때 대조한다. 대화 전체에 ID 하나를 강제하지 않는다. **본문 0 bytes** 설정에서는 인수·문서 내용·승인자의 결정이 APIM 로그에 없어도 정상이다. 빠진 span을 추정해서 채우거나 본문 로깅을 켜지 말고 ‘미확인’으로 적는다.

### 복사해서 확인할 KQL (읽기 전용)

**실행 위치: Azure portal → Log Analytics workspaces → `log-cpsrag-h6dgcod` → Logs.** 아래는 이 workspace의 `AppRequests`·`AppDependencies` 스키마다. Application Insights 리소스 범위에서 사용하는 `requests`·`dependencies`와 섞지 않는다.

**① 지금 있는 비교 표본:** 2026-11-24 **11:59–12:04 KST**(`02:59–03:04 UTC`)의 APIM 단독 시험. 점검 시 BOM GET 200 **2건**, `/plm-read/mcp` POST 200 **3건**·202 **1건**이 보였다. 이 HTTP 이벤트 수를 에이전트의 도구 호출 횟수로 세지 않는다.

```kusto
AppRequests
| where TimeGenerated between (datetime(2026-11-24T02:59:00Z) .. datetime(2026-11-24T03:04:00Z))
| where _ResourceId endswith '/components/appi-cpsrag-h6dgcod'
| where Name contains '/plm-read/mcp' or Name endswith '/bom'
| project TimeGenerated, Name, ResultCode, OperationId
| order by TimeGenerated asc
```

**② 한 트레이스 펼치기:** ① 또는 `Search`에서 복사한 `Operation ID`를 넣고, 포털 시간 범위에 그 시각을 포함한다. 나중에 S4/S5의 실제 ID가 생기면 같은 쿼리를 **각 ID별로** 사용한다. `Tool`은 에이전트가 해당 속성을 전송했을 때만 채워진다.

```kusto
let traceId = "<Operation ID>";
union withsource=Table AppRequests, AppDependencies
| where _ResourceId endswith '/components/appi-cpsrag-h6dgcod'
| where OperationId == traceId
| extend Tool = tostring(Properties["gen_ai.tool.name"])
| project TimeGenerated, Table, Name, Tool, ResultCode, Id, ParentId
| order by TimeGenerated asc
```

**근거:** [파일별 색인 상태](./index-results.md) · [시나리오 실측](./scenario-results.md) · [평가 보고서](./eval-report.md). 메뉴 대조용 Microsoft Learn: [새 Foundry와 classic의 메뉴 차이](https://learn.microsoft.com/en-us/azure/foundry/how-to/navigate-from-classic#navigate-the-portal), [Search 지식 원본·KB](https://learn.microsoft.com/en-us/azure/search/get-started-portal-agentic-retrieval), [APIM REST→MCP 및 진단 주의점](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server), [APIM 로깅 설정](https://learn.microsoft.com/en-us/azure/api-management/api-management-howto-app-insights#enable-application-insights-logging-for-your-api), [Toolboxes](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/monitor-toolbox#open-the-monitor-dashboard), [Guardrails](https://learn.microsoft.com/en-us/azure/foundry/guardrails/how-to-create-guardrails), [Foundry Traces와 Conversation](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-agent-setup#view-and-analyze-traces), [Application Insights Search·트랜잭션 타임라인](https://learn.microsoft.com/en-us/azure/azure-monitor/app/failures-performance-transactions#transaction-diagnostics-experience).
