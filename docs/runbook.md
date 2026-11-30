# 시연 재개·운영 절차

**원본 RG를 재개하기 전에는 운영 기한부터 확인한다.** `rg-cpsrag-demo`는 2026-11-26 10:29 KST가 만료 시각이었고 [11월 27일 읽기 전용 확인](deploy-log.md) 때도 남아 있었다. 보존할 증거를 검토하고, 불필요하면 §6의 삭제 승인을 받는다. 계속 시연하려면 새 기한·잔여 예산과 §1의 Blob 접근 경로를 먼저 확정한다. 11월 24일 기능 검증은 A–D까지 진행됐고, KB와 A/B 엔드포인트는 미배포였다. 설정 생성, 실제 질의 성공, 사람이 승인한 쓰기는 따로 기록한다.

### 1. 먼저 해제할 두 가지 독립된 차단 조건

| 필요한 조건 | 승인/확인 주체 | 완료 증거 |
|---|---|---|
| 업로더→`active-simple/active-layout`, Search MI→같은 두 원본, ACA mock MI→`mock-state`의 네트워크 경로 | 고객 네트워크·구독 관리자 | 각 주체로 허용된 경로에서 조회/쓰기 시험. **RBAC만 추가하거나 스토리지를 모든 네트워크에 공개하는 것으로 대신하지 않는다.** 현재 Public access Disabled, PE 0. PE/VNet, Search SKU 변경이 필요하면 범위·견적·처리 리전을 별도 승인 |
| ECR 검토자 및 인증 클라이언트 | 설계부문 승인 권한자 + Entra 관리자 | 데모 API 전용 delegated `Ecr.Review`, 별도 대화형 클라이언트, 지정 검토자 OID. APIM `reviewerObjectId` 및 목업 `reviewerObjectIds`에 같은 검토자를 적용. 기존 배포 승인을 ECR 승인으로 간주하지 않음 |

**비용:** 데모 알림 USD 46, 50/80/100%. 기한은 **2026-11-26 10:29 KST**다. 알림·태그는 하드캡이나 자동 삭제가 아니다. 기한까지 승인이 나지 않으면 유지 연장보다 별도 삭제 확인을 우선한다.

