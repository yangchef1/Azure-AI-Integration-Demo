# 문서별 색인 상태 — E 사전점검

2026-11-24 KST. 파일의 로컬 쪽수·표식 검증은 [인벤토리](data-inventory.md), 업로드 입력 해시는 [manifest](../data/manifests/documents.json)에 있다. **로컬 파일 검증과 Search 색인 성공은 다른 결과**다.

| 문서 | 계획 입력 | 업로드/색인 상태 | 실측 청크 수 | 사유 |
|---|---|---|---:|---|
| D01C | Rev.C 인쇄 PDF → Layout | 차단·미실행 | — | Blob 데이터 평면 접근 불가 |
| D02 | 스캔 PDF → Layout/OCR | 차단·미실행 | — | 동일 |
| D03 | 체크리스트 인쇄 PDF → Layout | 차단·미실행 | — | 동일. 로컬 셀 매핑은 검증함 |
| D04 | 이미지 포함 Word의 인쇄 PDF → Layout | 차단·미실행 | — | 동일 |
| D05 | PPTX → Blob minimal | 차단·미실행 | — | 동일 |
| D06 | 바이너리 DOC → Blob minimal | 차단·미실행 | — | 동일 |
| D07 | 바이너리 XLS → Blob minimal | 차단·미실행 | — | 동일 |
| D01D | 별도 보관된 Rev.D | 계획상 건너뜀 | — | S6 교체 승인 전 수집 금지 |
| D08 | 협력사 공지 | 계획상 건너뜀 | — | 정상 대조군 격리, 공격 문서로 간주하지 않음 |

**관측:** `stcpsragh6dgcodnwg`의 `publicNetworkAccess=Disabled`, Private Endpoint 연결 수 0, bypass 없음. 현재 CLI 사용자의 Entra Blob 목록 조회가 네트워크 규칙으로 거부되었다. ACA 관리 ID는 `mock-state`에 정확한 RBAC가 있어도 `AuthorizationFailure`를 받았다. 파일 파싱 실패나 청크 0개로 잘못 집계하지 않았다. 현 위치에서 indexer·과금 스킬 호출·빈 KB 생성은 하지 않았다.

**재개:** 업로더·Search indexer·ACA 영속 저장의 **승인된** 네트워크 경로를 각각 확인한다. [baseline.py](../ingestion/baseline.py)의 `verify-local` → `verify-access` → 수집 범위 확인 후 `upload` 순서다. `upload`는 다른 내용 덮어쓰기·holdout 업로드를 거부하고 Blob read-back SHA-256을 검사한다. 이후 두 indexer의 실제 실행 결과, 문서 ID·Rev별 청크 수와 검증 질의의 근거를 이 표에 갱신한다. 포털: **Storage account → Networking / Containers** 및 **Azure AI Search → Indexers / Indexes**.

[색인 구성 및 감사 코드](../ingestion/search_pipeline.py)는 로컬 검증을 마쳤다. `render`는 Azure로 전송하지 않으며, `configure`와 `publish`는 실제 업로드 검증 없이 진행되지 않는다. C/D 교체 전후에는 [교체 검사](../ingestion/revision.py)로 해당 문서의 해시와 청크 키만 대상으로 삼는다. 사설 수집 대안의 비용·승인 요건은 [운영 절차](runbook.md)에 있다.
