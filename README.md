# Lighthouse — Hệ thống cảnh báo sớm nguy cơ học tập

Đồ án chuyên ngành — Ngành Kỹ thuật phần mềm, Trường Đại học Đà Lạt.

## Giới thiệu

**Lighthouse** — hệ thống cảnh báo sớm nguy cơ học tập cho sinh viên Trường Đại
học Đà Lạt. Sinh viên đăng nhập bằng MSSV là thấy kết quả, không phải nhập điểm:
dữ liệu lấy từ API của trường. Mô hình Logistic Regression học từ các học kỳ đã
qua, dự đoán ngay từ đầu kỳ nguy cơ bị cảnh báo học vụ và trượt từng môn, giải
thích lý do bằng SHAP, gợi ý theo quy chế QĐ 600/QĐ-ĐHĐL và gửi email cảnh báo.

## Thông tin đồ án

- **Đề tài:** Xây dựng hệ thống cảnh báo sớm nguy cơ học tập của sinh viên
  bằng học máy
- **GVHD:** Thái Duy Quý
- **Nhóm thực hiện:**
  - Nguyễn Đình Thạch — 2314506 — CTK47B
  - Phan Thành Huy — 2312634 — CTK47B

## Công nghệ sử dụng

- **Ngôn ngữ:** Python
- **Giao diện:** Streamlit
- **Học máy:** Scikit-learn, XGBoost/LightGBM, SHAP
- **Backend:** FastAPI (JWT), APScheduler (tác vụ định kỳ), gửi email qua Gmail SMTP
- **Cơ sở dữ liệu:** SQL Server

## Chức năng

- **Tổng quan**: mức nguy cơ, lý do, việc nên làm trước, các môn đang học nên để ý.
- **Xem điểm**: điểm từng học phần theo học kỳ, lọc môn chưa đạt.
- **Diễn biến**: ĐTB các kỳ so với ngưỡng cảnh báo, quyết định cảnh báo của trường.
- **Kế hoạch học tập**: chọn và lưu môn cho học kỳ tới, môn học lại xếp trước.
- **Cách dự đoán**, **Tài khoản và email**; email khi có nguy cơ cao, nhiều nhất một
  email cho mỗi học kỳ.
- Luồng cũ (tự đăng ký, nhập điểm từ trang Xem điểm, hẹn nhắc) đang tắt, bật lại
  bằng `HT_CHO_NHAP_TAY=1`.

Quy tắc nghiệp vụ và thiết kế: [docs/SPEC.md](docs/SPEC.md) (§12 là thiết kế hiện hành).

## Cài đặt và chạy trên máy (localhost)

### Cần cài trước

- **Python 3.10 trở lên** (nhóm dùng 3.14). Trên Windows, nếu gõ `python` mà
  hiện "Python was not found", tắt lối tắt của Microsoft Store: Settings → Apps
  → Advanced app settings → App execution aliases → tắt `python.exe`,
  `python3.exe`.
- **SQL Server** (nhóm dùng 2022 Developer, miễn phí) và **ODBC Driver 17 hoặc
  18 for SQL Server**.
- **Git**.

### 1. Lấy mã nguồn và cài thư viện

