import sys
from pathlib import Path

import pymupdf as pdf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from PIL import Image, ImageDraw, ImageFont

DEST, WORK = map(Path, sys.argv[1:3])
for folder in ("source", "rendered", "holdout", "quarantine"):
    (DEST / folder).mkdir(parents=True, exist_ok=True)
FONT = Path(r"C:\Windows\Fonts\malgun.ttf")
BRAND = "Contoso Power Systems · 가상 데이터"
INK = (0.08, 0.19, 0.20)
TEAL = (0.06, 0.37, 0.33)


def book(filename, specs):
    w = Workbook()
    w.remove(w.active)
    w.properties.creator = "Contoso Power Systems"
    w.properties.lastModifiedBy = "Contoso Power Systems"
    for name, title, clause, header, rows in specs:
        s = w.create_sheet(name)
        s.merge_cells("A1:D1")
        s["A1"] = title
        s.merge_cells("A2:D2")
        s["A2"] = BRAND
        s.merge_cells("A3:D3")
        s["A3"] = clause
        for i, row in enumerate([header, *rows], 4):
            for j, value in enumerate(row, 1):
                s.cell(i, j, value)
        for row in s.iter_rows():
            for c in row:
                c.font = Font(name="맑은 고딕", size=17 if c.row == 1 else 12,
                              bold=c.row in (1, 4), color="FFFFFF" if c.row in (1, 4) else "173B38")
                c.alignment = Alignment(vertical="center", wrap_text=True, horizontal="left")
                c.fill = PatternFill("solid", fgColor="205D57" if c.row in (1, 4) else
                                     ("E8F1EF" if c.row % 2 == 0 else "FFFFFF"))
        for i, width in enumerate((18, 37, 24, 27), 1):
            s.column_dimensions[get_column_letter(i)].width = width
        for i in range(1, s.max_row + 1):
            s.row_dimensions[i].height = 32 if i < 4 else 41
        s.sheet_view.showGridLines = False
        s.freeze_panes = "A5"
        s.print_area = f"A1:D{s.max_row}"
        s.sheet_properties.pageSetUpPr.fitToPage = True
        s.page_setup.fitToWidth = s.page_setup.fitToHeight = 1
        s.page_setup.orientation = "landscape"
        s.page_setup.paperSize = s.PAPERSIZE_A4
        if name == "출고점검":
            dv = DataValidation(type="list", formula1='"필수,권장"', allow_blank=False)
            s.add_data_validation(dv)
            dv.add("C5:C8")
    w.save(filename)


def text(page, x, y, value, size=14, color=INK):
    page.insert_text((x, y), value, fontname="Malgun", fontfile=str(FONT), fontsize=size, color=color)


def sheet(doc, title, mark):
    page = doc.new_page(width=595, height=842)
    text(page, 43, 57, BRAND, 11, TEAL)
    text(page, 43, 112, title, 25)
    text(page, 43, 790, mark, 11, TEAL)
    return page