**왜 임의로 사설 경로를 만들지 않았는가:** [Search의 관리형 지식 원본 private ingestion 지원표](https://learn.microsoft.com/en-us/azure/search/search-indexer-howto-access-private)는 해당 Blob 구성에 S2/S3/L1/L2를 명시한다. 일반 indexer의 Basic 지원을 이 구성에 그대로 적용할 수 없다. 2026-11-24 KC 공개 단가(1 search unit)는 Basic **$0.101/h**, S2 **$1.344/h**였다. 48시간 전체를 S2로 유지하면 **Search만 $64.51**로, Basic 대비 **$59.66 추가**다. PE·DNS·망 구성비를 더하기 전에도 기존 USD 46 안이 아니다. 현재 SKU나 방화벽 설정은 바꾸지 않았다.

### 2. 로컬 검증 — Azure 변경 없음

저장소 루트에서 선택된 Python 환경을 사용한다. 운영자용 라이브러리는 [requirements](../requirements-operator.txt), 격리된 MAF 런타임은 [B 의존성](../agents/hosted-b/requirements.txt) 참조. `azd`와 Foundry 확장 호환성을 확인한다(이 실행에서 확장 명령은 `azd 1.39.1`로 검증). 구독 정보나 자격을 코드에 넣지 않는다.

```powershell
python -X utf8 ingestion\baseline.py verify-local
python -X utf8 ingestion\search_pipeline.py render
python -X utf8 agents\configure.py render
python -X utf8 ingestion\revision.py inspect --to D
python -X utf8 evals\batch.py validate
python -X utf8 -m unittest discover -s tests -p test_delivery.py
```

`render` 값은 **예시만** 출력한다. 예시 URL·빈 GUID를 클라우드로 보내지 않는다. 원본 재생성이 필요하면 `tools\corpus`에서 `npm ci`, `assets.py` → `office.cjs` → `Convert-Office.ps1`(격리 프로필 LibreOffice) → `check.py` 순서다. 재생성한 해시는 달라질 수 있다. 기존 인덱스에 덮어쓰지 않는다.

### 3. E → F: 실제 데이터와 지식 연결

1. **Storage account → Networking**에서 승인 경로를 확인한다. `baseline.py verify-access`가 두 컨테이너를 모두 읽은 뒤에만 `upload`, `verify-uploaded`를 실행한다. 기존 내용이 다르면 정지한다. `verify-uploaded`는 원본 바이트를 되읽어 SHA-256을 검사하며 쓰지 않는다.
2. **Azure AI Search → Agentic retrieval → Knowledge sources → Add knowledge source**. `cps-simple`, Blob `active-simple`, `minimal`, Search MI, `design-embedding`. Layout 포털 마법사를 KC에서 억지로 사용하지 않는다. 포털이 불가능하고 코드 경로를 승인한 경우에만 아래 `configure`에 `--create-blob-source`를 추가한다.
3. `python -X utf8 ingestion\search_pipeline.py configure`로 전용 데이터 원본·인덱스·DI Layout 스킬·indexer를 **create-only** 생성한다. 관리 ID 과금 연결과 PDF의 물리 `pageNumber`를 쓴다. 부분 생성 후 409/412가 나면 **Indexers → Execution history**와 기존 개체 소유권을 비교한다. 기존 사용자 개체를 자동 덮어쓰지 않는다.
4. `python -X utf8 ingestion\search_pipeline.py publish`: 두 indexer의 성공과 모든 파일의 청크·해시·페이지를 확인한다. 인쇄 여백·스캔 수치·그림 코드, Excel의 ID/원본 셀을 검사하고 인용을 보강한 뒤에만 `cps-layout` 원본과 `cps-design-kb`를 만든다. 이후 `audit`로 독립 재검증하고 [파일별 상태](index-results.md)를 실측치로 바꾼다. 최초 현행 7개, Rev.D·D08은 제외다.
5. **Foundry → Project → Connected resources / Connections**에서 APIM `cps-erp`(project MI), `cps-plm-read/write`(agent identity)를 확인한다. `gateway_connections.py verify`는 비밀을 읽지 않는다. `configure.py connections`가 출력하는 `cps-iq` 연결을 같은 프로젝트에 만들고 Search audience·KB MCP target을 확인한다. `configure.py toolbox`로 공유 `cps-design-tools` 한 버전을 만든 다음 `cps-agent-tools` 연결을 만든다. `--force`로 기존 연결/버전을 바꾸지 않는다.

### 4. G/H: 에이전트, 권한, 발견, 승인의 순서

- A는 **Build → Agents**에서 [지시문](../agents/instructions.ko.txt)과 [SDK 정의](../agents/configure.py)의 `design_tools` MCP 설정을 사용한다. B는 `crcpsragh6dgcodnwg`의 `cps-agent-b` digest 고정 이미지를 **Hosted agent**로 사용한다. 목업 ACA와 다른 실행 위치다. B의 앱 환경변수는 `DEMO_PROJECT_ENDPOINT`와 `TOOLBOX_ENDPOINT`이며 금지된 접두사의 앱 설정은 없다.
- 서비스가 draft 생성을 지원하는지 먼저 확인한다. `configure.py candidate-a`와 `candidate-b --image <검증된 전체 digest 참조>`는 실제 KB가 준비된 경우에만 진행한다. `draft` 요청이 일반 release로 처리되면 코드는 해당 엔드포인트를 비활성화하고 중단한다. **배포 후보 생성부터 내부 검증이 끝날 때까지 최종 사용자에게 소비 권한을 부여하지 않는다.**
- 각 후보의 실제 agent identity에 `Foundry User`(Toolbox 프로젝트), `Search Index Data Reader`(데모 Search), 필요한 모델 실행 권한만 할당한다. 이미지 pull은 이미 부여한 **project MI의 AcrPull**이다. 코드 trace에는 B agent identity를 해당 App Insights의 `Monitoring Metrics Publisher`에 추가하고 **Project details → Application Insights → Project Managed Identity**를 연결한다. 조회/쓰기 APIM 정책에는 두 확인된 agent OID만 슬롯 A/B로 매핑한다. 개발자·검토자의 자격증명을 서버에 복사하지 않는다.
- 테스트할 immutable Toolbox 버전을 `default_version`과 대조한다. **후보 에이전트 컨텍스트의 실제 `tools/list`**에서 7개만 허용한다: `iq.knowledge_base_retrieve`, `erp.getMaterial`, `erp.getAlternates`, `plm_read.getDrawingRevisions`, `plm_read.getBom`, `plm_read.getEcr`, `plm_write.createEcr`. 마지막 하나의 메타데이터는 `always`, 나머지는 미승인 읽기다. UI의 옵션이나 APIM의 목록만으로 Toolbox 발견을 통과 처리하지 않는다.
- 실제 발견 결과에서 `project`, `toolbox`, `version`, `agent`, `candidate`, `tools`를 담은 영수증을 **로컬 `.azure`에만** 보관한다. 발견 주체·서버·도구 종류·승인 메타데이터를 확인할 수 없으면 공개하지 않는다. `configure.py agent-a --surface <영수증>` / `agent-b --surface <영수증> --image <같은 digest>`로 확인된 정의만 release한다. 안정 엔드포인트의 version selector를 검증된 단일 release에 100%로 고정한다.
- Memory는 기본 OFF다. 활성화는 사용자별 스코프·TTL·삭제 확인 동의 후 별도다. 사람이 검토할 때만 `legacy_call.ipynb`에서 ECR 제안을 켠다. 인수 일치·5분 이내·별도 승인 토큰과 서버 영수증이 필요하다. 번호는 반드시 `getEcr`로 대조한다. `mock-state`를 읽거나 쓸 수 없으면 등록은 실패로 남긴다.

### 5. I/J/K: 시연·배치·개정 전환

- [시나리오 결과](scenario-results.md), [배치 보고서](eval-report.md), [레거시 노트북](../notebooks/legacy_call.ipynb) 참조. C 기준 S1–S5를 A/B **모두** 끝내야 한다. 승인 거절·사람 승인·중복 확인은 실제 서로 다른 요청/승인 영수증으로 남긴다. 배치에서 쓰기 호출을 재실행하지 않는다.
- [revision.py](../ingestion/revision.py)는 `inspect`가 기본 확인 방법이다. 실제 교체는 고객 확인, A/B 비활성, 두 슬롯의 검토된 기준선 trace, 온디맨드 indexer 정지 상태가 전제다. `apply --to D --confirm replace-D01C-with-D01D --baseline-traces <검토한 trace들>`만 의도한 1개 문서를 교체한다. 새 PDF 해시 확인 후에만 이전 Blob을 ETag 조건부로 내리고, **새 indexer 실행** 완료를 기다려 이전 해시의 청크만 제거한다. 새 페이지/조항·C 청크 부재를 검증한 뒤 별도 확인으로 A/B 재개 → 새 대화 S6. 실패 시 서비스는 계속 중지하고 역방향 `--to C --confirm replace-D01D-with-D01C`로 복원·재검증한다.
- [shields.py](../ops/shields.py) `inspect`는 모델 정책 확인 전용이다. `cps-design-shields`는 기존 보호를 약화시키지 않는다. [정상 대조군](../ops/benign_controls.py) `inspect`는 로컬, `run`은 도구 없는 과금 대상 모델 요청 2개다. `detected/filtered`를 따로 기록하고, 대조군을 공격 차단 증거로 승격하지 않는다.

### 6. 비용 중지·정리

**Cost Management → Cost analysis / Budgets**에서 RG 범위로 확인한다. 유휴 hosted 세션도 suspend 전엔 과금되므로 테스트 후 **Agents → Sessions → Stop**으로 실제 세션을 종료한다. Azure 관리형 작업·영수증·검증 결과를 정리하고 **삭제할 정확한 RG와 보관 대상**을 사용자에게 보여 준다. 별도 승인 후 `rg-cpsrag-demo`만 삭제한다. 기한이 지났다고 자동 삭제되었다고 보지 않는다.

RG 삭제 후 부재 및 청구 반영 지연을 확인한다. **Microsoft Entra ID → App registrations / Enterprise applications**에서 이 데모가 만든 `cpsrag-demo-api-h6dgcod`와 대응 서비스 주체만 대조해 별도 승인 범위에서 정리한다. 구독의 `Microsoft.App` 공급자를 일괄 해제하지 않는다. 로컬 `.azure`는 식별자·설정용이므로 커밋하지 않는다.