```bash
git clone https://github.com/nguyendinhthach/HeThongCanhBaoHocTap.git
cd HeThongCanhBaoHocTap

python -m venv .venv                 # (khuyến nghị) môi trường ảo riêng
.venv\Scripts\activate               # Windows;  macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Dựng cơ sở dữ liệu

Chạy ba tệp SQL theo đúng thứ tự, bằng SSMS (mở tệp rồi nhấn F5) hoặc dòng
lệnh (dùng PowerShell / CMD, không dùng Git Bash):

```bash
sqlcmd -S localhost -E -i db/hethongcanhbao.sql        # tạo database, bảng người dùng
sqlcmd -S localhost -E -I -i db/nang_cap_canh_bao.sql  # 5 bảng của hệ thống cảnh báo
sqlcmd -S localhost -E -I -f 65001 -i db/nang_cap_api.sql  # đăng nhập MSSV, điểm học phần từ API
```

Mặc định kết nối SQL Server trên chính máy này bằng xác thực Windows (không
cần mật khẩu). Máy khác thì đặt `HT_DB_SERVER` (hoặc `HT_DB_URL`) trong `.env`.

### 3. Dữ liệu và mô hình học máy

Cần `HT_DLU_API_KEY` trong `.env` (bước 4). Dữ liệu nằm ở `data/api/`, không đưa
lên git:

```bash
python ml/tai_api.py --dot2       # tải dữ liệu của trường qua API (khoảng 1.300 lượt gọi)
python ml/mo_hinh_api.py          # train, lưu models/canh_bao_api.joblib, models/truot_mon_api.joblib
python -m dich_vu.dong_bo         # tạo tài khoản, nạp điểm vào CSDL, dự đoán cho mọi sinh viên
```

`dong_bo` chạy lại bao nhiêu lần cũng được; khi API của hệ thống đang chạy thì nó
tự chạy lúc 3 giờ sáng mỗi ngày.

<details><summary>Mô hình của luồng nhập tay cũ (chỉ cần khi đặt HT_CHO_NHAP_TAY=1 hoặc chạy test)</summary>

`models/` và dữ liệu mô phỏng không đưa lên git nên phải tạo lại:

```bash
python ml/mo_phong.py         # sinh data/mo_phong.xlsx (1000 sinh viên ảo, seed cố định)
python ml/mo_hinh_cuoi.py     # train và lưu models/canh_bao.joblib, models/truot_mon.joblib (vài phút)
```

Phương pháp được chọn tự động từ `results/so_sanh_tom_tat.csv` (đã có trên
git). Muốn so sánh lại 5 phương pháp từ đầu: `python ml/so_sanh.py --so-lan-lap 3`
(khoảng 12 phút) rồi chạy lại `ml/mo_hinh_cuoi.py`.

</details>

### 4. Cấu hình `.env`

Chép `.env.example` thành `.env` (file này không đưa lên git) rồi điền:

- `HT_JWT_SECRET`: chuỗi ngẫu nhiên ≥ 32 ký tự, tạo bằng
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `HT_SMTP_USER`, `HT_SMTP_APP_PASSWORD`, `HT_EMAIL_TU`: Gmail gửi email và
  **mật khẩu ứng dụng** (App password, 16 ký tự viết liền) của Gmail đó. Bỏ
  trống thì hệ thống vẫn chạy, chỉ không gửi được email.
- Mọi email mặc định chuyển về `HT_EMAIL_THU_NGHIEM` (bỏ trống thì
  `HT_SMTP_USER`), không gửi tới sinh viên. Chỉ khi đặt `HT_EMAIL_GUI_THAT=1`
  mới gửi tới địa chỉ `mssv@dlu.edu.vn`.
- Gửi thử email cảnh báo của một sinh viên đang ở mức cao (dùng khi trình bày):
  `python -m dich_vu.gui_thu <MSSV>`.

### 5. Chạy

Mở **hai** cửa sổ terminal ở thư mục dự án (đã kích hoạt `.venv` nếu dùng):

```bash
# Cửa sổ 1: API (giữ mở; đúng 1 worker vì tác vụ gửi email định kỳ chạy chung)
python -m uvicorn api.main:app --port 8000

# Cửa sổ 2: giao diện sinh viên
python -m streamlit run giao_dien/app.py
```

- Giao diện: <http://localhost:8501> — đăng nhập bằng MSSV có trong dữ liệu, mật khẩu chung `123`
  (đổi bằng `HT_MAT_KHAU_MAC_DINH` trước khi đồng bộ lần đầu).
- Tài liệu API (thử trực tiếp được): <http://localhost:8000/docs>.
- Công cụ kiểm thử mô hình, không cần đăng nhập: `python -m streamlit run thu_nghiem.py`.
- Dừng: `Ctrl+C` ở từng cửa sổ. Đổi cổng giao diện: thêm `--server.port 8600`.

Dùng `python -m streamlit` / `python -m uvicorn` thay vì gõ thẳng `streamlit`,
`uvicorn`, vì thư mục `Scripts` của Python có thể không nằm trong PATH.

### 6. Chạy test (tuỳ chọn)

Test CSDL / API / giao diện tự dựng CSDL tạm `HT_THU_REPO` rồi xoá, không đụng
dữ liệu thật:

```bash
python db/test_repo_canh_bao.py
python api/test_api.py
python dich_vu/test_dong_bo.py
python giao_dien/test_giao_dien.py
python -m unittest dich_vu.test_gui_email dich_vu.test_tac_vu_canh_bao
python ml/test_doc_cong_thong_tin.py      # và các ml/test_*.py khác
```

## Cấu trúc thư mục

```
giao_dien/            giao diện sinh viên Lighthouse (Streamlit, chỉ gọi API)
  app.py              khung trang, đăng nhập, trang Tài khoản và email
  trang_sinh_vien.py  Tổng quan, Xem điểm, Diễn biến, Kế hoạch, Cách dự đoán
  khach_api.py        gọi API qua HTTP
  assets/             logo Lighthouse (SVG)
api/main.py           FastAPI: các endpoint, chạy kèm tác vụ định kỳ
dich_vu/              logic nghiệp vụ: tài khoản, dữ liệu, dự đoán, email, tác vụ
ml/                   học máy: mô phỏng, đặc trưng, đánh giá, mô hình cuối, đọc cổng thông tin, gợi ý
db/
  hethongcanhbao.sql  tạo database và bảng người dùng
  nang_cap_canh_bao.sql  5 bảng của hệ thống cảnh báo
  ket_noi.py          engine SQLAlchemy dùng chung
  repo_canh_bao.py    câu lệnh SQL của hệ thống
  bao_mat.py          băm và kiểm tra mật khẩu
ui/                   khung giao diện theo mockup (màu, CSS, khối dùng chung, logo DLU)
config/moc_hoc_ky.json  ngày nhắc cập nhật theo học kỳ
thu_nghiem.py         công cụ kiểm thử mô hình, không cần đăng nhập
models/, results/     mô hình đã train (không đưa lên git), kết quả so sánh
docs/SPEC.md          đặc tả quy tắc nghiệp vụ và thiết kế
```
