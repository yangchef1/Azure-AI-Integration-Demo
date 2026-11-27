# `rg-[prefix]-repro` 재현 체크리스트

재현 작업일: ________　운영자: ________　승인 참조: ________　대상 RG: `rg-________-repro`　삭제 예정(KST): ________

**새 환경용 빈 기록지다.** 원본 `rg-cpsrag-demo`를 고르거나 재배포·삭제하지 않는다. [원본 점검표](./portal-check.md)의 직접 확인 칸은 작성 시 **0/42 입력**이었다. 아래 칸도 증거를 본 사람이 표시한다. 권한 오류는 ‘없음’이 아니며, 실행하지 않은 것은 ‘성공’도 ‘0점’도 아니다.

| 통과 | 순서 / 확인할 일 | 증거·ID·시각 (비밀 제외) | 중단 기준 |
|:---:|---|---|---|
| [ ] | 01. 새 디렉터리/구독 확인, 새 `prefix`(소문자·숫자)와 정확한 RG 이름·Resource ID를 대조. 별도 작업 폴더와 빈 azd 환경 사용 |  | 원본 RG/기존 `.azure` 값 또는 공유 RG와 겹침 |
| [ ] | 02. 잔여 예산·통화·운영시간·delete-after·담당자 확정. 48h 기본 약 USD 46(세전 추정), RG 예산 50/80/100% 알림 |  | 알림을 과금 중지로 간주, 네트워크/SKU 변경에 추가 승인 없음 |
| [ ] | 03. KC 모델/버전·쿼터·추론 범위, 서비스 공급자·배포권한·RBAC 할당자·Entra 앱 등록 권한 확인 |  | Global 추론 미승인, 쿼터 부족, 타 리전 자동 선택 |
| [ ] | 04. **업로더→Blob, Search MI→Blob/DI·임베딩, ACA MI→`mock-state`** 경로를 주체별 승인. 배포 후 실제 데이터 작업으로 재검증 |  | Public access Disabled + PE 0에서 403. 공개 전환·키 사용으로 통과시키지 않음 |
| [ ] | 05. [포털 §1–2](./portal-guide.md)로 RG·태그·Basic 프로젝트 `design`, `design-chat`/`design-embedding` 생성. `Deployments`에서 충돌 없이 성공 확인 |  | 오래된 계정·다른 배포 유형·상태 불일치 |
| [ ] | 06. Storage Hot/LRS/비공개 3개 컨테이너, Search Basic 1×1, ACR Basic, ACA 환경, APIM Basic v2, LAW/App Insights·관리 ID·세부 역할 대조 |  | 구독 광역 Owner로 데이터 접근 대체, admin key 또는 ACR admin 사용자 사용 |
| [ ] | 07. 인벤토리 9개·인쇄본 4개·파일당 3 MB 이하 확인. minimal **3개**, Layout **4개**만 새 컨테이너에 올리고 `doc_id/revision/sha256`와 read-back 일치 |  | D01D/D08 노출, 소스·인쇄본 이중 업로드, 해시 불일치 |
| [ ] | 08. 새 단일 테넌트 API 등록·audience, 새 ACR의 두 이미지 digest, 목업 MI·환경변수·0–1 replica 확인. `/health` 200 / 무인증 업무 GET 401 |  | 등록되지 않은 audience, 다른 RG의 identity, 공유키·익명 업무 경로 |
| [ ] | 09. APIM 정책 **먼저**, ERP/PLM/사람 전용 REST 분리, `plm-read` 3개·`plm-write` 1개. 진단 front/back × req/res **0 bytes**. 새 Job 실행에서 `tools/list`, `getBom(DR-410,C)` 두 행 |  | 거절돼야 할 호출 성공, MCP POST로 ECR 실행을 추정, 응답 본문 접근 |
| [ ] | 10. E: 승인된 Blob 접근과 indexer 이력 확인. `cps-simple`, `cps-layout-v1`/`cps-layout-skill`/`cps-layout-indexer`, `cps-layout`, KB `cps-design-kb`에 원본 **2개** |  | 하나라도 파싱·OCR·쪽/셀 누락. 빈 KB나 `standard` 해외 추출로 대체 |
| [ ] | 11. 실제 파일별 청크·원본 해시·Rev/쪽·표 인용 검사. 스캔 42.0 ± 0.5 mm와 체크리스트 원본 행을 대조 |  | 로컬 파일/목업 답을 색인 성공으로 계산 |
| [ ] | 12. F: 연결 target·audience·identity 확인. 공유 Toolbox 버전 고정, candidates에 필요한 역할 할당. 각 후보 컨텍스트 `tools/list` 7개 중 `plm_write.createEcr`만 `always` |  | 미지의 도구·누락된 승인 metadata, 프로젝트 MI를 agent OID로 대체 |
| [ ] | 13. G/H: A 지시문·B 1 vCPU/2 GiB·digest·Responses·예상 외 도구 거부. 후보와 release 구분; 확인한 단일 버전에 100% 라우팅. B 앱 설정에 `FOUNDRY_` 접두사 없음 |  | draft 대신 자동 release, 후보 표면 미검증. Memory는 동의 없으면 OFF |
| [ ] | 14. 모델 가드레일 기본 필터 유지 + 직접/간접 Prompt 차단. App Insights에 프로젝트 MI 연결, B agent telemetry 권한 확인. 실제 정상 대조군·추적을 별도 기록 |  | 정상 대조군으로 공격 탐지율을 주장, 로그에 본문·승인자 토큰 저장 |
| [ ] | 15. C 단계에서 **두 슬롯 모두** S1–S5, S9. 읽기·인용, 거절 전후 증분 0, 새 승인된 변경 정확히 1건 및 GET·동일 재시도 검증 |  | 지정된 사람 승인자/`Ecr.Review`/영속 저장 없음. 시스템/모델 자동 승인 금지 |
| [ ] | 16. K: A/B 잠시 비활성, C 증거 보관, 승인 후 D 교체·재색인. 이전 C 청크 0 검증 → 새 대화 S6(8 mm, Rev.D p.3), 실패 시 중지·C 복구 |  | C/D 혼합, S1을 재사용한 대화 캐시, 판본 확인 없이 재개 |
| [ ] | 17. J: 각 슬롯 C 읽기 22 + 사람 trace 2 + D 읽기 1 = 25, 합계 50개. KC 재채점 dataset/run ID·지표·기권 3개 기록 |  | 응답이 없는 질문을 0점/정답으로 기록, 평가기가 실제 POST를 재실행 |
| [ ] | 18. 증적 보존 승인 → 세션·자동 작업 종료 → **새 repro RG만** 삭제 승인. 삭제 후 RG 부재·잔존 비용 및 RG 밖 전용 Entra 등록/서비스 주체/위임 정리 재확인 |  | 공유 연결·테넌트 권한·원본 RG까지 삭제, 청구 반영 전에 비용 종료 단정 |

**인수 결정:** □ 완전 재현　□ 부분 재현(중단 행 번호: ___)　□ 미실행. 클라우드 run ID/승인 영수증/관련 비용 확인 위치: ________.

[포털에서 따라 하기](./portal-guide.md) · [새 RG용 명령과 보호 검사](./code-guide.md) · [포털/코드 선택](./portal-vs-code.md) · [고객 이관 시 달라지는 점](./customer-gap.md)
