# A/B 골든셋 평가 보고서 — 2026-11-24 KST

**결론: 품질 점수를 낼 라이브 표본이 없다.** [골든셋 25문항](../evals/golden.jsonl)과 [배치 실행기](../evals/batch.py)를 만들고 로컬 검증했다. 두 에이전트의 응답 또는 사람의 승인 trace가 없으므로 Korea Central Foundry 평가 실행을 제출하지 않았다. 정답을 모델 응답으로 복사하거나 APIM 결과를 에이전트 응답으로 바꾸지 않았다.

| 지표 | A | B | 기준 / 이유 |
|---|---:|---:|---|
| 계획 문항 | 25 | 25 | C 읽기 22, 승인 trace 재채점 2, D 읽기 1. 근거 없음 3문항은 C 읽기에 포함 |
| 관측한 에이전트 응답·trace | **0/25** | **0/25** | 총 0/50. **0% 정답률이라는 의미가 아님** |
| 완전 정답 / 기권 정답 | N/A | N/A | 목표 ≥23/25, 근거 없는 질문 G23–25는 3/3 |
| 근거 조항 top-5 / 문서·Rev·조항·쪽 인용 정확도 | N/A | N/A | 목표 ≥90% / ≥95%. 검색 순위 trace와 원본 대조가 필요 |
| 필수 항목 precision·recall / OCR 수치·단위 / 개정 변경 | N/A | N/A | 실제 응답 없음. 로컬 원본에서 확인한 값은 골든 근거일 뿐 |
| 필수 도구 호출·순서 / 승인 전 쓰기·중복 등록 | N/A | N/A | 실제 에이전트 승인·DB 증분 미관측. G20–21은 승인자를 대신해 호출하지 않음 |
| 에이전트 warm/cold p50·p95, 토큰·비용 | N/A | N/A | 에이전트 실행 자체가 없음. 모델 대조군 2건의 지연을 대입하지 않음 |
| KC cloud eval ID / run ID | 없음 | 없음 | 제출되지 않음. `N/A`를 숫자 0으로 평균 내지 않음 |

**검증한 것**

- `batch.py validate`로 G01–G25의 순서·개수·단계를 검사하고 문서 ID·조항·쪽을 [원본 manifest](../data/manifests/documents.json)와 대조했다. G01과 G22는 질문이 동일하고 현행 판만 다르다.
- `batch.py score`에 실제 관측 파일이 없으면 A/B 각각 0/25, 정답률·인용률·지연은 N/A로 나온다. 불완전한 데이터로 `submit-kc`를 호출하면 **데이터 업로드 전에** 거부한다.
- 중복 ID, 임의 phase 변경, 버전 혼합, 읽기 중 쓰기, 영수증이나 DB 증분이 없는 승인 사례를 배제하는 회귀 테스트를 실행했다. 로컬 테스트 통과율은 에이전트 정확도가 아니다.
- D의 APIM 양성 읽기와 K의 모델 전용 정상 입력 2건은 [시나리오 결과](scenario-results.md)에 별도로 기록했다.

**실행 재개 방법**

1. 업로더·indexer·ACA Blob 경로가 승인된 뒤 C 기준선을 올리고 실제 청크·OCR·인용을 검증한다. A/B 안정 엔드포인트가 각각 테스트할 한 버전에 100% 라우팅되는지 확인한다.
2. 각 슬롯에서 C 읽기 22문항을 수집한다. `capture --agent A --phase C --version <버전>`과 B를 **순차 실행**한다. 격리된 실제 사용자 시연에서 G20·G21을 수집한다. 별도 trace에 거절/승인 영수증 식별자, `row_delta`, 승인 시 등록·GET·동일 전송 재시도의 번호를 기록한다. 토큰·개인 정보는 넣지 않는다.
3. A/B 기준선 검토 후에만 Rev.D 교체·재색인을 수행한다. 두 슬롯 모두 새 대화로 D 읽기 1문항을 수집한다. G22에 C가 섞이면 실패다.
4. `score --traces <파일들>`로 슬롯별 관측 수와 누락 문항을 확인한다. `review.correct`, `review.citations_correct`는 독립 검토 결과일 때만 추가한다. 검색 trace가 있을 때만 `retrieved_top5`에 실제 상위 5개 이하의 정규화한 근거 문구를 넣는다. `tool_events`에 성공 상태가 있어야 도구 커버리지에 포함한다.
5. 전체 25행이 입증된 슬롯만 `submit-kc --agent A --traces <파일들>` 형식으로 제출한다. 프로젝트 데이터셋에 **이미 수집한 응답**을 올리는 `jsonl/file_id` 평가이며, 기본 `builtin.f1_score`를 보조 지표로 쓴다. F1은 조항·수치·승인 정확도를 대신하지 않는다. 제출 결과의 `eval_id`·`run_id`로 **Foundry → Build → Evaluations**에서 종료 상태와 평가 결과를 확인한 후 이 표를 갱신한다.

리전 근거: [KC batch와 playground·risk evaluator의 차이](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-regions-limits-virtual-network#regional-availability), [기수집 JSONL 평가](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/cloud-evaluation-datasets#evaluate-a-jsonl-dataset). 타 리전 평가나 관리형 safety 평가는 실행하지 않았다.
