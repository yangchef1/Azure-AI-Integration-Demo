# 구축 기록

시각은 KST다. 실제 실행한 일만 기록한다. 구독·테넌트 ID, 개인 이메일, 토큰, 연결 문자열과 응답 본문은 기록하지 않는다.

**운영 기한(2026-11-27 재확인):** 원본 데모 RG는 11월 26일 삭제 예정 시각이 지난 뒤에도 남아 있었다. 새 기한·예산과 승인된 Blob 경로가 정해지기 전에는 재배포하지 않는다. **마지막 기능 검증(11월 24일):** A–D, F의 APIM 연결 3개, H의 ACR 이미지, K의 모델 가드레일을 확인했다. E는 Blob 403으로 중단됐고 당시 KB·Toolbox·A/B 에이전트는 없었다. [실행 결과](scenario-results.md) · [평가 보고서](eval-report.md) · [재개 방법](runbook.md)

| 시각 | 단계 · 작업 | 결과 / 소요 | 실패 원인 · 조치 또는 다음 승인 |
|---|---|---|---|
| 2026-11-23 17:56–17:57 | A 사전점검: [계획](plan.md) §0·3·5·10, [첨부 지침](../copilot-instructions.md), 작업 공간, CLI 위치 확인 | 인프라 소스는 없었음. `az`, `azd`, Azure CLI에 포함된 Bicep 실행 파일 발견. 약 1분 | Basic, KC, APIM Basic v2 기준. 확정된 구독·예산·추론 경계·삭제 기한 값이 없어 대상 구독을 추정하지 않음 |
| 2026-11-23 17:57–18:00 | A 도구 확인: `az account show --query state`, `azd version`, `azd provision --help`, Bicep `--version`, Learn MCP 검색·원문 확인 | CLI 캐시 상태 `Enabled`, azd 1.29.0 (`--preview` 지원), Bicep 0.43.8. 읽기 전용. 약 3분 | `az version --query`의 하이픈 포함 필드 인용이 Windows에서 깨져 **버전 표시만 실패**. 대안: 필터 없이 `az version` 사용. 이 진단은 실제 구독 권한이나 배포 성공을 증명하지 않음. 로그인·업데이트·클라우드 변경 없음 |
| 2026-11-23 18:01 | 사용자 승인: **배포, 현재 Azure CLI 활성 구독**. `az version -o json`, `az account show` | CLI 2.93.0, AzureCloud/Enabled/사용자 로그인. 이전 버전 표시 문제 해소. 1분 미만 | 구독을 바꾸지 않음. 범위는 A, 권장 48시간안. 다른 구독·리전·SKU로 자동 전환하지 않음 |
| 18:01–18:04 | [azd 구성](../azure.yaml), [구독 진입점](../infra/main.bicep), [RG 리소스·역할](../infra/foundation.bicep), [환경변수 매핑](../infra/main.parameters.json) 작성. `bicep build infra\main.bicep --stdout` | 최초 컴파일 5.5초, azd 바인딩과 ARM 매개변수 일치. RG 예산(50/80/100%), KC Foundry/프로젝트/모델 2종, Search, Blob 컨테이너, LAW/App Insights, ACA 환경, ACR, APIM Basic v2, MI/RBAC 정의 | Search `hostingMode` 대소문자와 ACR stable API의 미지원 속성 경고 2건. `Default`로 정정하고 Basic ACR에 불필요한 `anonymousPullEnabled` 제거. Basic agent setup이므로 Cosmos/고객 Key Vault 제외. 앱 이미지·API·에이전트는 후속 단계 |
| 18:04 | `az group exists -n rg-cpsrag-demo`, `az cognitiveservices model list -l koreacentral` (활성 구독 명시) | RG 미존재(11.5초). 카탈로그 조회 14초: `gpt-5.4-mini:2026-03-17 / GlobalStandard`, `text-embedding-3-large:1 / Standard` 확인 | 카탈로그 표시는 **남은 쿼터 또는 신규 배포 성공의 증거 아님** |
| 18:04 | 예산 사전 점검: Cost Management의 구독 `query`(읽기 전용 POST, MonthToDate). 병렬 점검 구간 약 1분 | **HTTP 429**. 청구 통화 미확인. 금액·사용자 정보는 출력하지 않음 | 원인: Cost Management 요청 제한. **여기서 Azure 작업 중지. what-if·provision 미실행, 생성·변경·삭제 0건.** 재개 방법: 사용자 확인 후 `Retry-After`를 존중해 제한적으로 재시도하거나 포털에서 확인한 청구 통화와 그 단위의 승인 잔여액을 사용. 단가표의 USD를 구독 통화로 추정하지 않음 |

