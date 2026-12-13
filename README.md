# Score Checker (`score-checker`)

Công cụ dòng lệnh bằng Python giúp tự động kiểm tra tính chính xác của bảng điểm chấm thi (mẫu biểu `BM.T03`) và trích xuất bảng điểm tổng hợp từ file PDF ra định dạng log và Excel (`.xlsx`).

---

## 1. Tính năng chính

1. **Kiểm tra cộng điểm phiếu chấm (`src/score_checker/main.py`)**:
   - Đọc từng trang phiếu chấm của sinh viên trong file PDF.
   - Trích xuất họ tên, số báo danh, danh sách các điểm thành phần ở cột **Điểm đánh giá** và giá trị ở hàng **Tổng điểm (1)+(2)+(3)**.
   - Tính tổng bằng số thập phân chính xác (`decimal.Decimal`, hỗ trợ định dạng dấu phẩy `,` của Việt Nam) để đối chiếu với điểm tổng ghi trên phiếu (`TRUE` / `FALSE`).
   - Hiển thị tiến độ trực tiếp từng sinh viên trên terminal và lưu chi tiết ra file `logs/result-<tên_file_pdf>.log`.

2. **Xuất bảng điểm tổng hợp ra Excel (`src/score_checker/export_excel.py`)**:
   - Trích xuất thông tin tổng hợp của toàn bộ sinh viên trong file PDF gồm: `SBD`, `Mã SV`, `Họ và Tên`, `Mã đề`, `điểm` (bằng số) và `bằng chữ`.
   - Xuất ra file Excel được định dạng sẵn tại `output/summary-<tên_file_pdf>.xlsx`.

---

## 2. Cấu trúc thư mục dự án

```text
score-checker/
├── data/                         # Thư mục chứa các file PDF phiếu chấm đầu vào
│   └── FILE_NAME.pdf
├── logs/                         # Thư mục chứa file log kết quả kiểm tra
│   └── result-FILE_NAME.log
├── output/                       # Thư mục chứa file Excel tổng hợp xuất ra
│   └── summary-FILE_NAME.xlsx
├── src/
│   └── score_checker/
│       ├── __init__.py
│       ├── main.py               # Script kiểm tra cộng điểm thành phần
│       └── export_excel.py       # Script xuất bảng điểm tổng hợp ra Excel
├── pyproject.toml                # Cấu hình dự án và danh sách thư viện (uv)
├── uv.lock
└── README.md
```

---

## 3. Yêu cầu hệ thống & Cài đặt

Dự án sử dụng trình quản lý gói **[uv](https://docs.astral.sh/uv/)** và Python $\ge 3.12$.

### Cài đặt thư viện phụ thuộc

Di chuyển vào thư mục gốc của dự án và chạy lệnh đồng bộ môi trường:

```bash
uv sync
```

*(Nếu khởi tạo mới từ đầu, cài đặt hai thư viện chính bằng lệnh: `uv add pdfplumber openpyxl`)*

---

## 4. Hướng dẫn sử dụng

### A. Kiểm tra tính đúng đắn của bảng điểm (`main.py`)

Chạy lệnh với **1 tham số bắt buộc** là đường dẫn tới file PDF:

```bash
uv run python src/score_checker/main.py data/FILE_NAME.pdf
```

* **Tùy chọn đường dẫn file log đầu ra (`--log`)**:
  ```bash
  uv run python src/score_checker/main.py data/FILE_NAME.pdf --log logs/custom_result.log
  ```
* **Định dạng file log (`logs/result-FILE_NAME.log`)**:
  ```text
  Sinh viên: Nguyễn Văn An
  Số báo danh: 268
  Điểm thành phần (14 điểm): 0,50; 0,75; 0,50; 0,50; 0,25; 0,25; 0,50; 0,25; 0,50; 0,25; 0,75; 1,00; 0,50; 0,50
  Điểm tổng: 7,0
  Kết quả: TRUE
  ```

---

### B. Xuất bảng điểm tổng hợp ra Excel (`export_excel.py`)

Chạy lệnh với **1 tham số bắt buộc** là đường dẫn tới file PDF:

```bash
uv run python src/score_checker/export_excel.py data/FILE_NAME.pdf
```

* **Tùy chọn đường dẫn file Excel đầu ra (`--out`)**:
  ```bash
  uv run python src/score_checker/export_excel.py data/FILE_NAME.pdf --out output/bang_diem.xlsx
  ```
* **Cấu trúc bảng Excel xuất ra (Sheet `TongHopDiem`)**:

| SBD | Mã SV | Họ và Tên | Mã đề | điểm | bằng chữ |
| :---: | :---: | :--- | :---: | :---: | :--- |
| 298 | 20230958 | Nguyễn Văn An | ... | 7,0 | Bảy tròn |
| 303 | 20231951 | Hà Quang Vinh | 24 | 6,0 | Sáu tròn |