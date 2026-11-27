# Azure AI Integration Demo

가상 제조사 Contoso Power Systems의 설계 검토 데모입니다. “납기 18일인 라벨을 7일짜리로 바꿀 수 있을까?”라는 질문을 따라, 설계 기준서를 검색하고 ERP·PLM 데이터를 대조한 뒤 사람의 승인을 받아 변경요청(ECR)을 등록하는 흐름을 다룹니다.

- **문서 검색:** Blob Storage → Azure AI Search / Document Layout → Foundry IQ. 원문 조항·개정·인쇄 쪽을 답의 근거로 사용합니다.
- **업무 도구:** API Management가 FastAPI/SQLite 목업의 ERP는 OpenAPI로, PLM은 읽기·쓰기 MCP 서버로 나눠 노출합니다. ECR 등록만 사람의 승인이 필요합니다.
- **에이전트 비교:** Foundry 프롬프트 에이전트(A)와 Microsoft Agent Framework 기반 호스티드 에이전트(B)가 같은 도구를 쓰도록 설계했습니다.

**검증 범위(2026-11-24):** APIM을 통한 실제 BOM 조회와 호스티드 이미지 빌드는 성공했습니다. Blob 접근 제한으로 문서 색인과 A/B 종단 간 시연·배치 평가는 실행하지 않았습니다. [실행 결과](docs/scenario-results.md)에서 실측과 설계 목표를 구분해 볼 수 있습니다.

### 시작하기

1. [데모 개요](docs/demo-overview.md)와 [15분 발표 대본](docs/demo-script.md)으로 업무 흐름을 확인하세요.
2. [재현 체크리스트](docs/repro-checklist.md)에서 시작해 [포털 가이드](docs/portal-guide.md) 또는 [코드 가이드](docs/code-guide.md)를 따라가세요. 새 리소스 그룹의 권한·네트워크·예산을 확인하기 전에는 배포하지 마세요.