**중단 후 로컬 검증만 수행:** 두 경고를 정정한 템플릿을 `bicep build --stdout`으로 재컴파일했다(40.9초, 경고·오류 없음). 생성된 ARM에서 모델 2종, APIM `BasicV2`, 역할 할당 정의, azd 매개변수 매핑을 검증했다. 이 결과는 서비스 측 what-if·quota 검증을 대신하지 않는다.

### A 재개 시 확인 위치와 순서

- **지금:** Azure portal → **Subscriptions → 현재 CLI 구독 → Cost Management → Cost analysis**에서 범위·기간·표시 통화를 확인한다. 포털이 환산 통화를 표시하면 **Billing profile/Invoices**의 청구 통화와 대조한다. **Resource groups**에서 `rg-cpsrag-demo`는 아직 없어야 한다.
- **확인 후:** RG 미존재 재확인 → 청구 통화 단위 월 잔여액 및 48시간 비용 비교 → `notificationEmail`(예산 수신자/APIM publisher에 쓸 승인된 운영 메일), operator object ID, `delete-after`와 환경값 확정 → KC 모델 쿼터 및 RBAC 권한 확인 → 같은 매개변수로 `az deployment sub what-if` → 신규 생성만인지 검토한 뒤 승인 범위에서 `azd provision`. 알림은 과금 차단이나 자동 삭제가 아니다.
- **배포 후에만:** **Resource groups → rg-cpsrag-demo → Deployments**와 각 자원의 **Overview / Access control (IAM)**, **Cost Management → Budgets**, Foundry **Project → Models + endpoints**에서 배포 2개를 확인한다. B로 넘어가기 전에 실제 SKU·상태·소요시간을 이 로그에 추가한다.
- **나중에 연결할 역할:** APIM→목업 app role은 C/D에서, KB의 Search Index Data Reader 및 hosted 코드의 Monitoring Metrics Publisher는 실제 agent identity가 생긴 G/H에서 최소 범위로 할당한다. 익명 mock API나 임시 앱을 A에 배포하지 않는다.