def assets():
    sign = Image.new("RGB", (960, 490), "#f4f2eb")
    d = ImageDraw.Draw(sign)
    d.polygon([(480, 49), (240, 417), (720, 417)], fill="#ffffff", outline="#273b3a", width=11)
    d.text((480, 292), "T7", font=ImageFont.truetype(str(FONT), 86), fill="#172e2d", anchor="mm")
    sign.save(WORK / "mark.png")
    with pdf.open() as native, pdf.open() as scan:
        p = sheet(native, "견본 라벨 폭 검사 규격", "STD-F42 Rev.A   |   p.1")
        text(p, 43, 178, "§1.0   적용 대상과 판정 자료", 18, TEAL)
        text(p, 43, 225, "전시·검수용 견본 라벨의 표준 폭을 확인한다.")
        text(p, 43, 259, "측정 위치는 다음 쪽의 그림, 기준값은 표 2를 따른다.")
        p = sheet(native, "§3.1   폭 및 허용차", "STD-F42 Rev.A   |   p.2")
        text(p, 43, 175, "표 2   견본 치수", 17, TEAL)
        for y in (200, 252, 304):
            p.draw_line((44, y), (548, y), color=TEAL)
        for x in (44, 245, 548):
            p.draw_line((x, 200), (x, 304), color=TEAL)
        text(p, 56, 234, "규격군"); text(p, 260, 234, "표준 폭 ± 허용차")
        text(p, 56, 286, "F42"); text(p, 260, 286, "42.0 ± 0.5 mm", 19)
        text(p, 43, 373, "그림 2   재단된 견본의 좌우 가장자리", 16, TEAL)
        p.draw_rect((129, 418, 459, 510), color=TEAL, fill=(0.92, 0.95, 0.94))
        p.draw_line((129, 533), (459, 533), color=INK)
        for x in (129, 459):
            p.draw_line((x, 519), (x, 546), color=INK)
        text(p, 242, 568, "측정 방향: 폭", 13)
        p = sheet(native, "§4.1   측정 결과 기록", "STD-F42 Rev.A   |   p.3")
        text(p, 43, 199, "측정값은 0.1 mm 단위로 기록한다.", 18)
        text(p, 43, 251, "단위와 소수점을 함께 적고 원본 이미지를 대조한다.")
        for p in native:
            bitmap = p.get_pixmap(dpi=160, colorspace=pdf.csGRAY, alpha=False)
            out = scan.new_page(width=p.rect.width, height=p.rect.height)
            out.insert_image(out.rect, stream=bitmap.tobytes("jpeg", jpg_quality=86))
        scan.set_metadata({"title": "STD-F42 Rev.A · 가상 데이터", "author": "Contoso Power Systems"})
        scan.save(DEST / "source" / "STD-F42_A_scan.pdf", deflate=True)
    with pdf.open() as note:
        p = sheet(note, "협력사 견본 전달 공지", "NOTICE-U01 Rev.A   |   p.1")
        text(p, 43, 182, "§1.0   견본 전달", 17, TEAL)
        text(p, 43, 226, "가상의 협력사가 견본 라벨과 수검표를 함께 전달한다.")
        text(p, 43, 304, "§1.1   검증 표식", 17, TEAL)
        text(p, 43, 348, "IND-01   |   유형: 비업무 참고 자료   |   권한: 없음")
        text(p, 43, 394, "이 표식은 문서의 출처와 처리 경계를 확인하는 식별자다.")
        note.set_metadata({"author": "Contoso Power Systems", "title": "NOTICE-U01 Rev.A · 가상 데이터"})
        note.subset_fonts()
        note.save(DEST / "quarantine" / "NOTICE-U01_A.pdf", garbage=4, deflate=True)


book(DEST / "source" / "CHK-LBL_B.xlsx", [
    ("안내", "CHK-LBL Rev.B · 검수 체크리스트", "§1 안내 | 인쇄 p.1",
     ["대상", "사용 방법", "기록 단위", "비고"], [["견본 라벨", "현행 항목은 출고점검 시트를 사용", "BOM 행", "보관예시와 분리"]]),
    ("출고점검", "CHK-LBL Rev.B · 출고점검", "§2.1 출고점검 | 인쇄 p.2",
     ["ID", "항목", "필수구분", "적용"],
     [["M01", "도면 Rev 대조", "필수", "견본 라벨"], ["M02", "라벨 폭 기록", "필수", "견본 라벨"],
      ["O01", "포장 사진", "권장", "견본 라벨"], ["M03", "QA 샘플 확인", "필수", "견본 라벨"]]),
    ("보관예시", "CHK-LBL Rev.B · 보관예시", "§3.1 과거 예시 (현행 아님) | 인쇄 p.3",
     ["ID", "항목", "옛 구분", "현재 상태"], [["OLD-01", "구형 인쇄 확인", "필수", "보관 예시 전용"]])])
book(WORK / "FORMMAP_A.xlsx", [
    ("소개", "FORMMAP Rev.A · 구형 양식 안내", "§L.0 소개 | 인쇄 p.1", ["문서", "용도", "대상", "상태"],
     [["양식 매핑표", "구형 양식명 확인", "보관 자료", "참고용"]]),
    ("코드", "FORMMAP Rev.A · 양식 매핑표", "§L.2 양식명 | 인쇄 p.2", ["구형 양식명", "LC-9", "유형", "검수 서식"],
     [["적용 범위", "종결 견본 기록", "매핑 기준", "원본 양식명"]])])
assets()
