# Hệ thống Cảnh báo Sớm Nguy cơ Học tập

Đồ án tốt nghiệp — Ngành Kỹ thuật phần mềm, Trường Đại học Đà Lạt.

## Giới thiệu

**Lighthouse** — hệ thống cảnh báo sớm nguy cơ học tập cho sinh viên Trường Đại
học Đà Lạt. Sinh viên sao chép trang Xem điểm của cổng thông tin, hệ thống dự
đoán ngay trong học kỳ nguy cơ bị cảnh báo học tập, bị buộc thôi học và trượt
từng môn (học có giám sát, nhãn theo QĐ 600/QĐ-ĐHĐL), giải thích lý do (SHAP),
gợi ý cải thiện theo quy chế, và gửi email cảnh báo / nhắc cập nhật.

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

- Đăng ký, đăng nhập, đổi mật khẩu, xoá tài khoản.
- Cập nhật kết quả học tập từ trang Xem điểm (kiểm tra và sửa trước khi lưu),
  hoặc cập nhật nhanh điểm giữa kỳ từ lần trước.
- Dự đoán 3 mục tiêu với 3 mức nguy cơ, lý do chính, gợi ý cải thiện, xu hướng
  ĐTB, lịch sử các lần dự đoán.
- Email cảnh báo khi nguy cơ chuyển sang cao; nhắc cập nhật theo học kỳ và theo
  hẹn 7 / 14 ngày.

Quy tắc nghiệp vụ và thiết kế: [docs/SPEC.md](docs/SPEC.md) (§12 là thiết kế hiện hành).

## Cài đặt và chạy

Yêu cầu: **Python 3.9 trở lên** (nhóm đang dùng 3.14).

Ngoài ra cần **SQL Server** (nhóm dùng bản 2022 Developer, miễn phí) và
**ODBC Driver 17 for SQL Server**.

```bash
# 1. Tải mã nguồn
git clone https://github.com/nguyendinhthach/HeThongCanhBaoHocTap.git
cd HeThongCanhBaoHocTap

# 2. (Khuyến nghị) Tạo môi trường ảo riêng cho dự án
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Cài thư viện
python -m pip install -r requirements.txt

# 4. Chạy API (giữ cửa sổ này mở; đúng 1 worker vì tác vụ định kỳ chạy chung)
python -m uvicorn api.main:app --port 8000

# 5. Mở cửa sổ khác, chạy giao diện sinh viên
python -m streamlit run giao_dien/app.py
```

Cấu hình (khoá JWT, Gmail gửi email, địa chỉ API) đặt trong file `.env`, chép
từ `.env.example`. Thiếu `.env` vẫn chạy được, nhưng chưa gửi email thật.
`python -m streamlit run thu_nghiem.py` mở công cụ kiểm thử mô hình không cần
đăng nhập.

### Dựng cơ sở dữ liệu

Chạy hai tệp SQL theo đúng thứ tự — bằng SSMS (mở tệp rồi nhấn F5) hoặc bằng
dòng lệnh:

```bash
sqlcmd -S localhost -E -i db/hethongcanhbao.sql        # tạo database, bảng người dùng
sqlcmd -S localhost -E -I -i db/nang_cap_canh_bao.sql  # 5 bảng của hệ thống cảnh báo
```

Tạo tài khoản bằng tab "Đăng ký" trên giao diện.

Mặc định kết nối tới SQL Server trên chính máy đang chạy, dùng xác thực
Windows nên không cần mật khẩu. Muốn trỏ sang máy khác thì đặt biến môi
trường `HT_DB_SERVER`, hoặc `HT_DB_URL` nếu cần chuỗi kết nối riêng.

Trình duyệt sẽ tự mở tại <http://localhost:8501>. Nhấn `Ctrl+C` trong
terminal để dừng.

> **Lưu ý:** dùng `python -m streamlit run giao_dien/app.py`, không phải
> `streamlit run giao_dien/app.py`. Nếu thư mục `Scripts` của Python không nằm trong
> biến môi trường PATH, gõ trực tiếp `streamlit` sẽ báo lỗi *command not
> found*.

Muốn đổi cổng: `python -m streamlit run giao_dien/app.py --server.port 8600`

## Cấu trúc thư mục

```
giao_dien/            giao diện sinh viên Lighthouse (Streamlit, chỉ gọi API)
  app.py              4 trang: Kết quả, Cập nhật, Tài khoản và email, Cách dự đoán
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