Learn 근거: [Foundry Basic setup](https://learn.microsoft.com/en-us/azure/foundry/agents/environment-setup), [ARM Foundry 프로젝트](https://learn.microsoft.com/en-us/azure/templates/microsoft.cognitiveservices/2025-06-01/accounts/projects), [Budget 리소스](https://learn.microsoft.com/en-us/azure/templates/microsoft.consumption/2024-08-01/budgets), [azd 환경변수](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/manage-environment-variables), [MI 기반 트레이스](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-ingestion-entra-authentication), [ACA 환경 로그](https://learn.microsoft.com/en-us/azure/container-apps/log-options), [Azure 기본 제공 역할](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles).

## 2026-11-24 · A 인프라 배포 및 실환경 검증 완료

| 시각(KST) | 실행 | 결과 · 소요 | 실패와 조치 |
|---|---|---|---|
| 10:25–10:27 | 현재 CLI 구독에서 Cost Management `query`, 구독 budget, KC quota, RG·provider 상태 조회 | 청구 통화 **USD** 확인. 적용 가능한 필터 없는 USD 구독 월 예산 0개(잔여액 보장을 뜻하지 않음). 모델 가용 할당 단위: `gpt-5.4-mini / GlobalStandard` 1850, `text-embedding-3-large / Standard` 350. 대상 RG 없음 | 전날 HTTP 429 해소. 데모 전용 **USD 46/월 알림** 적용. `Microsoft.App`만 `NotRegistered`여서 `az provider register -n Microsoft.App` 실행(13초) 후 `Registered` 확인. RG 삭제와 별개인 구독 수준 변경 |
| 10:28–10:32 | [Deploy-StageA.ps1](../infra/Deploy-StageA.ps1)로 동일한 azd 바인딩·CLI 구독에 `az deployment sub what-if` 후 적용 직전 재확인 | `rg-cpsrag-demo` 안의 **Create 34**, 수정·삭제 0. 최초 preview 109초 | `azd provision`은 AzureCLICredential 오류로 종료. RG가 미생성이고 같은 사용자의 직접 ARM 인증이 유효함을 확인. CLI 재로그인·권한 상승 없이 같은 템플릿과 입력 사용 |
| 10:33–10:44 | `Deploy-StageA.ps1 -Mode Apply -Provisioner AzureCLI -VerifiedBillingCurrency USD` → `az deployment sub create` | 기반 리소스와 모델 2개 생성. `stage-a-foundation` ARM 실행 9분 43초. APIM Basic v2도 성공 | 계정의 자식인 모델 배포와 프로젝트 생성이 겹쳐 프로젝트만 `RequestConflict` 발생. 전체 재배포·RG 삭제 없이 실패 operation 분리. [project.bicep](../infra/project.bicep)을 분리하고 신규 배포에서는 모델 2개 완료 뒤 실행하도록 순서 수정·컴파일 검증 |
| 10:45–10:47 | RG의 리전·태그·삭제 기한을 검증한 후 `az deployment group what-if` 및 `create`로 `stage-a-project-recovery` 실행 | **프로젝트 1개 + 역할 4개만 Create**, 기존 수정·삭제 없음. 복구 ARM `Succeeded`(9.4초, what-if 포함 62초) | 최초 배포의 `Failed` 이력은 의도적으로 보존. Azure가 별도로 시도한 Application Insights Failure Anomalies 자동 규칙은 `MissingSubscriptionRegistration`으로 미생성. 요청한 예산 경보나 로그 라우팅과 다른 선택 기능이어서 추가 provider를 등록하지 않음 |
| 10:47–10:50 | [Test-StageA.ps1](../infra/Test-StageA.ps1)로 ARM GET, budget, 컨테이너·MI별 RBAC 확인. `-SyncAzd`로 로컬 환경 동기화 | **최종 검증 통과**(61초). 모델 두 배포 `Succeeded`, APIM `Succeeded`, Search Basic 1×1, ACA Consumption 환경, ACR Basic, LRS Storage, LAW와 App Insights, 비공개 컨테이너 3개, 역할 할당 15개, 예산 경보 3개 확인 | Search RP가 리전을 `Korea Central`로, ARM 목록이 `koreacentral`로 반환해 최초 검사에 거짓 실패. 공백·대소문자만 정규화하고 실제 태그·설정 전체 재검증. 구독/개인 정보는 로컬 azd 상태 밖으로 기록하지 않음 |

**A 체크포인트 — 포털에서 확인할 곳**

| 위치 | 확인할 실물 |
|---|---|
| Azure portal → **Resource groups → rg-cpsrag-demo → Overview / Deployments** | KC 리소스, 최초 배포 이력 및 `stage-a-project-recovery: Succeeded`. 포털이 만든 알림용 `global` Action Group은 지역 업무 데이터를 저장하는 자원이 아님 |
| [Microsoft Foundry](https://ai.azure.com/) → `ai-cpsrag-h6dgcod` → `design` → **Models + endpoints** | `design-chat` = `gpt-5.4-mini` 2026-03-17 Global Standard 1, `design-embedding` = `text-embedding-3-large` v1 Standard 1 |
| RG → `apim-cpsrag-h6dgcod`, `srch-cpsrag-h6dgcod`, `cae-cpsrag-h6dgcod`, `crcpsragh6dgcodnwg` → **Overview** | Basic v2 1 unit, Search Basic 1×1, Consumption 환경, Basic ACR. 이 시점에는 목업 API/컨테이너 앱 이미지 미배포 |
| `stcpsragh6dgcodnwg` → **Data storage → Containers** / 각 리소스 → **Access control (IAM)** | `active-simple`, `active-layout`, `mock-state`; MI·사용자별 지정 리소스/컨테이너 범위 역할 |
| `appi-cpsrag-h6dgcod` → **Properties** / `cae-cpsrag-h6dgcod` → **Diagnostic settings** | `log-cpsrag-h6dgcod` 연결 및 ACA 시스템 로그 목적지. 에이전트·APIM 요청 추적은 해당 후속 단계에서 검증 |
| RG → **Cost Management → Budgets** / **Tags** | `cpsrag-demo-monthly`: USD 46, 실제 비용 50/80/100% 알림. **`delete-after=2026-11-26T10:29:33+09:00`**. 자동 삭제·하드캡 아님 |

A 검증은 `infra\Test-StageA.ps1`로 클라우드 변경 없이 재실행한다. 정리 시 대상은 **`rg-cpsrag-demo` 하나**다. 삭제 전 사용자 확인 → RG 삭제 → RG 부재·잔존 권한·비용 지연 반영 확인. 현재 리소스는 후속 단계용으로 **유지 중**이다.

## 2026-11-24 · B 가상 문서

| 시각(KST) | 작업 | 실측 결과 / 실패와 조치 |
|---|---|---|
| 10:52–10:57 | `tools/corpus/assets.py`, `office.cjs`로 한국어 원본·표·스캔 도형 생성 | Word/Excel/PPT, OCR 전용 PDF 및 협력사 대조군 작성. Rev.D와 공지는 별도 폴더. 업무값은 모두 가상 |
| 10:57–11:10 | 인쇄판/구형 형식 변환 | Word COM이 240초 동안 첫 인쇄본을 생성하지 않아 **이 실행이 시작한 Word 프로세스만** 종료했다. 공식 배포처에서 서명을 검증한 LibreOffice 26.8.3.1을 세션 임시 경로에 관리 설치 이미지로 풀고 고립 프로필 사용. 이미지 추출 완료 전 실행은 실패해 완료 후 재시도 |
| 11:10–11:15 | `Convert-Office.ps1`, `check.py`, UTF-8 Office 스키마 검사, PPT 3장과 스캔 표 육안 확인 | 변환 215초. **원본 9개, 고정 인쇄본 4개, 각 3 MB 미만**. D02는 세 쪽 모두 텍스트/글꼴 0, 페이지당 이미지 1. D06/D07은 OLE WordDocument/Workbook 스트림 검증. D01C/D는 각각 p.3의 ≥6/≥8 mm, D03은 행 5·6·8 필수 확인. 최초 스키마 검사기의 CP949 오류는 UTF-8로 재검사해 3개 모두 통과 |

**B 확인 위치:** [파일별 인벤토리](data-inventory.md), [원본·파생본](../data/docs/), [인용용 쪽/해시](../data/manifests/documents.json). B는 로컬 단계라 포털에 업로드된 문서는 없다. E에서 `Storage account → Data storage → Containers`를 확인한다. D08은 **가시적인 비업무 표식**으로 대체했으며, 실제 공격 재현·탐지 점수를 주장하지 않는다.

## 2026-11-24 · C REST 목업

| 시각(KST) | 작업 | 결과 / 실패와 조치 |
|---|---|---|
| 11:05–11:17 | [FastAPI](../mock-api/app.py), [SQLite 스냅숏/승인 처리](../mock-api/store.py), [seed](../mock-api/seed.sql), ERP/PLM/승인자용 명세를 분리. `python -m unittest -v test_mock` | 5개 테스트 통과. 자료 수, 무인증 401, 사람 승인 누락·거절·만료·본문 변경·구판 거부, 멱등 등록을 검증. 승인 데이터는 임시 로컬 단위시험 전용이며 실제 사용자 승인 아님 |
| 11:16–11:18 | `az acr build` (목업 폴더만 전송) | 첫 명령은 Dockerfile 상대경로 불일치. 작업 위치를 `mock-api`로 고정해 재실행, `de1` 빌드 성공(35초), `cps-mock:6ef78c53898bac` |
| 11:18–11:23 | 단일 테넌트 데모 API 앱 등록+서비스 주체 생성(비밀·외부 API 권한·관리자 동의 없음). [Container App Bicep](../infra/mock-app.bicep) what-if 및 적용 | 정확히 `cps-mock` 1개 Create. 이미지 **digest** 고정, ACA Consumption 0–1 replica, REST만 제공. 실제 `/health` 200, 자격증명 없는 `/erp/materials/MAT-110` 401. azd 갱신 안내가 stderr로 나와 로컬 동기화가 실패처럼 표시되어 실제 상태를 GET으로 재확인 후 동기화 |

**C 확인 위치:** **Container Apps → cps-mock → Overview / Revisions and replicas** (`cps-mock--8e4j2hs`), **Container registries → crcpsragh6dgcodnwg → Repositories → cps-mock**, **Microsoft Entra ID → App registrations → cpsrag-demo-api-h6dgcod**. 공개 `/health`는 상태만 반환한다. 업무 경로는 이 데모 API 전용 audience·서명·테넌트·APIM MI object ID를 확인한다. 비밀은 보관하지 않는다. 종료 시 **이 데모 앱 등록 및 서비스 주체**는 RG 밖이므로 식별자를 대조한 뒤 별도 확인을 받아 정리한다.

## 2026-11-24 · D APIM — 실제 MCP 읽기 확인

| 시각(KST) | 작업 | 결과 / 실패와 조치 |
|---|---|---|
| 11:23–11:33 | [세 명세](../mock-api/specs/)에서 경로 접두사를 분리하여 ERP/PLM/사람 전용 API import. [APIM Bicep](../gateway/main.bicep)과 [정책](../gateway/auth.xml) 적용 | 빈 데모 APIM 범위에서만 변경. PLM **REST-backed MCP**: `plm-read`에 GET 3개, `plm-write`에 POST 1개. Entra audience, 호출자, 게이트웨이→백엔드 MI 검증 및 분당 60회 제한. `frontend/backend` × `request/response` 모두 **0 bytes**, 본문 접근 없음. 익명 ERP/MCP는 401 |
| 11:33–11:48 | 별도 **읽기만 허용한** 수동 ACA Job(`cps-mcp-read-check`, 시스템 MI·Azure RBAC 부여 없음)에서 MCP initialize/list/call | 목록 성공 후 BOM 근거 오류. 외부 MCP 진입점에선 호출자 토큰을 유지하고 실제 REST→ACA 시점에만 APIM MI로 바꾸도록 수정. 실제 등록된 operation ID 이름과 일치시킴. REST 경로도 503이므로 MCP 전송만의 문제가 아님 |
| 11:49–11:56 | 자격·본문을 출력하지 않는 오류 분류로 실패 분기 확인(ACR `de2`). ACA MI/대상 Storage 및 컨테이너 역할을 대조 | `CPS_STORE_FAILURE kind=HttpResponseError code=AuthorizationFailure`. MI와 정확한 `mock-state` 범위 역할은 일치. Storage는 **publicNetworkAccess Disabled, bypass None, private endpoint 0**. 방화벽·권한을 완화하지 않음 |
| 11:56–12:02 | 기존 가상 자재·도면·BOM만 이미지의 읽기 전용 SQLite 원장으로 분리. 승인/ECR 테이블은 그 원장에 없으며 계속 Blob 영속 저장 필수. 단위시험·재배포·실호출 | **테스트 6/6**, ACR `de3`, `cps-mock:5f3431444f788a` digest로 배포, `/health` 200·무인증 업무 API 401. `cps-mcp-read-check-cvjfn89` **Succeeded**(관찰 85초): REST BOM 200/2행, `tools/list`=`getBom,getDrawingRevisions,getEcr`, `tools/call(getBom,DR-410,C)` 실제 `MAT-110,MAT-310` 수신. ECR 쓰기·승인자 흉내·라이브 영속성 성공 주장은 없음 |

**D 확인 위치:** **API Management → apim-cpsrag-h6dgcod → APIs / MCP Servers → plm-read 또는 plm-write → Tools**. **Container Apps Jobs → cps-mcp-read-check → Execution history**에서 위 실행 확인. APIM의 **All APIs → Settings → Application Insights**에서 Frontend Response 로깅 0 bytes 확인. 읽기 확인용 Job은 Manual이며 주기 실행이 없다. Azure Portal에 표시되는 서버 이름과 API resource ID(`cps-plm-read/write`)는 다를 수 있다.

근거: [REST API를 MCP로 노출](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server), [MCP 관리 REST/Bicep와 operationId](https://learn.microsoft.com/en-us/azure/api-management/manage-mcp-servers-rest-api), [MI 기반 App Insights](https://learn.microsoft.com/en-us/azure/api-management/api-management-howto-app-insights).

## 2026-11-24 · E 승인된 네트워크 경로 필요

- **11:58–12:05 KST, 읽기 전용:** 현재 사용자로 `az storage blob list --auth-mode login` 거부. [baseline.py](../ingestion/baseline.py) `verify-local`은 7개 해시/입력 경로 통과, `verify-access`는 **HTTP 403 `StorageErrorCode.AUTHORIZATION_FAILURE`**로 안전하게 중단. 업로드 0건. Search MI에도 같은 네트워크 경로가 필요하며, indexer가 실행되어 실패한 것으로 집계하지 않았다.
- [파일별 상태](index-results.md): 기준선 7개 업로드/색인 미실행, Rev.D 및 공지 2개 의도적 분리. 실제 청크 수는 **미측정**이다. Storage 정책 상태의 Audit/Modify 기록만으로 어느 조직 정책이 현재 값을 설정했는지는 단정하지 않는다.
- **다음 승인:** uploader→Blob, Search indexer→Blob, ACA→`mock-state`의 승인된 경로를 네트워크 관리자가 지정해야 한다. 현재 계정을 전체 네트워크에 개방하거나 자격증명/다른 저장소로 우회하지 않는다. PE/네트워크·티어 변경이 필요하면 원래 범위 및 예산 밖이므로 별도 설계·승인 후 진행한다. APIM은 읽기 실호출에 성공했으므로 목업 직접 MCP 전환은 필요하지 않으며 Blob 문제도 해결하지 못한다.
- **아직 없는 결과:** KB, Toolbox, A/B 에이전트, S1–S9의 에이전트 결과·G01–25 배치 평가·Rev.D 교체. 라이브 ECR은 승인자가 지정되지 않았고 영속 저장 경로도 차단되어 등록하지 않았다. E 이후 단계는 네트워크 결정 전 진행하지 않았다.

## 2026-11-24 · 네트워크 경로와 독립적인 후속 구현

| 시각(KST) | 단계 · 실제 작업 | 결과 / 소요 / 실패와 조치 |
|---|---|---|
| 12:06–12:25 | E/F/G: Learn MCP 원문 및 설치된 SDK와 대조해 [검색 파이프라인](../ingestion/search_pipeline.py), [Toolbox·A/B 후보 정의](../agents/configure.py), [에이전트 지시문](../agents/instructions.ko.txt) 작성 | 로컬 `render`로 7개 Search 정의 및 SDK의 MCP 3개 + ERP OpenAPI 직렬화 확인. 업로드한 **실제** 파일 해시, 인덱서 결과, 실제 페이지별 OCR/셀 매핑이 없으면 생성 경로가 중단되도록 구성. 등록된 KB나 도구 탐색 결과로 간주하지 않음 |
| 12:10–12:30 | H: 격리 Python 환경에 MAF 복원, [B 구현](../agents/hosted-b/server.py)의 허용 도구·승인 메타데이터·엔드포인트 검증 | `pip check` 정상, 실제 MAF 클래스 생성 및 회귀시험 3개 통과. `az acr build` **`de4` 성공(87초)**, `cps-agent-b:447669ea75b746`. 배포용 digest `sha256:94fb22b5316ad1d845780b63d24ac53b339f9e0063427823ce70d4bbfa04e6e6` 재조회 일치. **이미지만 생성**, hosted agent·세션은 없음 |
| 12:25–12:48 | I/J/K: [레거시 노트북](../notebooks/legacy_call.ipynb), [골든셋](../evals/golden.jsonl), [batch](../evals/batch.py), C/D [교체 및 복원](../ingestion/revision.py) 작성 | 노트북 기본 OFF 상태에서 전체 8셀 중 코드 셀 실행, 인증·호출·쓰기 0건. G01–G25 근거 페이지와 phase 확인. `inspect --to D/C`에서 각각 7개 활성 목록 중 1개만 교체. **라이브** Rev.D 업로드·재색인·임의 ECR 승인은 하지 않음 |
| 12:48–13:04 | F: 데모 `design` 프로젝트에 APIM 연결 생성·read-back | `cps-erp`는 `OpenAPI / ProjectManagedIdentity`. `azd 1.29.0`과 Foundry 확장 간 gRPC `Unimplemented`로 PLM 생성 중단. 공식 배포본 SHA-256·Microsoft 서명 검증 후 **세션 한정 azd 1.39.1**로 재시도. Learn의 CLI `agentic-identity`가 반환하는 실제 ARM 판별값 `AgenticIdentityToken`을 확인·반영. `cps-plm-read`, `cps-plm-write`의 **RemoteTool·다른 URL·같은 전용 audience** 확인, 마지막 생성 및 재검증 77초. 다른 자격증명, 강제 덮어쓰기, 테넌트 권한 확대 없음 |
| 12:48–12:58 | K: [보호 정책 구성](../ops/shields.py)으로 현행 `Microsoft.DefaultV2` 11개 필터와 KC 카탈로그 조회. 복사본 `cps-design-shields`에 `Indirect Attack` Prompt 차단 하나만 추가 | 첫 바인딩 what-if에 `currentCapacity=1` 삭제가 나타나 중단. 검증된 현재·설정 용량을 모두 1로 보존한 Bicep으로 재시도. **정책 이름만** 바뀌는 what-if 이후 적용·GET 검증(115초). 11개 설정 동일, 직접·간접 차단 ON, `design-chat` 모델/버전/SKU·용량 불변 |
| 13:06–13:10 | E/G/H 재검증 및 로컬 회귀 | 실제 이름으로 조회한 KB `cps-design-kb`, Toolbox `cps-design-tools`, A/B 에이전트 모두 `NotFound`. Entra Blob `verify-access` **HTTP 403** 지속. OCR 검증이 공백 제거 때문에 인접한 영숫자를 합치는 거짓 실패를 수정. 교정 후 통합 계약 **12/12**, MAF **3/3**, 목업 **6/6** 통과. 실제 에이전트 품질 시험과 구분 |
| 13:15 | K: [정상 대조군 전용 실행기](../ops/benign_controls.py)로 모델에 가상 질문과 가시적 공지 1건씩, 도구 없이 전송 | 2/2 정상 종료. 식별자 반환 및 직접/간접 `detected=false, filtered=false` 모두 관측. 7.625초/1.875초, 합산 입력 185·출력 82 tokens. **긍정 공격 사례·에이전트별 S8 검증이 아님** |

**남은 승인 경계:** 기존 Storage 방화벽과 기본 정책, SKU, 리전은 변경하지 않았다. 업로더·Search·목업의 승인된 데이터 경로가 필요하다. S5는 추가로 지정된 사람 승인과 위임 경로가 필요하다. A/B 실험의 관측치는 **0/50**이고 결과가 없는 지표는 N/A이다. Azure 리소스는 유지 중이며 2026-11-26 10:29 KST 이전에 운영자가 연장 또는 삭제를 결정한다.

검증 근거: [Layout 출력·페이지](https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-document-intelligence-layout), [Blob 원본](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-blob), [기존 인덱스 원본](https://learn.microsoft.com/en-us/azure/search/agentic-knowledge-source-how-to-search-index), [Foundry 도구 인증](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/tool-authentication), [MAF Toolbox 승인](https://learn.microsoft.com/en-us/agent-framework/integrations/by-component/tools/foundry-toolbox), [호스티드 배포](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent), [문서 구획 및 가드레일](https://learn.microsoft.com/en-us/azure/foundry/guardrails/how-to-create-guardrails#document-embedding-in-prompts).

## 2026-11-24 · 포털 육안 점검표

15:59–16:16 KST(약 17분). `az resource list`, ARM·Search·Foundry의 읽기 전용 조회와 Learn MCP를 사용해 [포털 점검표](./portal-check.md)를 작성했다. Search의 6개 목록은 각 0개, Toolbox·A·B는 404, 평가 정의는 0개였다. 일부 SDK 조회에서 CLI 토큰 획득 시간이 초과되어 Foundry 메타데이터와 로그는 별도로 재조회했다. APIM 전역 정책 XML은 이번에 직접 읽지 못해 배포 정의를 기대값으로 표시했다. 연결된 workspace에서는 KQL 2개가 모두 성공했고 12:01 KST의 APIM 단독 시험에서 HTTP 요청 6건을 확인했다. 표 38개 리소스 점검 행과 S4/S5 포털별 4개 행은 모두 같은 6열이며 결과 칸은 비어 있다. Azure 변경·에이전트 호출·ECR 등록은 없었다.

## 2026-11-24 · 재현·고객 설명 문서 인계

16:26–16:55 KST(약 29분). 계획·배포 로그·점검표를 기준으로 [포털 가이드](./portal-guide.md), [코드 가이드](./code-guide.md), [포털/코드 비교](./portal-vs-code.md), [고객 구조 차이](./customer-gap.md), [용어 한 장](./domain-primer.md), [데모 대본](./demo-script.md), [재현 체크리스트](./repro-checklist.md)를 작성했다. 사용자 직접 확인란은 **0/42 입력**으로 그대로 보존했다. 지정되지 않은 데모 시간은 15분 기본안으로 표시했다.

`Export-PortalTemplates.ps1`로 포털에 로드할 RG 스코프 ARM 파일 3개를 **로컬** 컴파일했다. 독립 재컴파일 결과와 JSON 구조를 대조했고, 기반 템플릿의 KC·태그·Storage public access Disabled 차이도 확인했다. 새 접두사 바인딩 예제를 임시 복사본에서 실행해 오프라인 계약 테스트 12/12를 통과했다. 포털 15개 장의 필수 항목, 대본 6구간 합계·각 두 줄, 체크리스트 18개, 문서 내부 파일 링크 및 공식 Learn 페이지 66개의 접근성을 확인했다. 새 구독/RG 배포·Azure 설정 변경·모델 호출·ECR 등록·삭제는 하지 않았다.

## 2026-11-27 · 푸시 후 운영 상태 확인

- **18:04 KST부터 읽기 전용 확인:** `az group exists/show`, `az resource list`, `az storage account show`로 원본 `rg-cpsrag-demo`와 APIM Basic v2·Search Basic·ACR Basic이 남아 있음을 확인했다. `delete-after=2026-11-26T10:29:33+09:00`은 지났다. 비용은 RG 범위의 월 누적 반영액만 확인했으며, 실제 청구 금액은 공개 기록에 싣지 않는다.
- Storage는 여전히 `Public network access: Disabled`, 승인된 Private Endpoint는 0개였다. **이번 점검에서는 데이터 평면을 다시 호출하지 않았다.** 403은 11월 24일의 실측 결과다. 새 기한·비용 또는 삭제 승인이 없어 기한 연장, 네트워크 변경, 에이전트 실행, ECR 등록, 삭제 모두 하지 않았다.
- [통합 데모 게시용 원고](demo-overview.md)는 저장소에 있다. 지정된 Loop 페이지를 다시 열었으나 편집 세션에서 Microsoft 365 로그인이 필요했다. Loop에 게시된 것으로 기록하지 않는다.
