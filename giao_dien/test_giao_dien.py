"""
Kiểm tra giao diện sinh viên (giao_dien/app.py) với API thật trên CSDL tạm
HT_THU_REPO (không đụng HT_CANHBAOHOCTAP), qua streamlit.testing.

Chạy:  python giao_dien/test_giao_dien.py

API được gọi qua fastapi.testclient.TestClient thay cho HTTP nên không cần mở
cổng 8000. Bảng data_editor không gõ được qua AppTest nên phần sửa số liệu
kiểm bằng cách sửa dữ liệu xem trước trong phiên làm việc.
"""

import os
import sys
import traceback

THU_MUC = os.path.dirname(os.path.abspath(__file__))
THU_MUC_GOC = os.path.dirname(THU_MUC)
sys.path[:0] = [THU_MUC, THU_MUC_GOC, os.path.join(THU_MUC_GOC, "ml")]

# Import trước tiên: đặt HT_DB_NAME sang CSDL tạm trước khi engine được tạo
from db import test_repo_canh_bao as csdl_tam
os.environ["HT_CHO_NHAP_TAY"] = "1"          # trừ test_dang_nhap_mssv, các test ở đây là luồng nhập tay
os.environ["HT_JWT_SECRET"] = "khoa-chi-de-test-" + "x" * 32

import httpx
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import khach_api
from api.main import app as ung_dung_api
from db import ket_noi

FILE_APP = os.path.join(THU_MUC, "app.py")
FILE_MAU = os.path.join(THU_MUC_GOC, "ml", "du_lieu_mau", "cong_thong_tin_mau.txt")
VAN_BAN = open(FILE_MAU, encoding="utf-8").read()
khach_api.dat_client(TestClient(ung_dung_api))


def chay(at):
    at.run()
    assert not at.exception, at.exception
    return at


def bam(at, nhan=None, key=None):
    nut = at.button(key=key) if key else next(b for b in at.button if b.label == nhan)
    nut.click()
    return chay(at)


def o_nhap(at, key):
    return at.text_input(key=key)


def bang(at, cot):
    """Bảng đầu tiên trên trang có cột `cot` (trang Kết quả có nhiều bảng)."""
    return next(d.value for d in at.dataframe if cot in d.value.columns)


def chu(at):
    """Toàn bộ chữ markdown trên trang (tiêu đề page_title / section_title là markdown HTML)."""
    return "\n".join(m.value for m in at.markdown)


def mo_app():
    return chay(AppTest.from_file(FILE_APP, default_timeout=180))


def dang_ky(ten):
    """Mở app, đăng ký tài khoản mới qua tab Đăng ký, trả về AppTest đã đăng nhập."""
    at = bam(mo_app(), key="tab_register")
    o_nhap(at, "dk_ho_ten").input(f"SV {ten}")
    o_nhap(at, "dk_email").input(f"{ten}@dlu.edu.vn")
    o_nhap(at, "dk_mat_khau").input("matkhau123")
    o_nhap(at, "dk_nhap_lai").input("matkhau123")
    return bam(at, key="cta_register")


def den_trang(at, khoa):
    return bam(at, key=f"nav_{khoa}")


def doc_van_ban(at, van_ban=VAN_BAN):
    den_trang(at, "add")
    at.text_area[0].input(van_ban)
    return bam(at, "Đọc dữ liệu")


# --- Khung và tài khoản ---------------------------------------------------------------
def test_man_dang_nhap_co_thuong_hieu_va_hai_tab():
    at = mo_app()
    assert "Chào mừng đến với Lighthouse" in chu(at)
    # logo: thanh tiêu đề (nền tối) và màn đăng nhập (nền sáng), cả hai là SVG nhúng
    assert chu(at).count('src="data:image/svg+xml;base64,') == 2 and 'alt="Lighthouse' in chu(at)
    assert at.button(key="tab_login").label == "Đăng nhập" and at.button(key="tab_register").label == "Đăng ký"
    bam(at, key="link_register")
    assert at.text_input(key="dk_nhap_lai") is not None


def test_dang_ky_vao_trang_ket_qua_trong():
    at = dang_ky("gd_moi")
    assert "Kết quả của tôi" in chu(at) and "chưa có kết quả" in at.info[0].value
    assert "SV gd_moi" in chu(at) and "TRƯỜNG ĐẠI HỌC ĐÀ LẠT" in chu(at)       # sidebar: logo DLU + tên
    assert [at.button(key=f"nav_{k}").label for k in ("risk", "add", "account")] ==         ["Kết quả của tôi", "Cập nhật kết quả học tập", "Tài khoản và email"]


