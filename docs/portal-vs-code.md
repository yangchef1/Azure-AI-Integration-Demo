# 포털로 할 일, 코드가 맡을 일

**판정 단위는 ‘해당 설정으로 동일한 결과를 재현하는가’다.** `보기`는 만들거나 실행하는 것과 다르다. `조건부`는 준비된 파일·이미지, 네트워크 경로, 권한 또는 해당 UI 기능이 필요하다는 뜻이다. Cloud Shell·REST 호출·JSON 작성은 브라우저 안에서 해도 코드로 분류한다. 원본 환경은 [점검표](./portal-check.md), 새 환경은 [포털 가이드](./portal-guide.md)와 [코드 명령](./code-guide.md)을 사용한다.

| 항목 | Azure / Foundry 포털 | 코드·준비물 | 권장 분담 / KC 주의 |
|---|---|---|---|
| RG·태그·예산·RBAC | 생성·검사 가능 | Bicep으로 동일화 | 포털 또는 IaC 중 하나가 자원 소유. 예산 경보는 하드캡 아님 |
| Foundry Basic·모델 | 생성·배포·확인 가능 | Bicep으로 버전·용량 고정 가능 | Basic은 에이전트 상태 소유 방식. 고객 저장소가 필요한 Standard와 APIM 티어를 혼동하지 않음 |
| 합성 Word/Excel/PPT·구형 파일·스캔 PDF | Blob 업로드 가능, 문서 작성·변환은 아님 | 원본/인쇄판과 해시·시트 매핑은 이미 제공. 재생성은 로컬 | 7개만 활성화; Rev.D와 가시적 S8 대조군 제외 |
| Blob `minimal` 원본 | `Agentic retrieval → Knowledge sources`로 생성 (Preview) | REST로 동등 구성 가능 | KC 지원. 텍스트 추출·벡터화와 OCR은 별개. 네트워크가 막히면 둘 다 불가 |
| Blob `standard` | 옵션이 보이는 것과 KC 처리 가능은 다름 | Content Understanding 및 지원 리전의 임베딩, 필요 시 이미지 설명 모델 | KC 내 CU 추출은 지원 목록 밖. 해외 전송·비용 재승인 전 제외 |
| Document Layout | KC `Import data` 마법사로 이 Layout 경로 구성 **불가**. 생성된 개체는 열람 가능 | Search REST `2026-10-01`, DI Layout, MI 과금, index projections·페이지/셀 검증 | **이 구현은 코드 필수.** 포털 일반 JSON 편집기를 쓰더라도 마법사 지원이나 무코드 재현을 뜻하지 않음 |
| 검색 인덱스 지식 원본·KB | 기존 인덱스 선택·KB 구성 UI (Preview); 세부 옵션은 화면별 조건부 | 같은 Search의 populated index·`sourceDataFields`, 두 원본과 `minimal` retrieval effort 고정 | UI가 원하는 옵션을 제공하지 않으면 코드 한 경로로만 생성. 빈 KB 금지 |
| FastAPI/SQLite·이미지 | 검증한 OCI 이미지 배포와 ACA revision·스케일·MI 설정 가능 | REST 계약·seed·승인 검증·트랜잭션·ACR 빌드는 구현/빌드 필요 | ACA는 기간계 목업. A/B 런타임이 아님 |
| ERP REST, PLM MCP, 정책·진단 | OpenAPI import, REST→MCP 선택 노출, 정책 편집·진단 가능 | 명세·정책 XML·읽기 검증용 MCP client/Job | ERP read-only. PLM read/write 분리, 전역 Frontend Response 0 bytes |
| 프로젝트 연결·Toolbox | `Manage → Project details → Connected resources`, `Build → Tools → Toolboxes`. 조회/모니터링 가능, 편집은 UI 조건부 | 전용 audience, agent identity, 기존 ERP OpenAPI connection, 승인 메타데이터·버전은 SDK/REST/azd로 재현 | Job의 APIM `tools/list` ≠ 후보 에이전트의 **공유 Toolbox** `tools/list` |
| A: 프롬프트 에이전트 | 프롬프트·모델 선택, 도구 연결, 테스트 가능 | 포털에 없는 세부 승인 필터·후보 검증은 SDK. `draft` (Preview) | client 승인 UI와 서버 영수증은 별도. 지시문만으로 쓰기 제한 불가 |
| A만: Memory | 해당 UI에서 제공되는 store/연결 확인; 생성 옵션은 **경로 확인 필요** | store 생성·TTL·사용자별 scope·삭제 검증은 SDK/REST | (Preview), KC 가능, 기본 OFF. 승인 권한·업무 사실 저장 안 함 |
| B: MAF Python hosted | 후보·버전·엔드포인트·트레이스·세션 상태 관찰. 사전 빌드 이미지가 필요 | Hosted 컨테이너 구현·ACR 빌드·Responses binding·승인 코드·digest 배포 | 관리형 호스팅과 MAF 코어가 제공돼도 개별 어댑터·draft의 (Preview) 경계는 별도 |
| 모델 가드레일·트레이스 | 정책 복사·연결·해당 모델/에이전트 조회, Traces/Logs 조회 가능 | 통제 보존의 정확한 비교, B의 OTel·보호 메타데이터 판독은 코드 | 모델 정책 ≠ agent `tool response` 중재 (Preview). 정상 대조군 ≠ 공격 차단 측정 |
| 배치 평가 | KC `Build → Evaluations`의 준비된 dataset 평가·결과 열람 가능. KC playground 평가와 다름 | 실제 두 슬롯 응답 수집, human trace 재채점, rev 분리, 결정적 근거 검사는 스크립트 | **배치 자체는 코드 전용이 아니다.** 포털에서 쓰기 대상 평가를 재호출하지 않음 |
| 레거시 노트북·Rev.D | 엔드포인트·변경 후 인덱서·인용 점검 가능 | Entra 호출, 승인 재개, 조건부 Blob 교체·이전 청크 선별/롤백은 코드 | 포털에서 업로드하고 `Run`만 눌러서는 C가 없어졌음을 보장할 수 없음 |

