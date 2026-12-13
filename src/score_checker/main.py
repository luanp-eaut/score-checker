from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pdfplumber


@dataclass
class StudentCheckResult:
    student_name: str
    candidate_number: str
    component_scores: list[Decimal]
    total_score: Decimal
    is_valid: bool

    @staticmethod
    def fmt_vn(val: Decimal) -> str:
        s = format(val.normalize(), "f") if val == val.to_integral() else format(val, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s.replace(".", ",")

    @staticmethod
    def fmt_component(val: Decimal) -> str:
        return f"{val:.2f}".replace(".", ",")

    def to_log_block(self) -> str:
        parts_str = "; ".join(self.fmt_component(x) for x in self.component_scores)
        total_str = self.fmt_vn(self.total_score)
        status_str = "TRUE" if self.is_valid else "FALSE"
        return "\n".join(
            [
                f"Sinh viên: {self.student_name}",
                f"Số báo danh: {self.candidate_number}",
                f"Điểm thành phần ({len(self.component_scores)} điểm): {parts_str}",
                f"Điểm tổng: {total_str}",
                f"Kết quả: {status_str}",
            ]
        )


def parse_decimal(raw: str | None) -> Decimal | None:
    if not raw:
        return None
    cleaned = raw.strip().replace(",", ".")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def extract_student_info(page_text: str, page_num: int) -> tuple[str, str]:
    name_match = re.search(r"Họ và tên:\s*(.+?)(?=\s+Ngày sinh:|\n|$)", page_text)
    sbd_match = re.search(r"Số báo danh:\s*(\S+)", page_text)

    student_name = name_match.group(1).strip().rstrip(",") if name_match else f"Không rõ (trang {page_num})"
    candidate_number = sbd_match.group(1).strip() if sbd_match else "N/A"
    return student_name, candidate_number


def _normalize_cell(cell: str | None) -> str:
    return " ".join((cell or "").lower().split())


def find_score_column_index(table: list[list[str | None]]) -> int:
    max_cols = max((len(r) for r in table), default=0)
    for col_idx in range(max_cols):
        combined = " ".join(
            _normalize_cell(table[row_idx][col_idx])
            for row_idx in range(min(4, len(table)))
            if col_idx < len(table[row_idx])
        )
        if "điểm đánh giá" in combined:
            return col_idx

    # Dựa theo cấu trúc thực tế BM.T03: điểm nằm ở cột trước "Ghi chú" (thường là index 5 hoặc 3)
    for row in table[:3]:
        for idx, cell in enumerate(row):
            if _normalize_cell(cell) == "ghi chú" and idx >= 2:
                return idx - 1
    return 5 if max_cols > 5 else 3


def _extract_scores_from_table(table: list[list[str | None]]) -> list[Decimal]:
    score_col_idx = find_score_column_index(table)
    values: list[Decimal] = []

    for row in table:
        row_text = " ".join(_normalize_cell(c) for c in row if c)
        is_total_row = "tổng điểm" in row_text

        # Tìm giá trị điểm ở cột score_col_idx; nếu ô này rỗng thì tìm lân cận trong hàng
        candidate_indices = [score_col_idx] + [
            i for i in range(max(0, score_col_idx - 2), min(len(row), score_col_idx + 3)) if i != score_col_idx
        ]

        found_in_row: list[Decimal] = []
        for idx in candidate_indices:
            if idx >= len(row) or not row[idx]:
                continue
            # Bỏ qua cột thang điểm (thường là 10 ở dòng tổng điểm nếu có 2 số)
            for token in row[idx].splitlines():
                val = parse_decimal(token)
                if val is not None:
                    found_in_row.append(val)
            if found_in_row:
                break

        if not found_in_row:
            continue

        if is_total_row:
            # Ở dòng tổng điểm, nếu có nhiều số (ví dụ thang điểm 10 và điểm tổng 7,0), lấy số cuối
            values.append(found_in_row[-1])
        else:
            # Bỏ qua các hàng tiêu đề/mục lớn (STT 1, 2, 3...) vốn không có điểm đánh giá
            values.extend(found_in_row)

    return values


def _extract_scores_from_words(page) -> list[Decimal]:
    words = page.extract_words(keep_blank_chars=False)
    if not words:
        return []

    x_min, x_max = 350.0, 520.0
    header_y_bottom = 0.0

    for i, w in enumerate(words):
        window = " ".join(x["text"].lower() for x in words[i : i + 4])
        if "điểm đánh giá" in window:
            x_min = w["x0"] - 35
            x_max = words[min(i + 2, len(words) - 1)]["x1"] + 35
            header_y_bottom = max(x["bottom"] for x in words[i : i + 3])
            break

    total_y_bottom = None
    for i, w in enumerate(words):
        if w["text"].lower() == "tổng":
            nxt = words[i + 1]["text"].lower() if i + 1 < len(words) else ""
            if "điểm" in nxt:
                total_y_bottom = w["bottom"] + 8
                break

    candidates = []
    for w in words:
        if w["bottom"] <= header_y_bottom:
            continue
        if total_y_bottom is not None and w["top"] > total_y_bottom:
            continue
        center_x = (w["x0"] + w["x1"]) / 2
        if x_min <= center_x <= x_max:
            val = parse_decimal(w["text"])
            if val is not None:
                candidates.append((w["top"], w["x0"], val))

    candidates.sort(key=lambda item: (round(item[0], 1), item[1]))
    return [item[2] for item in candidates]


def check_page(page, page_num: int) -> StudentCheckResult | None:
    page_text = page.extract_text() or ""
    student_name, candidate_number = extract_student_info(page_text, page_num)

    raw_values: list[Decimal] = []
    for tbl in page.extract_tables() or []:
        joined = " ".join(_normalize_cell(cell) for row in tbl for cell in row)
        if "tổng điểm" in joined or ("điểm" in joined and "đánh giá" in joined):
            vals = _extract_scores_from_table(tbl)
            if len(vals) >= 2:
                raw_values = vals
                break

    if len(raw_values) < 2:
        raw_values = _extract_scores_from_words(page)

    if len(raw_values) < 2:
        raise ValueError(f"Trang {page_num} ({student_name}): không đủ dữ liệu điểm để kiểm tra.")

    component_scores = raw_values[:-1]
    total_score = raw_values[-1]
    is_valid = sum(component_scores, Decimal("0")) == total_score

    return StudentCheckResult(
        student_name=student_name,
        candidate_number=candidate_number,
        component_scores=component_scores,
        total_score=total_score,
        is_valid=is_valid,
    )


def run_check(pdf_path: Path, log_path: Path | None) -> list[StudentCheckResult]:
    results: list[StudentCheckResult] = []
    blocks: list[str] = []

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for idx, page in enumerate(pdf.pages, start=1):
            res = check_page(page, idx)
            if res is not None:
                results.append(res)
                block = res.to_log_block()
                blocks.append(block)
                # In ngay kết quả từng sinh viên để theo dõi tiến trình đang chạy
                print(f"[{idx}/{total_pages}]\n{block}\n", flush=True)

    log_content = "\n\n".join(blocks) + ("\n" if blocks else "")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(log_content, encoding="utf-8")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiểm tra tính đúng đắn bảng điểm trên phiếu chấm PDF.")
    parser.add_argument(
        "pdf_path",
        type=Path,
        help="Đường dẫn file PDF phiếu chấm (bắt buộc)",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=None,
        help="Đường dẫn file log xuất ra (mặc định: logs/result-<tên_pdf>.log)",
    )
    args = parser.parse_args()

    log_path = args.log if args.log is not None else Path("logs") / f"result-{args.pdf_path.stem}.log"

    results = run_check(args.pdf_path, log_path)
    false_count = sum(1 for r in results if not r.is_valid)

    # Sau khi hoàn thành chỉ in kết quả tổng hợp
    print(f"=== Tổng hợp: {len(results)} sinh viên | TRUE: {len(results) - false_count} | FALSE: {false_count} ===")
    print(f"Đã ghi log tại: {log_path}")


if __name__ == "__main__":
    main()