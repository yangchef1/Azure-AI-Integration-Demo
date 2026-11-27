# 설계 지식 에이전트 L300 포털 가이드

**대상:** Azure 리소스·Entra ID·REST를 아는 운영자가 기존 데모와 분리된 **`rg-[prefix]-repro`**를 만드는 절차다. 기존 데모를 재배포하는 절차가 아니다. 메뉴는 [Azure portal](https://portal.azure.com/)과 [Foundry portal](https://ai.azure.com/)의 **New Foundry**, 영어 UI 기준이다.

**무엇이 확인됐나:** [계획](./plan.md)은 설계, [배포 로그](./deploy-log.md)는 실측, [포털 점검표](./portal-check.md)는 2026-11-24 16시 조회값과 육안 확인란이다. 작성 시 **사용자 확인 결과는 42행 모두 빈칸**이어서 직접 확인했다고 간주하지 않았다. 원본에서는 A–D, APIM project connection 3개, B의 이미지와 모델 보호 정책이 실재한다. Storage가 `Disabled`/PE 0인 상태에서 Blob은 403, Search 개체 0, KB·Toolbox·에이전트 A/B 없음, 평가는 0/50 **미실행**이다.

**포털만 사용하는 방법:** 아래에 제공하는 세 ARM JSON은 터미널을 열지 않고 새 RG에 올릴 수 있다. 문서·명세·정책은 링크된 파일을 그대로 사용한다. 이미지 빌드, KC의 Layout 마법사 대체, 실제 셀/쪽 검증, MAF 코드, 승인·평가 하네스는 버튼으로 생성할 수 없다. 이 지점은 **코드 인계**로 표시했다. Cloud Shell을 무코드 포털 기능으로 계산하지 않는다. 표시가 불확실한 버튼은 **경로 확인 필요**로 표시했으며, 보이지 않는 기능을 추측해 대체하지 않는다.

**출시 상태 읽기:** `(Preview)`는 해당 기능/표면에만 적용한다. `(Preview)*`는 [계획의 표기 원칙](./plan.md)에 따라 인용한 Learn에서 **그 세부 기능**의 GA 선언을 특정하지 못했다는 뜻이다. 범용 자원 설정이나 우리 코드 자체는 ‘해당 없음’으로 적었다. 장별 Learn은 공식 문서다.

**읽는 순서:** 처음 설명할 때는 [용어 한 장](./domain-primer.md) → [15분 대본](./demo-script.md), 직접 구축할 때는 [재현 체크리스트](./repro-checklist.md) → 이 가이드 → [코드 인계](./code-guide.md). 선택이 필요한 부분은 [포털/코드 및 A/B 비교](./portal-vs-code.md)와 [고객 구조 차이](./customer-gap.md)를 본다.

## 0. 개요·아키텍처·고객 목표와 비교

**목적:** 기준서 근거, 현행 도면/BOM, ERP 대체 후보를 한 답으로 연결하고 사람 승인 후에만 ECR을 등록한다. **사전 조건:** 가상 데이터 사용, 추론 허용 지리권, 임시 예산과 기한을 승인받는다.

```mermaid
flowchart LR
    N["사내 포털 역할 노트북 / 검토자"] --> A["A · Foundry prompt"]
    N --> B["B · MAF / Foundry hosted"]
    A --> T["한 프로젝트 · 같은 Toolbox 버전"]
    B --> T
    A --> M["Foundry 모델 배포"]
    B --> M
    F["가상 원본 7개 · Blob"] --> P["minimal · 관리형 원본"]
    F --> L["Layout · 직접 관리 인덱스 원본"]
    P --> K["Foundry IQ KB 1개"]
    L --> K
    T --> K
    T --> R["APIM · ERP OpenAPI / PLM MCP"]
    N -->|"사람 전용 승인 REST"| R
    R --> C["Container Apps · FastAPI / SQLite"]
    C --> S["Blob · 승인/등록 스냅숏"]
    R -.-> O["Application Insights / Log Analytics"]
    A -.-> O
    B -.-> O
```

1. `Azure → Directories + subscriptions`에서 재현용 구독을 선택한다. `Foundry → project selector`에서 원본 `design`을 편집 중이지 않은지 본다.
2. 다음 경계를 팀과 확인한다. **고객 목표**는 모델 요청도 APIM→PE, 에이전트는 AKS, 네트워크는 Hub & Spoke다. **데모 설계**는 모델 직접 호출, 기간계만 APIM, A/B는 Foundry에서 실행한다. 그림은 완성 목표이지 현재 배포의 실황이 아니다.
3. 새 이름을 기록한다. `[prefix]`는 예: `rplab01`(소문자 영문으로 시작하는 영숫자 3–8자). RG `rg-rplab01-repro`, 프로젝트 `design`. 전역 고유 이름인 Foundry 계정·Storage·ACR·Search·APIM은 **새 값**을 쓴다. 같은 이름 `design-chat`은 *해당 새 계정 안*에서만 재사용한다.

**설정값과 이유:** KC 우선, 데모 환경 48시간 기준 예산 예시 USD 46(세전 추정, 자동 차단 아님). **확인:** 새 구독·RG·owner·기한과 데이터 경계가 [체크리스트](./repro-checklist.md)에 쓰여 있다. **자주 막히는 점:** KC 리소스와 한국 내 추론을 동일시하거나 이미지/소스를 실행 중인 에이전트로 오인한다. **상태:** 그림은 설계도; 제품 상태는 아래 장에서 분리한다.  
**Learn:** [Foundry 구성과 경계](https://learn.microsoft.com/en-us/azure/foundry/concepts/architecture) · [새 포털의 메뉴](https://learn.microsoft.com/en-us/azure/foundry/how-to/navigate-from-classic). [고객 이관 상세](./customer-gap.md)

## 1. 리소스 그룹·Foundry 기반

**목적:** 신규 Azure 자원과 비용을 전용 RG에서 추적한다(Entra 등록은 테넌트 범위). **사전 조건:** 구독의 리소스 생성 권한, 필요한 역할을 할당할 권한, Budget 작성 권한, 등록된 공급자. `Subscriptions → Resource providers`에서 `Microsoft.CognitiveServices`, `Microsoft.Search`, `Microsoft.Storage`, `Microsoft.ContainerRegistry`, `Microsoft.App`, `Microsoft.ApiManagement`, `Microsoft.Insights`, `Microsoft.OperationalInsights`, `Microsoft.ManagedIdentity`, `Microsoft.Consumption`을 확인한다. 등록 변경도 승인 대상이다.

1. `Azure → Resource groups → Create`: 새 구독, `rg-[prefix]-repro`, `Korea Central`. `Tags`: `azd-env-name=[prefix]`, `owner=<담당 별칭>`, `purpose=demo`, `delete-after=<미래 KST ISO 일시>`. 원본의 날짜·메일·Object ID를 복사하지 않는다.
2. **권장 경로 — 포털 양식 하나로 기반 재현:** 새 RG 생성 후 포털 상단 검색 `Deploy a custom template → Build your own template in the editor → Load file`에서 [foundation.json](./portal-assets/foundation.json)을 선택 → `Save`. 배포 범위에 **방금 만든 RG**를 직접 선택한다. RG 스코프 템플릿이지 구독 전체 배포가 아니다.
3. 양식 값: `prefix`/`tags`는 위 RG의 값(기본값이 해석되지 않으면 직접 입력), `location=koreacentral`, `operatorId`=재현 운영자 **사용자 Object ID**(`Microsoft Entra ID → Users → 해당 사용자 → Overview`), `notificationEmail`=승인된 알림 수신자, `chatSku=GlobalStandard`(승인 시), `budgetAmount=46`(USD·승인 잔여액 충족 시), `budgetStartUtc`=해당 월 1일 00:00 UTC. 기한·통화가 다르면 견적을 다시 확정한다. `Review + create`에서 리전·scope·자원·비용을 확인하고 승인 후 `Create`.
4. 이 템플릿은 **모델 2개도 함께** 배포한다. Foundry `AIServices` S0·project `design`(Basic), Search Basic 1×1, StorageV2 Hot/LRS·컨테이너 3개, ACR Basic, ACA Consumption 환경·목업 MI, APIM Basic v2 1 unit, LAW·App Insights·예산과 RBAC를 생성한다. 이름은 `[prefix]`와 **새 RG ID**에서 계산하므로 `RG → Deployments → 해당 배포 → Outputs`와 `Overview`의 실제 이름을 사용한다. JSON은 Storage public network access를 명시적으로 `Disabled`로 둔다. **§3에서 승인된 접근 경로 준비 전에는 앱의 영속 쓰기·수집 불가**다.
5. **개별 폼으로 만드는 경우에만:** `Foundry → project selector → Create new project → Advanced options`에서 새 RG·KC·새 Foundry 계정·`design`을 선택한다. Hub/classic 프로젝트를 고르지 않는다. `Azure → <계정> → Identity`에서 시스템 MI, 프로젝트에도 별도 시스템 MI를 확인한다. §2–§6의 자원을 직접 만든다. **동일 RG에서 템플릿과 개별 생성을 중복 실행하지 않는다.**

**개별 폼 경로 대조표** — 모두 같은 구독·새 RG·KC·태그를 선택한다. 아래의 논리적 이름과 §5/6 JSON의 자동 명명 규칙을 섞지 않는다. 자동 명명과 다른 이름을 선택하면 이후도 개별 폼을 쓰거나 개발자에게 정확한 매핑을 인계한다.

| Azure 메뉴 | 필수 입력과 후속 설정 |
|---|---|
| `Log Analytics workspaces → Create` → `Application Insights → Create` | 새 workspace 하나를 먼저 생성하고 Application Insights의 Workspace로 지정. 데모 LAW 보존 30일, 일일 수집 cap 0.25 GB. App Insights 로컬 인증 금지 |
| `Storage accounts → Create` → `Data storage → Containers` | StorageV2, LRS/Hot, HTTPS only·TLS 1.2, anonymous/shared key 금지. `Networking`에서 승인받지 않은 공개 접근은 Disabled. §3의 private 컨테이너 3개 |
| `Azure AI Search → Create` → `Identity`, `Settings → Keys` | Basic 1×1, system-assigned MI On, 데이터 API는 RBAC(키 인증 끔), semantic ranker Free로 시작. 승인된 인덱서 경로 확인 |
| `Container registries → Create`; `Managed Identities → Create` | ACR Basic, admin user Off. 별도 user-assigned MI를 목업 전용으로 생성하고 ACR/`mock-state`에만 지정 역할 |
| `Container Apps → Create → Basics`에서 새 환경 선택/생성 | Consumption workload profile, region KC. 환경의 로그 목적지는 Azure Monitor, `Diagnostic settings`에서 `ContainerAppSystemLogs` → 새 workspace. 실제 앱·이미지 설정은 §5 |
| `API Management services → Create` → `Identity` | 이름·조직명·승인된 게시자 메일, Basic v2 1 unit, system-assigned MI On. 전용 새 인스턴스인지 확인 |
| `Resource groups → <새 RG> → Cost Management → Budgets → Add` | 월 주기, 승인된 청구 통화·한도, Actual 50/80/100%와 운영 알림 수신자 |

| 역할을 받는 주체 | 새 리소스에서의 최소 할당 (`Access control (IAM) → Add role assignment`) |
|---|---|
| 운영자 사용자 | project `Foundry User`; Search `Search Service Contributor` + `Search Index Data Contributor`; 두 입력 컨테이너 `Storage Blob Data Contributor` |
| Search 시스템 MI | 두 입력 컨테이너 `Storage Blob Data Reader`; Foundry 계정 `Cognitive Services User`(스킬 청구) + `Cognitive Services OpenAI User`(임베딩) |
| Foundry project MI | 계정 `Cognitive Services OpenAI User`, ACR `AcrPull`, App Insights `Monitoring Metrics Publisher` |
| 목업 user-assigned MI / APIM 시스템 MI | 목업 MI: ACR `AcrPull`, **`mock-state`만** Blob Data Contributor. APIM MI: App Insights `Monitoring Metrics Publisher`; 업무 API는 별도 audience·OID 검사 |
| 나중에 생기는 A/B agent identity | 후보가 실제 생성된 후 해당 Search의 `Search Index Data Reader`, Toolbox 프로젝트의 `Foundry User`, 모델 호출 최소권한; B 코드 trace용 publisher. 최종 사용자는 필요한 endpoint 소비 권한만 |

**설정값과 이유:** Basic은 대화 상태를 플랫폼이 관리하므로 데모에는 BYO Cosmos DB·고객 Key Vault 불필요. Search·업무 Blob은 여전히 별도다. **확인:** `RG → Deployments` 결과, `Foundry → Manage → Project details`, `Cost Management → Budgets`의 실제비용 50/80/100% 알림. **자주 막히는 점:** 계정의 프로젝트 생성과 모델 변경을 병행하면 `RequestConflict`가 난다. 완료를 기다리고 누락된 개체만 확인한다. 역할 전파 전 반복 생성하지 않는다. **상태:** Agent core GA; 조직 정책/권한은 별도.  
**Learn:** [포털 템플릿 배포](https://learn.microsoft.com/en-us/azure/azure-resource-manager/templates/deploy-portal) · [프로젝트 생성](https://learn.microsoft.com/en-us/azure/foundry/tutorials/quickstart-create-foundry-resources) · [Basic/Standard](https://learn.microsoft.com/en-us/azure/foundry/agents/environment-setup) · [IAM 역할 할당](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal).

## 2. 모델 배포

**목적:** A/B와 문서에 쓸 채팅·임베딩 배포를 분리한다. **사전 조건:** `Manage → Quota`에서 KC 해당 *모델 버전과 배포 유형*의 여유를 확인한다.

1. `Foundry → Build → Models`에서 §1이 만든 배포가 있으면 **검사만** 한다. 개별 생성 시 모델 카탈로그에서 아래 **정확한 모델**을 선택 → `Deploy` → 기본 추천값을 그대로 수락하지 말고 사용자 지정 설정을 연다(버튼 이름이 다르면 **경로 확인 필요**).
2. 채팅: `design-chat` / `gpt-5.4-mini` / `2026-03-17` / `Global Standard` / capacity `1` 단위 / 버전 자동 교체 없음. 완료 후 임베딩: `design-embedding` / `text-embedding-3-large` / 버전 `1` / **지역 Standard** / capacity `1`. capacity는 SKU 할당 단위이지 요청 1건을 뜻하지 않는다.
3. `Build → Models → <배포>`에서 이름·버전·SKU·`Succeeded`와 실제 계정을 적는다. 이후 API에는 모델 카탈로그 이름이 아니라 **배포명**을 사용한다.

**설정값과 이유:** 채팅 모델은 KC와 모델별 표 모두에서 IQ·MCP·OpenAPI가 지원되는 교집합. Global Standard는 국외 추론 가능. 국내 처리 요구면 그대로 배포하지 말고 지리권/지역 PTU·용량·비용을 재검토한다. **확인:** 두 배포가 다 보이며 임베딩에 `GlobalStandard`가 선택되지 않았다. **자주 막히는 점:** 429/용량 부족, 버전 종료, UI 기본 리전. 모델/SKU를 몰래 대체하지 않는다. **상태:** 지정 채팅 모델 GA; 모델 GA는 도구별 GA를 뜻하지 않음.  
**Learn:** [도구 × 리전 × 모델](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions#tool-support-by-region-and-model) · [KC 배포표](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability) · [처리 위치](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types).

## 3. Storage·문서

**목적:** 포털 원본과 Layout 입력을 섞지 않고 **C 기준선 7개만** 넣는다. **사전 조건:** [인벤토리](./data-inventory.md)와 [SHA-256/페이지 manifest](../data/manifests/documents.json), 승인된 업로더·indexer·목업의 네트워크 경로.

1. `Azure → Storage accounts → <새 계정> → Configuration / Networking`에서 GPv2 Hot/LRS, HTTPS/TLS 1.2+, 익명 Blob·Shared Key 금지, Entra 인증을 확인한다. 기본 재현본은 public access Disabled다. `Data storage → Containers`에 `active-simple`, `active-layout`, `mock-state`가 없으면 private으로 만든다.
2. 승인된 업로더 위치에서 `Containers → active-simple → Upload`: `PLM-GUIDE_A.pptx`, `ARCHIVE_A.doc`, `FORMMAP_A.xls`. `active-layout`에는 **PDF만**: `DG-LBL-01_C.pdf`, `STD-F42_A_scan.pdf`, `CHK-LBL_B.pdf`, `WI-READ_B_scan.pdf`. 폴더 없이 정확한 파일명. `mock-state`에 문서를 넣지 않는다.
3. 각 Blob의 `Properties / Metadata`(세부 메뉴가 다르면 **경로 확인 필요**)에 manifest의 `id → doc_id`, `revision`, **`input_sha256 → sha256`**을 기록한다. `Download`로 승인된 위치에 되읽어 해시 대조하거나 [코드 가이드](./code-guide.md)의 `verify-uploaded`로 확인한다. 같은 내용을 DOCX와 PDF 양쪽에서 두 번 수집하지 않는다.
4. `holdout`의 D와 `quarantine`의 D08은 입력 컨테이너 밖에 둔다. 문서마다 `가상 데이터`와 Rev·인쇄 쪽을 연다. D02는 이미지 전용, D04는 Word 안에 스캔 그림, D03은 병합 제목·3시트다.

**설정값과 이유:** `.doc/.xls`는 Blob 기본 파서의 텍스트 대상이지만 Layout 입력 형식이 아니다. Office 내 이미지는 DI가 직접 읽지 못하고 XLSX의 셀 텍스트는 표 분석이 아니므로 인쇄 PDF+셀 매핑을 쓴다. **확인:** 3+4개, 파일당 3 MB 이하, 해시 일치. **자주 막히는 점:** 컨테이너가 포털에 보이는 것은 데이터 접근 성공이 아니다. 403이면 RBAC와 네트워크를 각각 확인하고 중단한다. 사설 수집 재설계/상위 SKU는 별도 승인이지 ‘모든 네트워크 허용’이 답이 아니다. **상태:** 저장 설정 자체에 별도 Preview 의존 없음.  
**Learn:** [Entra로 Blob 접근](https://learn.microsoft.com/en-us/azure/storage/blobs/authorize-access-azure-active-directory) · [Blob 파싱 형식](https://learn.microsoft.com/en-us/azure/search/search-how-to-index-azure-blob-storage#supported-document-formats) · [DI Office 한계](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout?view=doc-intel-4.0.0).

## 4. AI Search·Foundry IQ — KC 포털의 경계

**목적:** 한 Search의 **두 지식 원본**에서 인용 가능한 **KB 하나**를 만든다. **사전 조건:** 실제 업로드 검증, Search Basic 1 replica × 1 partition(공개 경로 승인 시의 예산 기준), 시스템 MI·semantic ranker·§1의 데이터 역할, DI·embedding 접근.

1. `Azure → <새 Search> → Agentic retrieval → Knowledge sources → Add knowledge source → Azure blob (Indexed)`. 이름 `cps-simple`, 컨테이너 `active-simple`, `Authenticate using managed identity → System-assigned`, 추출 `minimal`. `Enable text vectorization → Add vectorizer → Microsoft Foundry → design-embedding → System assigned identity`. 생성 후 `Search management → Indexers`에서 생성된 indexer의 **실제** 이름과 `Execution history`를 확인한다.
2. **KC에서 포털 `Import data`의 Document Layout 마법사는 지원되지 않는다.** 스킬 Learn 표는 `East US, West Europe 2, North Central US`라고 표기한다(원문 표기). KC 전체에서 Layout이 불가한 것은 아니다. **코드 인계:** [search_pipeline.py](../ingestion/search_pipeline.py)로 `active-layout → cps-layout-blob → cps-layout-skill / cps-layout-indexer → cps-layout-v1`. DI v4, `outputFormat=text`, `locationMetadata.pageNumber`, `#Microsoft.Azure.Search.AIServicesByIdentity`+Foundry `subdomainUrl`로 **Search MI 과금**. 키 방식의 동일 리전 조건과 혼동하지 않는다.
3. `Search management → Indexes / Indexers / Skillsets`에서 데이터와 실행 상태 확인. 문서별 청크·해시·Rev·물리 페이지, D02의 `42.0 ± 0.5 mm`, D03의 `출고점검!A5:D8`, D04 그림의 `T7`이 맞아야 한다. 이 게이트는 [코드 가이드](./code-guide.md)의 `publish`가 수행한다. 단순 `Succeeded`만으로 문서 7개의 정확성을 주장하지 않는다.
4. **한 경로만 선택:** 코드가 `publish`했으면 포털은 확인만 한다. 수동 구성 시 `Agentic retrieval → Knowledge sources → Add knowledge source`에서 기존 Search index를 선택, 이름 `cps-layout`, 같은 서비스의 `cps-layout-v1`와 `cps-semantic`을 지정한다. `sourceDataFields`에 문서/Rev·조항·페이지·시트·셀·내용을 반환해야 한다. UI에서 설정할 수 없으면 생성하지 말고 코드로 넘긴다.
5. `Agentic retrieval → Knowledge bases → Add knowledge base`: `cps-design-kb`, 원본 `cps-simple`+`cps-layout`. 이 데모는 **추출형 `extractiveData`, retrieval reasoning effort `minimal`, KB용 chat planner 없음**이다. 포털 quickstart의 ‘모델 추가’ 예시는 다른 구성이다. 이 조합을 입력할 수 없는 포털 버전이면 GA REST `2026-10-01`로 생성하고 포털에서 연다. `retrieve` 응답이 두 원본의 실제 근거를 반환하는지 검증한다.

**설정값과 이유:** Blob의 `contentExtractionMode=minimal`은 **수집**, KB의 `minimal`은 **검색** 설정이다. Blob `standard`는 Layout이 아니라 **Content Understanding**을 써서 구조를 읽는다. KC는 CU 목록에 없으므로 KC 내부 대안이 아니다. 해외 CU 실험은 별도 승인한다. **확인:** 같은 Search에 KB 1개·원본 2개와 검수된 청크. **자주 막히는 점:** Search→Blob outbound와 사용자→Search inbound는 별개다. 관리형 Blob private ingestion은 Dedicated S2/S3/L1/L2 조건 확인; 48시간 S2 1 unit만 약 USD 64.51(기존 예산 초과). 스킬 무료 처리량을 보장으로 보지 않는다. **상태:** Layout 스킬/해당 검색 REST 계약 GA, **포털 agentic retrieval (Preview)**; 포털과 API 버전 동일성 미보장.  
**Learn:** [포털 원본·KB](https://learn.microsoft.com/en-us/azure/search/get-started-portal-agentic-retrieval) · [Layout 리전/스킬](https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-document-intelligence-layout) · [키 없는 과금](https://learn.microsoft.com/en-us/azure/search/cognitive-search-attach-cognitive-services#bill-through-a-keyless-connection) · [CU 리전](https://learn.microsoft.com/en-us/azure/ai-services/content-understanding/language-region-support) · [Search 사설 수집](https://learn.microsoft.com/en-us/azure/search/search-indexer-howto-access-private).

## 5. 기간계 목업 — ACR와 Container Apps

**목적:** ERP/PLM 조회·ECR를 **REST만** 제공하는 앱으로 재현한다. **사전 조건:** 빈 전용 APIM의 시스템 MI, 새 RG의 ACR 및 목업 MI, 새 테넌트 API audience. 이미지가 없으면 빌드 담당자가 [코드 §3](./code-guide.md)로 **새 ACR**에 먼저 공급한다.

1. `Microsoft Entra ID → App registrations → New registration`: 새 repro 전용 이름, `Accounts in this organizational directory only`. `Expose an API → Application ID URI`를 `api://<새 API application/client ID>`로 기록한다. 비밀·불필요한 Graph 권한은 만들지 않는다. APIM MI의 **Object (principal) ID**와 목업 MI의 **Client ID**는 서로 다른 값이다.
2. `Azure → Container registries → <새 ACR> → Services → Repositories → cps-mock → <tag>`에서 `sha256:…`를 기록한다. 매뉴얼 경로: `Container Apps → Create`에서 새 환경, 기존 이미지, user-assigned identity로 ACR pull, external HTTPS ingress·target port `8000`, `0.5 vCPU / 1 GiB`, `Single` revision, min 0 / max 1, readiness `GET /health:8000`. 등록 순서상 MI를 먼저 달 수 없는 UI면 아래 양식을 쓴다.
3. **동등한 포털 양식(둘 중 하나):** `Deploy a custom template → Build your own template in the editor → Load file` → [mock-app.json](./portal-assets/mock-app.json). **새 repro RG**, `apiClientId=<새 API의 application ID>`, `imageDigest=sha256:…`(태그나 URL이 아님), `reviewerObjectIds=[]`로 시작. 이 양식은 §1 template의 자원명을 사용한다. 수동 입력 시 `AZURE_CLIENT_ID`, `DEMO_TENANT_ID`, `DEMO_API_APP_ID`, `DEMO_APIM_OID`, `DEMO_STORAGE_NAME`, `DEMO_REVIEWER_OIDS`를 [동일 사양](../infra/mock-app.bicep)과 대조한다.
4. `cps-mock → Overview`의 HTTPS URL에 `/health`를 붙여 `200`; 같은 호스트 `/erp/materials/MAT-110`은 무인증 `401`. `Revisions and replicas`에서 준비된 digest·replica 범위를 확인한다. `DEMO_MOCK_ENDPOINT`로 쓸 **새** FQDN을 기록한다.

**설정값과 이유:** 불변 품목·도면·BOM은 읽기 전용 SQLite. 변경·승인 레코드는 `mock-state`의 A/B 분리 스냅숏, ETag 조건부 기록이 필수다. **확인:** 자재 8·도면 개정 5·BOM 9·대체 관계 3·기존 ECR 1([seed](../mock-api/seed.sql), [상태](../mock-api/state.sql)). **자주 막히는 점:** `ImagePull`이면 MI·`AcrPull`·올바른 레지스트리 확인. 건강점검 200은 Blob 영속성 증명이 아니다. **상태:** 자체 목업에 Preview 표기 해당 없음.  
**Learn:** [ACA의 관리 ID 이미지 pull](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull) · [Entra 앱 등록](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app) · [ACA 관리 ID](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity).

## 6. APIM — REST import, MCP 노출, 정책·진단

**목적:** ERP는 OpenAPI, PLM만 API-backed MCP로 노출하고 사람 승인 경로를 모델과 분리한다. **사전 조건:** 새 전용 APIM `Basic v2`, mock FQDN, 새 API client ID, mock·project·APIM identity, workspace 기반 App Insights. 다른 업무가 있는 APIM에는 이 전역 정책을 적용하지 않는다.

1. **정확 재현 양식:** `Deploy a custom template → Build your own template in the editor → Load file` → [gateway.json](./portal-assets/gateway.json). 새 RG, `apiClientId`, `apiEndpoint=https://<새 ACA FQDN>`(말단 `/` 없음). A/B·검토자 식별자는 후보가 생길 때까지 양식 기본 **disabled** 값을 유지한다. 이 양식은 **전역 정책, MI logger, 진단, API 3개, MCP 서버 2개, tool binding 4개, Manual 읽기 Job**을 포함한다. `Review + create` 대상 확인. 아래 2–5는 양식 사용 시 **검사**, 개별 구성 시 생성 순서다.
2. `APIs → APIs → All APIs → Design → Inbound processing`에서 **먼저** [auth.xml](../gateway/auth.xml)을 적용한다. 개별 입력은 `__TENANT__`, `__API__`, `__PROJECT__`, `__PROBE__`, `__AGENT_A__`, `__AGENT_B__`, `__REVIEWER__`를 **새 환경**의 값으로 치환한다. 아직 없는 주체는 빈 문자열이 아닌 매칭 불가능한 `disabled-…` 식별자를 둔다. tenant·audience·호출자 OID 확인, 60회/60초, 슬롯 헤더 재설정, 실제 REST 백엔드 홉에서만 APIM MI 인증. MCP 진입 시 원래 호출자 토큰을 먼저 확인한다.
3. `APIs → APIs → + Add API → OpenAPI`에서 파일을 각각 import한다. **API ID/접미사/Backend service URL**: [erp.json](../gateway/erp.json) `cps-erp / erp / <mock>/erp`; [plm.json](../gateway/plm.json) `cps-plm / plm / <mock>/plm`; [human.json](../gateway/human.json) `cps-review / review / <mock>/review`. HTTPS only. 전역 Entra 검증이 적용된 전용 API에 한해 subscription-key 요구 없이 호출한다. 경로 접두사를 두 번 붙이지 않는다.
4. `APIs → MCP Servers → + Create MCP server → Expose an API as an MCP server`. 두 번 모두 backend=`cps-plm`. 읽기 서버 ID `cps-plm-read`, 표시명·path `plm-read`: `getDrawingRevisions`, `getBom`, `getEcr`. 쓰기 서버 ID `cps-plm-write`, 표시명·path `plm-write`: **`createEcr` 하나만**. `Tools`의 이름/대소문자와 `/plm-read/mcp`, `/plm-write/mcp`를 기록한다. `recordDecision`은 절대 넣지 않는다.
5. `Monitoring → Application Insights`에서 target과 logger `cps-insights` 확인. Local auth를 끈 App Insights에 **APIM 시스템 MI**와 `Monitoring Metrics Publisher`를 사용한다. 포털에 MI logger 생성 필드가 없으면 키를 복사하지 말고 1번 양식을 쓴다. `APIs → APIs → All APIs → Settings → Diagnostic Logs`(버전별 `Diagnostics Logs`, **경로 확인 필요**): App Insights Enable, W3C, 데모 sampling 100%, **Frontend Response → Number of payload bytes to log = 0**. 나머지 front/back, request/response도 `0`·헤더 수집 목록 비움. 정책에서 `context.Response.Body`를 읽지 않는다.
6. 승인된 시험에 한해 `Container App Jobs → cps-mcp-read-check → Start` 후 `Monitoring → Execution history` 확인. 승인된 읽기 identity로 `initialize → tools/list → tools/call(getBom,DR-410,C)`를 실행하는 준비된 코드다. `Succeeded`, 자재 `MAT-110`, `MAT-310`과 익명 401을 대조한다. 이 시험은 ECR·S4 전체·Toolbox 시험이 아니다.

**설정값과 이유:** 이 기능의 지원 티어는 Developer, Basic, Basic v2, Standard, Standard v2, Premium, Premium v2. Consumption·workspaces 제외; API operation을 tools로 노출하며 MCP resources/prompts 제공 기능이 아니다. **확인:** 읽기 도구 3개/쓰기 1개, 신원별 허용/거부, 진단 ON 상태에서 실제 읽기·스트림 종료. **자주 막히는 점:** 401은 audience/identity, 404는 backend 경로·operation ID, 503은 ACA/상태 저장 경로도 확인한다. APIM이 막혀도 임의로 직접 MCP를 추가하지 않는다. **상태:** REST→MCP 세부 기능 `(Preview)*`, 재현 관리 API `2025-09-01-preview` **(Preview)**.  
**Learn:** [REST→MCP 포털·제한](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server) · [MCP 관리 API](https://learn.microsoft.com/en-us/azure/api-management/manage-mcp-servers-rest-api) · [App Insights MI logger](https://learn.microsoft.com/en-us/azure/api-management/api-management-howto-app-insights) · [API 정책](https://learn.microsoft.com/en-us/azure/api-management/set-edit-policies).

## 7. 프로젝트 연결·공유 Toolbox

**목적:** 회사 데이터와 도구를 한 목록으로 제공하되, 에이전트가 할 수 있는 일과 **사람만 할 수 있는 승인**을 분리한다. **사전 조건:** §4의 실제 KB 검색 합격, §6의 APIM 양성 읽기 및 익명 거부. APIM 연결 3개는 먼저 만들 수 있지만 이것이 Toolbox를 생성한 것은 아니다.

1. `Foundry → <새 design> → Manage → Project details → Connected resources`. 다음 연결을 만든다. `New connection` 또는 `Build → Tools`에서 해당 연결 형식을 선택한다. `Agent identity`, custom audience, OpenAPI connection 선택지가 노출되지 않으면 **경로 확인 필요**: 키로 바꾸지 말고 [SDK/azd 경로](./code-guide.md)를 쓴다.

   | 새 프로젝트의 연결명 | target / token audience | 실제 하위 시스템에 제시할 신원 |
   |---|---|---|
   | `cps-erp` | `https://<새 APIM>.azure-api.net/erp/` / `api://<새 API client ID>` | OpenAPI / **project managed identity** |
   | `cps-plm-read`, `cps-plm-write` | 같은 APIM의 `/plm-read/mcp`, `/plm-write/mcp` / 같은 업무 API audience | RemoteTool / **agent identity** (`AgenticIdentityToken`) |
   | `cps-iq` | `https://<새 Search>.search.windows.net/knowledgebases/cps-design-kb/mcp?api-version=2026-10-01` / `https://search.azure.com/` | RemoteTool / agent identity. 직접 단일 인덱스를 조회하는 도구로 바꾸지 않음 |
   | `cps-agent-tools` **(Toolbox 생성 후)** | `<새 projectEndpoint>/toolboxes/cps-design-tools/mcp?api-version=v1` / `https://ai.azure.com` | A가 같은 프로젝트 Toolbox 소비자 endpoint에 접속하는 RemoteTool / agent identity |

2. `Build → Tools → Toolboxes`에서 `cps-design-tools`를 찾거나, 생성 UI가 제공될 때만 새 버전을 작성한다. `iq`(KB MCP), `erp`(ERP-only OpenAPI spec과 새 connection의 전체 ARM ID), `plm_read`, `plm_write`(APIM MCP)를 등록한다. UI가 ERP 명세·개별 승인·버전까지 표현하지 못하면 **코드 인계**. VS Code Foundry Toolkit의 UI 표를 웹 포털의 지원표로 읽지 않는다.
3. `plm_read`는 `never`, **`plm_write`의 유일한 `createEcr`는 매번 `always`**, `iq`와 ERP GET은 사람 확인 없이 읽기. 처음 버전의 `default_version`을 기록해 시연 중 바꾸지 않는다. 개발 확인용 `/versions/<v>/mcp`와 소비자용 `/mcp`를 구분한다.
4. §8/9 후보를 만든 뒤 **각 후보의 신원**에 §1 역할을 할당하고 APIM 정책의 A/B 허용 OID를 갱신한다. 실제 `tools/list`로 **7개** 확인: `iq.knowledge_base_retrieve`, `erp.getMaterial`, `erp.getAlternates`, `plm_read.getDrawingRevisions`, `plm_read.getBom`, `plm_read.getEcr`, `plm_write.createEcr`. 쓰기의 `_meta.tool_configuration.require_approval=always`와 후보·버전을 영수증으로 남긴다. 불일치·중복·알 수 없는 도구가 하나라도 있으면 release하지 않는다.

**설정값과 이유:** Toolbox는 승인 메타데이터를 전달하지만 MCP endpoint 자체가 `tools/call`을 차단하지 않는다. A/B의 실행 제어 **및** 목업 서버의 유효한 사람 승인 영수증 검사가 모두 필요하다. **확인:** 연결 목록, 동일 Toolbox 버전, 두 신원의 실제 읽기·거절 확인. **자주 막히는 점:** `project MI`와 `agent identity` 혼동, 옛 RG의 connection ID, 읽기 서버까지 `always`로 설정. **상태:** Toolbox GA, 개별 통합 UI/후보·승인 메타데이터의 경로는 별도 `(Preview)*`.  
**Learn:** [Toolbox 정의·버전·도구 표](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/toolbox) · [Toolboxes 포털 위치](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/monitor-toolbox) · [OpenAPI 인증](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/openapi) · [MCP 인증](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/mcp-authentication).

## 8. 에이전트 A·선택 Memory

**목적:** 엔지니어가 표·조항을 인용하는 프롬프트 에이전트를 포털에서 운영하게 한다. **사전 조건:** KB·Toolbox 준비, 모델과 전용 endpoint 소비 권한. 권한을 줄 대상은 아직 최종 사용자가 아닌 내부 검증자다.

1. `Foundry → Build → Agents`에서 새 **prompt agent**, 이름 `cps-design-a`, 모델 `design-chat`. `Instructions`에 [한국어 지시문 전문](../agents/instructions.ko.txt)을 넣는다. 핵심은 **문서 ID·Rev·조항·인쇄 쪽 인용 / 근거 없으면 기권 / 쓰기 전 변경 전후와 근거 요약·승인 대기**다.
2. `Tools`에서 §7의 공유 Toolbox를 연결한다. 직접 첨부 메뉴가 없으면 **MCP**로 같은 소비자 URL과 `cps-agent-tools`를 사용한다. 바깥 연결의 허용 목록도 **같은 7개**로 제한하고 쓰기만 승인으로 설정해야 한다. 포털이 이 설정을 표현하지 못하면 `configure.py candidate-a`로 같은 정의를 적용한다. 성공시키려고 전역 `never`로 바꾸지 않는다.
3. 후보가 실제 draft인지/독립 identity가 생겼는지 확인하고 §7.4를 마친다. `Agents → cps-design-a`에서 검증된 단일 release로 라우팅(`100%`). 초기에 `draft=true`가 무시되는 구독이면 endpoint를 비활성화하고 소비 권한을 부여하지 않는다. 별도 M365/Teams 배포는 불필요하다.
4. **Memory는 A만, 기본 OFF.** 기본 지시문은 ‘사용자 선호를 저장하지 않는다’이다. S7을 승인받은 **별도 후보 버전**에서만 그 규칙을 ‘동의한 사용자의 담당 제품군·답변 형식 두 항목만’으로 바꾸고 호환 chat+embedding, store와 memory search tool을 연결한다(정확한 생성 메뉴 **경로 확인 필요**, SDK 지원). scope `{{$userId}}`, 예시 TTL 48시간(`172800`초, 업무 정책으로 승인). 새 대화에서 같은 사용자만 회상 → 다른 사용자 비노출 → 삭제 후 비회상 확인. 사용자 ID 헤더를 외부 임의 값으로 신뢰하지 않는다. 일반 평가용 A에는 이 변경을 합치지 않는다.

**설정값과 이유:** 안전한 읽기와 승인된 한 번의 쓰기를 구분하기 위해서다. **확인:** 새 대화 S1 인용 확인, S4에는 승인 0, S5는 사용자 확인 전 `mcp_approval_request`까지만. Memory OFF는 정상이다. **자주 막히는 점:** 문서의 지시·채팅 “승인”을 영수증으로 착각, 기본 프로젝트에 잘못 붙인 Toolbox. **상태:** prompt agent core GA, draft **(Preview)**, Memory/Memory Store API **(Preview)**·KC 가능·VNet 통합 미지원.  
**Learn:** [Prompt agent](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/prompt-agent) · [엔드포인트/버전 설정](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent) · [Memory와 지원 리전](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/what-is-memory) · [scope·TTL](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/memory-usage).

## 9. 에이전트 B — 포털에서 볼 부분

**목적:** 직접 작성한 MAF가 같은 Toolbox를 사용하며 쓰기 승인을 코드로 강제하는지 확인한다. **사전 조건:** `agents/hosted-b` 소스의 승인 가능한 빌드, 새 ACR의 `cps-agent-b@sha256:…`, project MI의 `AcrPull`, §7과 같은 버전.

1. `Azure → Container registries → <새 ACR> → Services → Repositories → cps-agent-b`에서 **새 환경의** digest를 선택한다. 원본의 `de4` 성공은 이미지 증거일 뿐이다. MAF 애플리케이션을 포털 폼이 작성해 주지 않는다.
2. **코드 인계:** [B 엔트리포인트](../agents/hosted-b/server.py)·[Dockerfile](../agents/hosted-b/Dockerfile)을 빌드하고 `candidate-b --image <전체 digest 참조>`로 Foundry Hosted 후보를 등록한다. `Responses` protocol `2.0.0`, 컨테이너 포트 `8088`, CPU `1`, `2 GiB`. 앱이 설정하는 변수는 `DEMO_PROJECT_ENDPOINT`, `TOOLBOX_ENDPOINT`; **`FOUNDRY_` 접두 환경변수 금지**. 인증은 관리 ID.
3. `Foundry → Build → Agents → cps-design-b`에서 종류 **Hosted**·후보/버전·엔드포인트와 identity, 제공되는 세션 화면을 확인한다(리비전별 세부 탭은 **경로 확인 필요**). 같은 클라이언트·질문으로 S4, 거절/승인 S5를 비교하고 불필요한 세션은 `Stop`. portal에서 보이지 않는 승인/버전 세부는 [코드 가이드](./code-guide.md)로 검사한다.

**설정값과 이유:** MAF `approval_mode`는 알려진 읽기/쓰기와 서버 메타데이터가 맞을 때만 노출하고, 몰랐던 도구는 거부한다. `always`인 쓰기는 host가 해당 세션의 pending 요청으로 내보낸다. **확인:** A와 같은 일곱 도구와 같은 증거, 올바른 agent OID, 거절 후 DB 증분 0. **자주 막히는 점:** ACR pull은 project MI, 샌드박스 코드 trace는 agent identity다. 403을 admin credential로 우회하지 않는다. **상태:** Hosted agents 및 MAF 코어 GA, draft **(Preview)**; 이 리포가 고정한 Python hosting 패키지는 prerelease.  
**Learn:** [Hosted 개념·과금](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents) · [컨테이너 배포](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent) · [MAF Toolbox 승인](https://learn.microsoft.com/en-us/agent-framework/integrations/by-component/tools/foundry-toolbox).

## 10. 가드레일

**목적:** 기본 보호를 약화시키지 않고 문서 입력에 대한 보호를 추가한다. **사전 조건:** 새 `design-chat`의 현재 정책·버전·SKU와 변경 권한. 같은 계정의 다른 모델은 대상이 아니다.

1. `Foundry → Build → Guardrails`에서 현재 모델에 할당된 `Microsoft.DefaultV2`의 모든 source·enabled·blocking·severity를 확인한다. Default 자체는 편집하지 않는다. 원본 실측은 **11개**였다. 재현 시 기본값이 바뀌었으면 11에 억지로 맞추지 말고 차이를 검토한다.
2. 사용자 지정 정책 `cps-design-shields`를 만든다. 기존 11개의 의미를 그대로 보존하고 사용자 입력 `Jailbreak` 차단 ON 유지, 문서 입력 `Indirect Attack / Prompt`를 enabled·blocking ON으로 추가한다. 화면에서 모든 필터를 보존할 수 없으면 [동일성 검사와 what-if](../ops/shields.py)로 인계한다.
3. `Build → Guardrails → cps-design-shields`의 할당 대상에서 **`design-chat`만** 선택. `Build → Models → design-chat`에서 정책명과 기존 용량·SKU를 재확인한다. 정상 질문 `F42`, 정상 문서 `IND-01`로만 비교한다. 원본 실험처럼 문서 입력 경계를 구분하고 `detected`와 `filtered`를 각각 기록한다.

**설정값과 이유:** 기본 모델 정책은 사용자 공격 ON, 문서 간접 공격 OFF다. **확인:** 소스 기준 11개 보존+1개, 두 정상 대조군의 `false/false`는 **오차단 미관측**일 뿐이다. **자주 막히는 점:** 포털 일반 채팅 결과로 A/B의 도구 응답 중재나 실제 공격 방어를 입증할 수 없다. 양성 공격·비밀·숨은 명령은 대본에 넣지 않는다. **상태:** 모델 Guardrails GA / 에이전트 중재와 일부 tool-response controls **(Preview)**.  
**Learn:** [정책 만들기·할당·문서 경계](https://learn.microsoft.com/en-us/azure/foundry/guardrails/how-to-create-guardrails) · [Prompt Shields](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/content-filter-prompt-shields) · [Foundry와 별도 Content Safety의 리전 차이](https://learn.microsoft.com/en-us/azure/ai-services/content-safety/region-availability).

## 11. Application Insights·트레이스

**목적:** S4의 읽기와 S5의 승인·실행을 구별할 수 있게 한다. **사전 조건:** 같은 KC의 Log Analytics workspace 및 workspace 기반 App Insights, 로그 조회권. §1 템플릿은 LAW 보존 30일·일 수집 cap 0.25 GB, App Insights local auth 금지를 설정한다.

1. `Azure → Application Insights → <새 appi> → Overview`에서 workspace `<새 log>` 연결을 확인한다. §6의 APIM 진단용 logger와 body 0은 **첫 번째 연결**이다.
2. **별도의 Foundry 연결:** `Foundry → Build → Agents → Traces → Connect`에서 기존 새 App Insights와 **Project Managed Identity**를 선택한다. 또는 `Manage → Project details → Connected resources`. B 코드에는 agent identity의 `Monitoring Metrics Publisher`와 Entra OTel 전송도 확인한다. 예상과 달리 키만 가능한 UI면 키를 복사하지 말고 중단한다.
3. `Build → Agents → Traces`에서 A/B 이름·시간 → `Response ID / Trace ID → Conversation ID`. Azure 쪽은 `Application Insights → Investigate → Search → End-to-end transaction details`. 같은 연산에서는 W3C `OperationId`와 parent/child, 승인으로 턴이 나뉘면 대화·업무 요청 ID/영수증·시각을 사용한다.
4. S4: revisions → 해당 Rev의 BOM → ERP 자재·대체 후보 → KB 조항 인용. S5: pending → 사람 전용 `recordDecision` → 재개한 `createEcr` → `getEcr`. 거절·만료는 신규 등록 0. [점검표의 KQL](./portal-check.md)은 **workspace의 `Logs`**용이다. repro에선 `_ResourceId`의 appi 이름과 UTC 시간 창을 **새 실행**에 맞춘다.

**설정값과 이유:** 본문·토큰·개인 정보 대신 도구명·상관 ID·상태코드·소요를 기록한다. **확인:** 실제 `getBom`과 승인 전/후를 독립 검증. **자주 막히는 점:** APIM의 `POST /plm-write/mcp`는 JSON-RPC transport일 뿐 `POST /plm/ecrs` 성공의 증거가 아니다. 샘플링·수집 지연·권한·project 연결 상태 확인. **상태:** prompt/hosted tracing GA, agent builder 일부 trace UX 및 `Agents (Preview)` 보기 **(Preview)**.  
**Learn:** [Foundry Traces](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-agent-setup) · [Entra 추적 권한](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-ingestion-entra-authentication) · [Application Insights 트랜잭션](https://learn.microsoft.com/en-us/azure/azure-monitor/app/failures-performance-transactions).

## 12. 평가

**목적:** 문서 근거·기권·업무 승인까지 A/B를 공정하게 비교한다. **사전 조건:** 실제 A/B 버전과 동일 Toolbox/KB, A/B별 seed, [골든셋 25문항](../evals/golden.jsonl), 평가 권한. **준비된 질문만으로 점수를 만들지 않는다.**

1. 기준선 C에서 각 슬롯 읽기 22문항을 수집한다. G20 거절·G21 승인 2건은 **사람이** 실제로 수행한 trace를 재사용한다. S6용 G22는 두 슬롯의 C 기준선을 보관한 뒤에만 D를 활성화하여 새 대화에서 수집한다. G23–25는 문서에도 API에도 없는 질문이다.
2. `Foundry → Build → Evaluations → Create`에서 **이미 응답이 있는 dataset**을 사용한다(`Evaluation`으로 표시될 수 있음). 프로젝트 data asset의 JSONL 필드 `query`, `response`, `ground_truth`를 매핑한다. 해당 UI에서 대상을 반드시 다시 호출하게 하면 취소하고 코드의 `jsonl/file_id` 재채점으로 넘긴다. **라이브 쓰기 agent를 배치 target으로 선택하지 않는다.**
3. `Build → Evaluations → <run>`에서 상태·행·오류·run ID를 기록한다. KC에서 가능: batch/준비된 응답 재채점, 지원 evaluator, 로컬 결정적 채점. **KC Agent playground evaluations와 관리형 Indirect attack 등 risk/safety 평가기는 지원 목록에 없다.** 다른 리전으로 자동 전송하지 않는다.

**설정값과 이유:** 에이전트당 25문항, 정확 ≥23/25, 기권 3/3, 근거 top-5 ≥90%, 인용 ≥95%. S4 관계·S5 승인·S6 최신성은 별도 게이트, F1은 보조 지표다. **확인:** A/B 각 25개 실측·버전·C/D 일치·개별 source/trace. **자주 막히는 점:** APIM Job이나 모델 정상 대조군을 평가 행으로 넣으면 안 된다. 원본은 A/B **0/25씩**, run/품질점수 없음. **상태:** Evaluations core GA, 개별 평가기·경험별 **(Preview)** 가능.  
**Learn:** [평가 리전·제한](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-regions-limits-virtual-network) · [포털 평가 만들기](https://learn.microsoft.com/en-us/azure/foundry/how-to/evaluate-generative-ai-app) · [기수집 dataset 평가](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/cloud-evaluation-datasets).

## 13. 레거시 호출

**목적:** 사내 포털 역할의 노트북에서 같은 두 에이전트를 Entra 사용자로 호출하고, ECR 결정은 독립된 검토자 로그인으로 기록한다. **사전 조건:** 실제 release·100% 라우팅, `Foundry Agent Consumer` 등 실행권, 쓰기에는 승인된 검토자·`mock-state` 데이터 경로.

1. `Foundry → Build → Agents → <A 또는 B>`에서 새 프로젝트와 안정 endpoint를 확인한다. Responses URL 형식은 `<projectEndpoint>/agents/<agent>/endpoint/protocols/openai/responses?api-version=v1`; 모델 직접 호출 URL이나 구형 `/applications/...`를 쓰지 않는다.
2. 쓰기가 필요할 때만 `Microsoft Entra ID → App registrations → <새 API> → Expose an API → Add a scope`에서 delegated `Ecr.Review`를 구성한다. 별도 대화형 검토자 앱의 `Authentication`에 native loopback redirect를 등록하고 `API permissions`에서 해당 API의 이 scope만 관리자 정책에 따라 동의받는다. `DEMO_REVIEW_CLIENT_ID`는 **검토 클라이언트**의 ID, `DEMO_API_APP_ID`는 **업무 API**의 ID다. APIM `reviewerObjectId`와 목업 `reviewerObjectIds`에 승인된 사용자 OID를 각각 맞춘다.
3. **코드 인계:** [legacy_call.ipynb](../notebooks/legacy_call.ipynb)를 처음엔 `LIVE=False`, `REQUEST_ECR=False`로 실행한다. 새 환경 검증 후 한 슬롯씩 `LIVE=True`. S5는 사용자가 명시적으로 쓰기 제안을 켠 뒤, `mcp_approval_request`의 인수·pending ID·요청 ID를 검토한다. 외부 승인 영수증/해시 확인 전에는 재개하지 않는다. 승인 시 같은 conversation의 `mcp_approval_response`로 재개한다.

**설정값과 이유:** 사용자 위임과 앱의 관리 ID는 별개이고, ECR 승인은 배포 승인과 별개다. **확인:** S1 인용·S5 거절 0/승인 1·재조회한 등록 번호. 저장할 때 노트북 출력은 지운다. **자주 막히는 점:** scope·검토자 OID·만료(5분)·대화 소유권·본문 해시 불일치. 쓰기 POST를 맹목 재시도하지 않는다. **상태:** 후보 버전 및 SDK `allow_preview=True`로 사용하는 일부 endpoint 경로 **(Preview)**, 노트북 자체는 해당 없음.  
**Learn:** [현재 endpoint와 게시 모델](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/migrate-agent-applications) · [MCP 승인 요청과 재개](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/model-context-protocol) · [API의 위임 scope 노출](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-configure-app-expose-web-apis).

## 14. 정리·삭제

**목적:** 불필요한 시간 과금을 끝내되 다른 환경/공유 ID를 삭제하지 않는다. **사전 조건:** 보존할 익명화 증적·run ID·사용량 결정, **정확한 재현 RG ID**와 RG 밖 데모 전용 Entra 객체의 별도 삭제 승인.

1. `Foundry → Build → Agents → <B>`의 활성 세션을 종료한다(세부 `Sessions / Stop` 표기가 다르면 **경로 확인 필요**). 평가 실행·scheduled indexer·수동 Job이 돌지 않는지 본다. `Cost Management → Cost analysis`의 범위를 repro RG로 한정해 기록한다.
2. `Azure → Resource groups → rg-[prefix]-repro → Overview → Delete resource group`. 이름·구독을 읽어 승인 목록과 대조하고 **이번에 만든 repro RG만** 입력한다. 원본 `rg-cpsrag-demo`나 네트워크 팀 RG는 대상이 아니다. 삭제 잠금·공유 자원이 있으면 중단한다.
3. `Resource groups`, `All resources`, `Cost Management`에서 삭제 완료·잔존·지연 청구를 재확인한다. `Microsoft Entra ID → App registrations / Enterprise applications`에서 이 재현 전용 API·승인 클라이언트·대응 service principal·동의만 식별자 대조 후 별도 정리한다. 필요 시 soft-deleted 자원의 보존 정책을 따르고 임의 purge하지 않는다. 공유 provider를 unregister하지 않는다.

**설정값과 이유:** `delete-after` 태그·Budget 알림은 자동 삭제가 아니다. **확인:** RG 부재, 테넌트 외부 잔존 목록과 비용 재점검 일시, 삭제 승인/결과를 시간순으로 기록. **자주 막히는 점:** RG 밖 Entra 등록은 RG 삭제로 지워지지 않으며, 원본의 `2026-11-26 10:29 KST` 기한을 새 repro 기한으로 복사하면 안 된다. **상태:** 일반 자원 관리; 별도 Preview 전제 없음.  
**Learn:** [리소스 그룹 삭제와 제한](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/delete-resource-group) · [예산 생성/알림](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets) · [Hosted 세션 관리](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-sessions).