### A와 B 중 무엇을 택할까?

| 선택 기준 | A: Foundry prompt | B: MAF Python hosted |
|---|---|---|
| 담당자의 주요 변경 | 기준서 인용 지침·도구 선택을 포털에서 조정하는 팀 | 호출 전후 검사, 서버 측 승인 대기·재개, 텔레메트리·테스트를 코드로 통제하는 팀 |
| 운영 부담 | 자체 이미지·의존성 관리 없음. 클라이언트/업무 서버의 승인 책임은 남음 | 이미지 공급망, 의존성, identity·로그, 세션 CPU/메모리·idle 비용 관리 필요 |
| 고객 목표가 AKS일 때 | 포털 데모·업무 적합성 확인에 적합. 관리형 A를 AKS로 그대로 옮길 수 없음 | 런타임 코드 재사용 여지가 크지만 Foundry hosted 전용 인증·상태·호스트 어댑터를 교체해 검증 |
| 선택 규칙 | 표준 기능으로 인용·승인 거부·재개가 모두 입증되면 A부터 | 승인 메타데이터가 예상과 다를 때 호출 자체를 거부하는 등 맞춤 실행 제어가 필요하면 B |

**공정한 비교:** 같은 KB·동일한 Toolbox `default_version`·동일 모델·같은 C/D 시점, A/B별 격리 seed를 사용한다. 에이전트의 채팅 품질과 승인 통제를 따로 합격시킨다. 현재 라이브 A/B 측정이 **0/50**이므로 어느 쪽이 더 정확하거나 빠르다는 결론은 없다.

Learn: [기능별 출시 상태](https://learn.microsoft.com/en-us/azure/foundry/concepts/general-availability), [Layout 방식별 리전](https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-document-intelligence-layout#supported-regions), [Toolbox 지원표](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/toolbox#feature-support), [Hosted 승인 집행](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/use-toolbox-hosted-agent#enforce-tool-approval), [평가 리전](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-regions-limits-virtual-network).
