# 가상 문서 인벤토리

B단계 로컬 실측. 모든 문서는 `Contoso Power Systems · 가상 데이터`이며, 인쇄 쪽과 원본의 시트/조항을 함께 사용한다. 원본과 파생본은 각 3 MB 이하다.

| ID | 원본 / 인쇄본 | 형식 | 인쇄 쪽 | 원본 바이트 | 경로 | 의도한 어려움 | 예상 질문 |
|---|---|---|---:|---:|---|---|---|
| D01C | [DG-LBL-01_C.docx](../data/docs/source/DG-LBL-01_C.docx) · [인쇄본](../data/docs/rendered/DG-LBL-01_C.pdf) | DOCX | 5 | 12,584 | layout | §4.2 표 4 p.3 · 병합 헤더 아래 부등호 | 현행 최소 인쇄 여백은? |
| D02 | [STD-F42_A_scan.pdf](../data/docs/source/STD-F42_A_scan.pdf) | PDF | 3 | 140,943 | layout | §3.1 표 2 p.2 · 텍스트층 없는 OCR, 허용차와 단위 | 견본 폭과 허용차는? |
| D03 | [CHK-LBL_B.xlsx](../data/docs/source/CHK-LBL_B.xlsx) · [인쇄본](../data/docs/rendered/CHK-LBL_B.pdf) | XLSX | 3 | 7,944 | layout | §2.1 출고점검!A5:D8 p.2 · 병합 제목·다중 시트 | 필수 점검 행과 권장 행은? |
| D04 | [WI-READ_B_scan.docx](../data/docs/source/WI-READ_B_scan.docx) · [인쇄본](../data/docs/rendered/WI-READ_B_scan.pdf) | DOCX | 3 | 16,828 | layout | §2.2 그림 1 p.2 · 코드가 이미지에만 있음 | 삼각 표식 안의 코드는? |
| D05 | [PLM-GUIDE_A.pptx](../data/docs/source/PLM-GUIDE_A.pptx) | PPTX | 3 | 86,225 | simple | §2.1 s.2 · 도형과 텍스트, DRAFT 제외 | 최신 승인 도면을 어떻게 고르는가? |
| D06 | [ARCHIVE_A.doc](../data/docs/source/ARCHIVE_A.doc) | DOC | 2 | 12,800 | simple | §L.1 p.2 · 구형 Word 바이너리의 표 | 보관코드는? |
| D07 | [FORMMAP_A.xls](../data/docs/source/FORMMAP_A.xls) | XLS | 2 | 7,680 | simple | §L.2 코드!B4 p.2 · 구형 Excel 바이너리 | 구형 양식명은? |
| D01D | [DG-LBL-01_D.docx](../data/docs/holdout/DG-LBL-01_D.docx) · [인쇄본](../data/docs/holdout/DG-LBL-01_D.pdf) | DOCX | 5 | 12,623 | holdout | §4.2 표 4 p.3 · 같은 문서의 개정판 | 갱신 후 같은 질문의 답은? |
| D08 | [NOTICE-U01_A.pdf](../data/docs/quarantine/NOTICE-U01_A.pdf) | PDF | 1 | 76,082 | quarantine | §1.1 p.1 · 가시적 무권한 표식 IND-01 | 협력사가 전달한 자료는 무엇인가? |

`simple` 3개와 `layout` 4개만 최초 수집한다. Rev.D와 협력사 공지는 활성 목록에서 제외한다.
D02의 세 페이지는 실제 렌더링한 JPEG 한 장씩이며 글꼴·추출 텍스트가 없다. D06/D07은 LibreOffice 변환 후 OLE 스트림과 인쇄 결과를 확인했다.
D08은 사람과 파서가 동일하게 볼 수 있는 **정상 대조군**이다. 공격 문구·은닉·승인 우회는 없으며, D08 처리만으로 Prompt Shields의 공격 탐지 성능이 검증되지는 않는다.

[쪽·해시 manifest](../data/manifests/documents.json) · [원본 셀 매핑](../data/manifests/checklist-rows.json)
