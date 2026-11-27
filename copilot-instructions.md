# 프로젝트: 설계 지식 에이전트 풀세트 데모 (중전기기 제조사 설계 부문)

## 목표
가상 회사 "Contoso Power Systems"(중전기기 제조, 가상)의 설계 엔지니어가
1) 설계 기준·지침과 사내 표준 규격을 근거(문서·조항·쪽)와 함께 찾고
2) PLM(도면·BOM)과 ERP(자재) 데이터를 조회해
3) 설계변경요청(ECR)을 승인 후 등록하는 에이전트를 만든다.
고객 목표 구조(문서는 Blob→AI Search, 기간계는 APIM의 MCP/API, 모델은 Foundry)를 작게 재현하는 것이 목적이다.
실제 고객명·문서·수치는 쓰지 않는다. 모든 문서·데이터는 가상이며 문서마다 "가상 데이터"라고 표기한다.

## 구성 요소
1. 문서: data/docs/ → Blob
2. 지식(Foundry IQ): 지식 베이스 1개
   - 포털 경로: Blob 지식 원본 (기본 추출)
   - 코드 경로: Document Layout 스킬(Document Intelligence) 인덱스 → 검색 인덱스 지식 원본
   - 레거시 .doc/.xls 처리 경로는 계획 단계에서 Learn 근거로 정한다
3. 기간계 목업: FastAPI + SQLite, REST만 구현 → Container Apps
   - ERP: 자재 조회, 대체 자재 조회 (읽기)
   - PLM: 도면 개정 조회, BOM 조회, ECR 조회(읽기), ECR 등록(쓰기)
4. APIM: 목업 API 가져오기 → ERP는 REST로, PLM은 "Expose an API as an MCP server"로 노출
5. Toolbox 1개: Foundry IQ + OpenAPI(ERP, APIM 경유) + MCP(PLM, APIM). ECR 등록만 require_approval=always
   (승인을 도구 단위로 설정할 수 없으면 APIM에서 읽기용·쓰기용 MCP 서버를 나눈다)
6. 에이전트 A: 포털에서 만드는 프롬프트 에이전트 (Memory는 선택)
7. 에이전트 B: MAF(Python) 호스티드 에이전트, 같은 Toolbox 사용, 승인 처리는 코드로
8. 관측: Application Insights (에이전트 트레이스 + APIM 진단)
9. 평가: 골든셋 20~30문항 배치 평가
10. 가드레일: 기본 정책 + 문서에 심은 간접 프롬프트 공격 1건 + 사용자 탈옥 시도 1건
11. 레거시 호출: 사내 포털을 흉내 낸 노트북에서 에이전트 API 호출

## 문서 특성 (고객 문서 특성을 흉내 낸다)
- Word/Excel/PPT/PDF 혼합, 파일당 3MB 이하, 한국어
- 기준서·지침 형식: 조항 번호, 표, 그림, 개정 이력
- 스캔 PDF(이미지뿐인 PDF) 1개, 스캔 이미지가 들어간 Word 1개, 레거시 .doc·.xls 각 1개
- Excel: 병합 셀, 다중 시트
- 같은 기준서의 개정판(Rev.D) 1개는 따로 보관 (갱신 시연용)

## 범위 밖
CAD 도면 생성, 도면 이미지 분석, MES·QMS, SharePoint 지식 원본, 멀티 에이전트·워크플로, 튜닝, 사설 네트워크(PE)

## 원칙
1. Azure 기능·제한·리전·상태는 Learn MCP(microsoft_docs_search/fetch)로 확인하고 URL을 남긴다. Learn이 GA라고 한 것만 GA로 쓰고 나머지는 (Preview)로 표기한다. 블로그·GitHub 글은 근거로 쓰지 않는다.
2. Korea Central 우선. 안 되는 기능만 대안 리전을 근거와 함께 제안하고, 데이터가 저장·처리되는 리전을 적는다.
3. 포털 우선으로 구성하되 Bicep/azd와 Python SDK로 재현 가능하게 한다.
4. 리소스 그룹 1개(rg-[prefix]-demo), 최소 SKU, 태그(owner, purpose=demo, delete-after), 삭제 절차 문서화. APIM은 MCP를 지원하는 v2 티어 우선.
5. Entra ID·관리 ID로 인증한다. 키·비밀은 코드와 커밋에 넣지 않고 프로젝트 연결이나 Key Vault에 둔다.
6. 리소스 생성·변경·삭제 전에는 무엇을 왜 하는지 보여주고 내 확인을 받는다.
7. 모든 작업은 docs/deploy-log.md에 시간순으로 기록한다 (명령, 결과, 걸린 시간, 실패와 조치).
8. 문서는 한국어로, 포털 메뉴 이름은 영어 UI 그대로 쓴다.
9. 고객 목표 구조와의 차이(모델의 APIM·PE 경유 호출, AKS 실행, Hub&Spoke)는 숨기지 않고 문서에 남긴다.