def test_dang_nhap_sai_va_mat_khau_khong_khop():
    at = mo_app()
    o_nhap(at, "dn_email").input("khong-co@dlu.edu.vn")
    o_nhap(at, "dn_mat_khau").input("matkhau123")
    bam(at, key="cta_login")
    assert "Email hoặc mật khẩu không đúng" in at.error[0].value
    bam(at, key="tab_register")
    o_nhap(at, "dk_mat_khau").input("matkhau123")
    o_nhap(at, "dk_nhap_lai").input("khac")
    bam(at, key="cta_register")
    assert any("không khớp" in e.value for e in at.error)


def test_dang_xuat():
    at = bam(dang_ky("gd_ra"), key="btn_logout")
    assert "Chào mừng đến với Lighthouse" in chu(at)


def test_khong_ket_noi_duoc_api_bao_ro():
    goc = khach_api._client
    khach_api.dat_client(httpx.Client(base_url="http://127.0.0.1:9", timeout=2))
    try:
        at = mo_app()
        o_nhap(at, "dn_mssv").input("2246A001")        # không hỏi được cấu hình thì hiện form mặc định
        o_nhap(at, "dn_mat_khau").input("matkhau123")
        bam(at, "Đăng nhập")
        assert "Không kết nối được máy chủ API" in at.error[0].value
    finally:
        khach_api.dat_client(goc)


# --- Cập nhật và dự đoán ------------------------------------------------------------------
def test_doc_kiem_tra_luu_va_du_doan():
    at = doc_van_ban(dang_ky("gd_du_doan"))
    assert "Kiểm tra dữ liệu đã đọc" in chu(at)
    assert at.metric[0].value == "6"
    bam(at, "Lưu và xem dự đoán")
    assert "Dự đoán cho HK1 2026–2027" in chu(at)
    assert "Đã lưu và dự đoán" in at.success[0].value
    assert any("Nguy cơ thấp" in s.value for s in at.success)
    assert any("Chưa thể xảy ra" in i.value for i in at.info)        # thôi học
    assert len(bang(at, "Kết quả")) == 6                              # bảng trượt từng môn


def test_doc_van_ban_sai_bao_loi():
    at = doc_van_ban(dang_ky("gd_sai"), "Trang chủ\nĐăng nhập")
    assert "Xem điểm" in at.error[0].value
    assert "Cập nhật kết quả học tập" in chu(at)


def test_nguy_co_cao_hien_ly_do_va_xep_email():
    at = doc_van_ban(dang_ky("gd_cao"))
    # Học kỳ gần nhất rất kém (như sửa ô ở bước Kiểm tra)
    at.session_state["xem"]["hoc_ky"][-1].update(dtb_hk=0.3, dtb_tl=1.2, tc_dang_ky=125.0)
    bam(at, "Lưu và xem dự đoán")
    assert "sẽ gửi email cảnh báo" in at.success[0].value
    assert "Nguy cơ cao" in at.error[0].value
    assert "Lý do chính" in chu(at)
    # Khung "Mô hình đánh giá": phương pháp, điểm nguy cơ / ngưỡng, bảng đóng góp SHAP có tăng và giảm
    assert at.expander[0].label == "Mô hình đánh giá"
    assert "Random Forest" in chu(at) and "ngưỡng báo động" in chu(at)
    bang_dg = bang(at, "Đóng góp (SHAP)")
    assert list(bang_dg.columns) == ["Yếu tố", "Giá trị", "Đóng góp (SHAP)", "Tác động"] and len(bang_dg) > 3
    assert "làm tăng nguy cơ" in set(bang_dg["Tác động"])
    den_trang(at, "account")
    assert "Cảnh báo nguy cơ" in list(at.dataframe[0].value["Loại"])

    # Lần thứ hai: có bảng các lần dự đoán trước
    doc_van_ban(at)
    bam(at, "Lưu và xem dự đoán")
    assert "Các lần dự đoán trước" in chu(at)


def test_cap_nhat_nhanh_diem_giua_ky_tu_trang_ket_qua():
    at = doc_van_ban(dang_ky("gd_nhanh"))
    bam(at, "Lưu và xem dự đoán")
    assert list(bang(at, "Kết quả")["Kết quả"]).count("Nguy cơ thấp") == 0     # 6 môn chưa có GK
    bam(at, key="btn_nhap_gk")
    assert "Cập nhật nhanh điểm giữa kỳ" in chu(at) and "Kiểm tra dữ liệu đã đọc" not in chu(at)
    assert len(at.session_state["xem"]["hoc_ky"]) == 6                            # học kỳ giữ nguyên
    # Như nhập vào bảng môn: môn đầu có điểm giữa kỳ thấp
    at.session_state["xem"]["mon"][0].update(diem_gk=2.0, ti_trong_gk=0.5)
    bam(at, "Lưu và xem dự đoán")
    ket_qua = list(bang(at, "Kết quả")["Kết quả"])
    assert ket_qua[0] in ("Nguy cơ cao", "Nguy cơ trung bình", "Nguy cơ thấp")
    assert ket_qua[1].startswith("Chưa có điểm giữa kỳ")
    # gợi ý của môn vừa nhập điểm giữa kỳ 2,0 (tỉ trọng 50%) hiện đủ chữ dưới bảng
    assert "Gợi ý cho từng môn" in chu(at) and "6 điểm thi cuối kỳ để qua môn" in chu(at)
    assert "Các lần dự đoán trước" in chu(at)                                      # lưu bản mới


