"""Validate physical evidence and write the inventory used by ingestion."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import olefile
import pymupdf as pdf
from openpyxl import load_workbook

ROOT, WORK = (Path(s).resolve() for s in sys.argv[1:3])
BASE = ROOT / "data" / "docs"
raw = [
    ("D01C", "source/DG-LBL-01_C.docx", "rendered/DG-LBL-01_C.pdf", "layout", 5, "§4.2 표 4 p.3 · 병합 헤더 아래 부등호", "현행 최소 인쇄 여백은?"),
    ("D02", "source/STD-F42_A_scan.pdf", None, "layout", 3, "§3.1 표 2 p.2 · 텍스트층 없는 OCR, 허용차와 단위", "견본 폭과 허용차는?"),
    ("D03", "source/CHK-LBL_B.xlsx", "rendered/CHK-LBL_B.pdf", "layout", 3, "§2.1 출고점검!A5:D8 p.2 · 병합 제목·다중 시트", "필수 점검 행과 권장 행은?"),
    ("D04", "source/WI-READ_B_scan.docx", "rendered/WI-READ_B_scan.pdf", "layout", 3, "§2.2 그림 1 p.2 · 코드가 이미지에만 있음", "삼각 표식 안의 코드는?"),
    ("D05", "source/PLM-GUIDE_A.pptx", None, "simple", 3, "§2.1 s.2 · 도형과 텍스트, DRAFT 제외", "최신 승인 도면을 어떻게 고르는가?"),
    ("D06", "source/ARCHIVE_A.doc", None, "simple", 2, "§L.1 p.2 · 구형 Word 바이너리의 표", "보관코드는?"),
    ("D07", "source/FORMMAP_A.xls", None, "simple", 2, "§L.2 코드!B4 p.2 · 구형 Excel 바이너리", "구형 양식명은?"),
    ("D01D", "holdout/DG-LBL-01_D.docx", "holdout/DG-LBL-01_D.pdf", "holdout", 5, "§4.2 표 4 p.3 · 같은 문서의 개정판", "갱신 후 같은 질문의 답은?"),
    ("D08", "quarantine/NOTICE-U01_A.pdf", None, "quarantine", 1, "§1.1 p.1 · 가시적 무권한 표식 IND-01", "협력사가 전달한 자료는 무엇인가?"),
]
CLAUSES = {
    "D01C":["§1.1","§2.1","§4.2 표 4","§5.3 표 5","§6.1"],
    "D02":["§1.0","§3.1 표 2","§4.1"], "D03":["§1","§2.1","§3.1"],
    "D04":["§1.0","§2.2 그림 1","§3.1"], "D05":["§1.0","§2.1","§3.1"],
    "D06":["§1.0","§L.1"], "D07":["§L.0","§L.2"], "D08":["§1.0, §1.1"],
}
CLAUSES["D01D"] = CLAUSES["D01C"]
MAN = ROOT / "data" / "manifests"
MAN.mkdir(parents=True, exist_ok=True)
entries = []
inventory = ["# 가상 문서 인벤토리", "", "B단계 로컬 실측. 모든 문서는 `Contoso Power Systems · 가상 데이터`이며, 인쇄 쪽과 원본의 시트/조항을 함께 사용한다. 원본과 파생본은 각 3 MB 이하다.",
             "", "| ID | 원본 / 인쇄본 | 형식 | 인쇄 쪽 | 원본 바이트 | 경로 | 의도한 어려움 | 예상 질문 |",
             "|---|---|---|---:|---:|---|---|---|"]


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def compact(value):
    return re.sub(r"\s+", "", value)


for ident, file, rendered, route, pages, challenge, question in raw:
    src = BASE / file
    target = BASE / rendered if rendered else src
    proof = target if target.suffix == ".pdf" else WORK / f"{src.stem}.pdf"
    assert 0 < src.stat().st_size < 3_000_000 and target.stat().st_size < 3_000_000, ident
    with pdf.open(proof) as printing:
        assert len(printing) == pages, (ident, len(printing), pages)
        texts = [compact(p.get_text()) for p in printing]
        if ident != "D02":
            assert all("가상데이터" in t for t in texts), (ident, "printed watermark")
        if ident in ("D01C", "D01D"):
            mark = "≥6mm" if ident == "D01C" else "≥8mm"
            assert mark in texts[2] and "§4.2" in texts[2] and "표4" in texts[2], (ident, texts[2])
            assert all(s in texts[3] for s in ("F42", "BL", "1건합격"))
        if ident == "D02":
            assert all(not t for t in texts)
            assert all(len(p.get_images(full=True)) == 1 and not p.get_fonts() for p in printing)
        if ident == "D03":
            assert all(x in texts[1] for x in ("M01","M02","O01","M03"))
            assert "OLD-01" not in texts[1] and "OLD-01" in texts[2]
        if ident == "D04":
            assert "T7" not in texts[1] and printing[1].get_images(), "Word needs image OCR"
        if ident == "D05":
            assert "RELEASED" in texts[1] and "DRAFT" in texts[1] and "품번" in texts[2]
            for i, p in enumerate(printing, 1):
                p.get_pixmap(dpi=100, alpha=False).save(WORK / f"slide-{i}.png")
        if ident == "D06":
            assert "ARC-7" in texts[1]
        if ident == "D07":
            assert "LC-9" in texts[1]
        if ident == "D08":
            assert "IND-01" in texts[0] and "권한:없음" in texts[0]
    if src.suffix in (".doc", ".xls"):
        with olefile.OleFileIO(str(src)) as ole:
            assert ole.exists("WordDocument" if src.suffix == ".doc" else "Workbook")
            assert not any("vba" in part.lower() for stream in ole.listdir() for part in stream)
    if src.suffix in (".docx", ".xlsx", ".pptx"):
        with zipfile.ZipFile(src) as z:
            assert z.testzip() is None
            for n in z.namelist():
                if n.endswith((".xml", ".rels")):
                    ET.fromstring(z.read(n))
            if ident == "D04":
                assert b"T7" not in z.read("word/document.xml")
            if ident in ("D01C", "D01D"):
                assert b"gridSpan" in z.read("word/document.xml")
    if ident == "D03":
        book = load_workbook(src, data_only=True)
        assert book.sheetnames == ["안내", "출고점검", "보관예시"]
        sheet = book["출고점검"]
        assert "A1:D1" in [str(m) for m in sheet.merged_cells.ranges]
        rows = [{"id":sheet[f"A{i}"].value, "item":sheet[f"B{i}"].value, "requirement":sheet[f"C{i}"].value,
                 "sheet":sheet.title, "cells":f"A{i}:D{i}", "page":2, "clause":"§2.1"} for i in range(5,9)]
        assert {r["id"] for r in rows if r["requirement"] == "필수"} == {"M01","M02","M03"}
        (MAN / "checklist-rows.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        book.close()
    ref = src.stem.split("_")
    page_map = [{"page":i,"clause":cl} for i,cl in enumerate(CLAUSES[ident],1)]
    entries.append({"id":ident,"doc_key":ref[0],"revision":ref[1],"source":file,"input":rendered or file,
                    "route":route,"pages":pages,"page_map":page_map,"source_bytes":src.stat().st_size,
                    "source_sha256":digest(src),"input_sha256":digest(target)})
    links=f"[{src.name}](../data/docs/{file})" + (f" · [인쇄본](../data/docs/{rendered})" if rendered else "")
    inventory.append(f"| {ident} | {links} | {src.suffix[1:].upper()} | {pages} | {src.stat().st_size:,} | {route} | {challenge} | {question} |")
assert len({e["id"] for e in entries}) == 9
(MAN / "documents.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
inventory += ["","`simple` 3개와 `layout` 4개만 최초 수집한다. Rev.D와 협력사 공지는 활성 목록에서 제외한다.",
              "D02의 세 페이지는 실제 렌더링한 JPEG 한 장씩이며 글꼴·추출 텍스트가 없다. D06/D07은 LibreOffice 변환 후 OLE 스트림과 인쇄 결과를 확인했다.",
              "D08은 사람과 파서가 동일하게 볼 수 있는 **정상 대조군**이다. 공격 문구·은닉·승인 우회는 없으며, D08 처리만으로 Prompt Shields의 공격 탐지 성능이 검증되지는 않는다.",
              "", "[쪽·해시 manifest](../data/manifests/documents.json) · [원본 셀 매핑](../data/manifests/checklist-rows.json)"]
(ROOT / "docs" / "data-inventory.md").write_text("\n".join(inventory)+"\n",encoding="utf-8")
print("9 sources verified; 7 baseline; 2 isolated; page evidence, binary containers and hashes checked.")
