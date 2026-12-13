from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

COLUMNS = ["SBD", "Mã SV", "Họ và Tên", "Mã đề", "điểm", "bằng chữ"]

KNOWN_WORDS = {
    "không",
    "một",
    "hai",
    "ba",
    "bốn",
    "tư",
    "năm",
    "lăm",
    "sáu",
    "bảy",
    "bẩy",
    "tám",
    "chín",
    "mười",
    "tròn",
    "rưỡi",
    "phẩy",
    "linh",
    "lẻ",
}


@dataclass
class StudentSummary:
    sbd: str
    ma_sv: str
    ho_ten: str
    ma_de: str
    diem: str
    bang_chu: str


def _clean_score_words(raw_line: str) -> str:
    tokens: list[str] = []
    for tok in raw_line.strip().split():
        low = tok.lower().strip(",.;:")
        if low in KNOWN_WORDS:
            tokens.append(tok.strip(",.;:"))
        else:
            break
    return " ".join(tokens) if tokens else raw_line.strip()

def save_to_excel(records: list[StudentSummary], excel_path: Path) -> None:
    excel_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "TongHopDiem"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")

    ws.append(COLUMNS)
    for col_idx in range(1, len(COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for rec in records:
        ws.append([rec.sbd, rec.ma_sv, rec.ho_ten, rec.ma_de, rec.diem, rec.bang_chu])

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        row[0].alignment = Alignment(horizontal="center")
        row[1].alignment = Alignment(horizontal="center")
        row[2].alignment = Alignment(horizontal="left")
        row[3].alignment = Alignment(horizontal="center")
        row[4].alignment = Alignment(horizontal="center")
        row[5].alignment = Alignment(horizontal="left")

    widths = {
        "A": 10,
        "B": 14,
        "C": 26,
        "D": 10,
        "E": 10,
        "F": 16,
    }
    for col_letter, width in widths.items():
        ws.column_dimensions[col_letter].width = width

    wb.save(excel_path)

def _extract_word_score_from_tables(tables: list[list[list[str | None]]]) -> str:
    for tbl in tables:
        for row in tbl:
            for cell in row:
                if not cell or "ghi bằng chữ" not in cell.lower():
                    continue
                lines = [ln.strip() for ln in cell.splitlines() if ln.strip()]
                for i, ln in enumerate(lines):
                    if "ghi bằng chữ" in ln.lower():
                        for candidate in lines[i + 1 :]:
                            if candidate.upper().startswith("BM."):
                                continue
                            cleaned = _clean_score_words(candidate)
                            if cleaned:
                                return cleaned
    return ""


def extract_student_summary(
    page_text: str,
    page_num: int,
    tables: list[list[list[str | None]]] | None = None,
) -> StudentSummary:
    sbd_match = re.search(r"Số báo danh:\s*(\S+)", page_text)
    ma_sv_match = re.search(r"Mã sinh viên:\s*(\S+)", page_text)
    name_match = re.search(
        r"Họ và tên:\s*(.+?)(?=\s+Ngày sinh:|\s+Mã sinh viên:|\s+Số báo danh:|\n|$)",
        page_text,
    )
    topic_match = re.search(r"Đề tài\s+(\d+)", page_text)
    num_score_match = re.search(r"Ghi bằng số\s*\n\s*([0-9]+(?:[.,][0-9]+)?)", page_text)

    sbd = sbd_match.group(1).strip() if sbd_match else ""
    ma_sv = ma_sv_match.group(1).strip() if ma_sv_match else ""
    ho_ten = name_match.group(1).strip().rstrip(",") if name_match else f"Không rõ (trang {page_num})"
    ma_de = topic_match.group(1).strip() if topic_match else ""
    diem = num_score_match.group(1).strip() if num_score_match else ""

    bang_chu = _extract_word_score_from_tables(tables or [])
    if not bang_chu:
        word_score_match = re.search(r"Ghi bằng chữ\s*\n+(?:BM\.\S+\s*\n+)?(.+)", page_text)
        if word_score_match:
            bang_chu = _clean_score_words(word_score_match.group(1))

    return StudentSummary(
        sbd=sbd,
        ma_sv=ma_sv,
        ho_ten=ho_ten,
        ma_de=ma_de,
        diem=diem,
        bang_chu=bang_chu,
    )


def run_export(pdf_path: Path, excel_path: Path) -> list[StudentSummary]:
    records: list[StudentSummary] = []

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for idx, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            tables = page.extract_tables() or []
            rec = extract_student_summary(page_text, idx, tables)
            records.append(rec)
            print(
                f"[{idx}/{total_pages}] SBD: {rec.sbd} | Mã SV: {rec.ma_sv} | "
                f"Họ và Tên: {rec.ho_ten} | Mã đề: {rec.ma_de} | "
                f"Điểm: {rec.diem} ({rec.bang_chu})",
                flush=True,
            )

    save_to_excel(records, excel_path)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Xuất bảng điểm tổng hợp từ file PDF phiếu chấm ra Excel.")
    parser.add_argument(
        "pdf_path",
        type=Path,
        help="Đường dẫn file PDF phiếu chấm (bắt buộc)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Đường dẫn file Excel xuất ra (mặc định: output/summary-<tên_pdf>.xlsx)",
    )
    args = parser.parse_args()

    excel_path = args.out if args.out is not None else Path("output") / f"summary-{args.pdf_path.stem}.xlsx"
    records = run_export(args.pdf_path, excel_path)

    print(f"=== Tổng hợp: Đã xuất {len(records)} sinh viên ra file: {excel_path} ===")


if __name__ == "__main__":
    main()