def test_cap_nhat_nhanh_tu_trang_cap_nhat_va_huy():
    at = den_trang(dang_ky("gd_nhanh2"), "add")
    assert "Chỉ cần thêm điểm giữa kỳ?" not in chu(at)                             # chưa có lần nào
    assert at.expander[0].label.startswith("Hướng dẫn có ảnh")                      # 4 ảnh hướng dẫn
    assert len(at.get("image")) == 4
    doc_van_ban(at)
    bam(at, "Lưu và xem dự đoán")
    den_trang(at, "add")
    assert "Chỉ cần thêm điểm giữa kỳ?" in chu(at)
    bam(at, key="btn_nhanh")
    assert "Cập nhật nhanh điểm giữa kỳ" in chu(at)
    bam(at, "Huỷ")
    assert "Bước 1/2" in chu(at)


# --- Tài khoản và email ----------------------------------------------------------------
def test_tat_bat_email_va_hen_nhac():
    at = den_trang(dang_ky("gd_email"), "account")
    assert at.toggle[0].value is True
    at.toggle[0].set_value(False)
    chay(at)
    assert "Đã tắt nhận email" in at.success[0].value
    assert not any(b.label == "Sau 7 ngày" for b in at.button)
    at.toggle[0].set_value(True)
    chay(at)
    bam(at, "Sau 7 ngày")
    assert "sau 7 ngày" in at.success[0].value
    assert list(at.dataframe[0].value["Loại"]) == ["Nhắc theo hẹn"]


def test_trang_cach_du_doan():
    at = dang_ky("gd_gioi_thieu")
    assert at.button(key="nav_info").label == "Cách Lighthouse dự đoán"
    den_trang(at, "info")
    noi_dung = chu(at)
    assert "Cách Lighthouse dự đoán" in noi_dung and "QĐ 600" in noi_dung
    # phương pháp đang dùng lấy từ API /suc-khoe
    assert "Random Forest" in noi_dung and "LightGBM" in noi_dung
    assert [e.value for e in at.error][0].startswith("**Cao**")


def o_nhan(at, nhan):
    return next(o for o in at.text_input if o.label == nhan)


def test_doi_mat_khau_roi_dang_nhap_lai():
    at = den_trang(dang_ky("gd_doimk"), "account")
    o_nhan(at, "Mật khẩu hiện tại").input("sai-mat-khau")
    o_nhan(at, "Mật khẩu mới (ít nhất 8 ký tự)").input("matkhaumoi1")
    o_nhan(at, "Nhập lại mật khẩu mới").input("matkhaumoi1")
    bam(at, "Đổi mật khẩu")
    assert "Mật khẩu hiện tại không đúng" in at.error[0].value
    assert "Tài khoản và email" in chu(at)                     # vẫn đăng nhập, không bị đá ra
    o_nhan(at, "Mật khẩu hiện tại").input("matkhau123")
    o_nhan(at, "Mật khẩu mới (ít nhất 8 ký tự)").input("matkhaumoi1")
    o_nhan(at, "Nhập lại mật khẩu mới").input("matkhaumoi1")
    bam(at, "Đổi mật khẩu")
    assert "Đã đổi mật khẩu" in at.success[0].value

    bam(at, key="btn_logout")
    o_nhap(at, "dn_email").input("gd_doimk@dlu.edu.vn")
    o_nhap(at, "dn_mat_khau").input("matkhaumoi1")
    bam(at, key="cta_login")
    assert "Kết quả của tôi" in chu(at)


def test_xoa_tai_khoan_can_xac_nhan():
    at = den_trang(dang_ky("gd_xoa"), "account")
    o_nhan(at, "Nhập mật khẩu để xác nhận").input("matkhau123")
    bam(at, "Xoá tài khoản")
    assert "đánh dấu ô xác nhận" in at.error[0].value          # chưa tick: chưa xoá
    o_nhan(at, "Nhập mật khẩu để xác nhận").input("sai")
    at.checkbox[0].check()
    bam(at, "Xoá tài khoản")
    assert "Mật khẩu hiện tại không đúng" in at.error[0].value
    o_nhan(at, "Nhập mật khẩu để xác nhận").input("matkhau123")
    at.checkbox[0].check()
    bam(at, "Xoá tài khoản")
    assert "Chào mừng đến với Lighthouse" in chu(at)
    assert "Đã xoá tài khoản" in at.success[0].value
    o_nhap(at, "dn_email").input("gd_xoa@dlu.edu.vn")
    o_nhap(at, "dn_mat_khau").input("matkhau123")
    bam(at, key="cta_login")
    assert "Email hoặc mật khẩu không đúng" in at.error[0].value


def test_dang_nhap_mssv():
    """Luồng mặc định: đăng nhập MSSV là thấy kết quả, không có đăng ký và nhập điểm tay."""
    import tempfile
    from dich_vu import dong_bo, test_dong_bo as mau       # mau đặt HT_CHO_NHAP_TAY=0
    try:
        with tempfile.TemporaryDirectory() as t:
            mau.ghi_du_lieu(t)
            dong_bo.dong_bo(t)
        at = AppTest.from_file(FILE_APP, default_timeout=60)
        chay(at)
        assert not [x for x in at.button if x.label == "Đăng ký"] and 'alt="Lighthouse DLU' in chu(at)
        at.text_input(key="dn_mssv").input(mau.KEM)
        at.text_input(key="dn_mat_khau").input("123")
        next(x for x in at.button if x.label == "Đăng nhập").click()
        chay(at)
        assert at.button(key="nav_risk").label == "Tổng quan" and not [x for x in at.button if x.key == "nav_add"]
        # Tổng quan: mức nguy cơ, lý do bằng thanh SHAP, việc nên làm, cảnh báo thôi học
        assert "Nguy cơ cao" in chu(at) and "Bạn đã bị cảnh báo 3 học kỳ" in chu(at)
        assert "Tín chỉ còn nợ" in chu(at) and "tăng nguy cơ" in chu(at)
        assert "Xếp lịch học lại 14 môn chưa đạt" in chu(at)
        assert "buộc thôi học" in at.error[0].value

        den_trang(at, "grades")
        assert "HK1 2023–2024 · 6 môn · ĐTB 0,00 · bị cảnh báo học vụ" in [e.label for e in at.expander]
        assert "Chưa đạt" in chu(at) and "Đang học" in chu(at)
        at.toggle(key="chi_chua_dat").set_value(True)
        chay(at)
        assert len(at.expander) == 3                                # kỳ đang học không có môn chưa đạt

        den_trang(at, "trend")
        assert "Điểm giữ nguyên so với kỳ trước" in chu(at) and chu(at).count("Bị cảnh báo") == 3

        den_trang(at, "plan")
        assert "Kế hoạch cho HK1 2024–2025" in chu(at) and "0/14" in chu(at)
        at.checkbox(key="kh_M01").check()
        chay(at)
        assert "1/14" in chu(at) and "Có thay đổi chưa lưu" in chu(at)
        bam(at, key="btn_luu_kh")
        assert "Đã lưu kế hoạch: 1 môn, 3 tín chỉ" in at.success[0].value
        den_trang(at, "risk")
        bam(at, key="btn_ke_hoach")
        assert at.checkbox(key="kh_M01").value is True              # rời trang rồi quay lại vẫn còn

        den_trang(at, "info")
        assert "Logistic Regression" in chu(at) and "mô phỏng" not in chu(at) and "QĐ 600" in chu(at)
        den_trang(at, "account")
        assert not [x for x in at.button if x.label in ("Xoá tài khoản", "Sau 7 ngày")]
    finally:
        os.environ["HT_CHO_NHAP_TAY"] = "1"


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    csdl_tam.dung_csdl_tam()
    loi = 0
    try:
        cac_test = [(ten, ham) for ten, ham in globals().items() if ten.startswith("test_")]
        for ten, ham in cac_test:
            try:
                ham()
                print(f"OK    {ten}")
            except Exception as e:
                loi += 1
                print(f"LỖI   {ten}: {type(e).__name__}: {str(e)[:300]}")
                traceback.print_exc(limit=3)
        print(f"\n{len(cac_test) - loi}/{len(cac_test)} test đạt")
    finally:
        ket_noi.engine().dispose()
        cn = csdl_tam._ket_noi_master()
        csdl_tam.xoa_csdl_tam(cn)
        cn.close()
        print(f"Đã xoá CSDL tạm {csdl_tam.TEN_CSDL_THU}")
    raise SystemExit(1 if loi else 0)
