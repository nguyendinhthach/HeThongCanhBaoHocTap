"""
Kiểm tra đồng bộ dữ liệu trường và đăng nhập bằng MSSV, trên CSDL tạm HT_THU_REPO,
với dữ liệu tự đặt (không cần data/api/).

Chạy:  python dich_vu/test_dong_bo.py      (cần models/*_api.joblib: python ml/mo_hinh_api.py)
"""

import os
import sys
import tempfile
import traceback

THU_MUC_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [THU_MUC_GOC, os.path.join(THU_MUC_GOC, "ml")]

# Import trước tiên: đặt HT_DB_NAME sang CSDL tạm trước khi engine được tạo
from db import test_repo_canh_bao as csdl_tam
os.environ["HT_JWT_SECRET"] = "khoa-chi-de-test-" + "x" * 32
os.environ["HT_CHO_NHAP_TAY"] = "0"

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import text

from api.main import app
from db import ket_noi, repo_sinh_vien
from db import repo_canh_bao as repo
from dich_vu import cau_hinh, dong_bo, tac_vu_canh_bao

kh = TestClient(app)
KEM, GIOI, NGHI = "2246A001", "2246A002", "2246A003"
KY = [("2022-2023", "HK01"), ("2022-2023", "HK02"), ("2023-2024", "HK01")]


def ghi_du_lieu(thu_muc, diem_kem="0"):
    """KEM trượt gần hết và bị cảnh báo 2 kỳ đầu; GIOI toàn điểm A; NGHI không học kỳ 3.
    Kỳ 4 (HK2 2023-2024) đang học, chưa có điểm."""
    mon, hk = [], []
    for sv in (KEM, GIOI, NGHI):
        for i, (nam, ky) in enumerate(KY):
            if sv == NGHI and i == 2:
                hk.append((sv, None, None, nam, ky))
                continue
            kem = sv == KEM
            for j in range(5):
                d4 = diem_kem if kem else "4"
                mon.append((sv, nam, ky, f"M{i}{j}", f"Môn {i}{j}", 3, "2" if kem else "9",
                            d4, "F" if d4 == "0" else "A", False))
            mon.append((sv, nam, ky, f"G{i}", 'GDTC <span style="color:red">*</span>', 1, "7", "3", "B", True))
            hk.append((sv, float(diem_kem) if kem else 4.0, 40 if kem else 90, nam, ky))
        mon.append((sv, "2023-2024", "HK02", "M00", "Môn 00", 3, None, None, None, False))
        mon.append((sv, "2023-2024", "HK02", "MOI", "Môn mới tinh", 3, None, None, None, False))
    pd.DataFrame(mon, columns=["StudentID", "YearStudy", "TermID", "CurriculumID", "CurriculumName", "Credits",
                               "DiemTK_10", "DiemTK_4", "DiemTK_Chu", "NotComputeAverageScore"]
                 ).to_csv(os.path.join(thu_muc, "diem_mon.csv"), index=False)
    pd.DataFrame(hk, columns=["StudentID", "AverageScore4", "BehaviorScore", "YearStudy", "TermID"]
                 ).to_csv(os.path.join(thu_muc, "diem_hoc_ky.csv"), index=False)
    pd.DataFrame([(KEM, "2022-2023", "HK02", "Cảnh báo học vụ HK1, 2022-2023", "01/04/2023"),
                  (KEM, "2023-2024", "HK01", "Cảnh báo học vụ HK 2, 2022-2023", "01/10/2023"),
                  (KEM, "2023-2024", "HK02", "Cảnh báo học vụ HK1, 2023-2024", "01/04/2024"),
                  (GIOI, "2023-2024", "HK01", "Học bổng HK1", None)],
                 columns=["StudentID", "YearStudy", "TermID", "FullText", "SignDate"]
                 ).to_csv(os.path.join(thu_muc, "quyet_dinh.csv"), index=False)
    pd.DataFrame({"StudentID": [KEM, GIOI, NGHI], "ClassStudentID": "ITK46A", "StudyProgramID": "CQ22CT-PM"}
                 ).to_csv(os.path.join(thu_muc, "sinh_vien.csv"), index=False)


def chay(**kw):
    with tempfile.TemporaryDirectory() as t:
        ghi_du_lieu(t, **kw)
        return dong_bo.dong_bo(t)


def dem(bang):
    with ket_noi.engine().connect() as cn:
        return cn.execute(text(f"SELECT COUNT(*) FROM dbo.{bang}")).scalar_one()


def dang_nhap(ten, mat_khau="123"):
    return kh.post("/auth/dang-nhap", data={"username": ten, "password": mat_khau})


# Các test chạy theo thứ tự viết, dùng chung một CSDL
def test_dong_bo_lan_dau():
    assert chay() == {"tai_khoan_moi": 3, "lan_cap_nhat_moi": 3, "du_doan": 2, "email": 0}
    ids = repo_sinh_vien.id_theo_mssv()
    kem, gioi = repo.ket_qua_moi_nhat(ids[KEM]), repo.ket_qua_moi_nhat(ids[GIOI])
    assert kem["canh_bao"]["muc_nguy_co"] == "cao" and kem["canh_bao"]["ly_do"]
    assert kem["canh_bao"]["cho_ten"] == "HK2 2023–2024"
    assert gioi["canh_bao"]["muc_nguy_co"] == "thap"
    # bị cảnh báo 3 kỳ liên tiếp theo quyết định -> xét thôi học; người còn lại thì chưa thể
    assert kem["thoi_hoc"]["muc_nguy_co"] == "cao" and "3 kỳ liên tiếp" in kem["thoi_hoc"]["ghi_chu"]
    assert gioi["thoi_hoc"]["ghi_chu"].startswith("Chưa thể")
    # môn chưa ai học, hoặc quá ít người học: không dự đoán
    assert {m["muc_nguy_co"] for m in kem["truot_mon"]} == {"chua_du_doan"} and len(kem["truot_mon"]) == 2
    # nghỉ kỳ vừa rồi: có dữ liệu nhưng không có dự đoán
    assert repo.ket_qua_moi_nhat(ids[NGHI]) is None
    assert len(repo.lan_cap_nhat_moi_nhat(ids[NGHI])["bang_hoc_ky"]) == 2


def test_chay_lai_khong_ghi_them():
    truoc = {b: dem(b) for b in ("nguoi_dung", "lan_cap_nhat", "du_doan", "diem_mon", "quyet_dinh_canh_bao")}
    assert truoc["quyet_dinh_canh_bao"] == 3      # học bổng không phải cảnh báo
    assert chay() == {"tai_khoan_moi": 0, "lan_cap_nhat_moi": 0, "du_doan": 0, "email": 0}
    assert truoc == {b: dem(b) for b in truoc}


def test_chi_gui_email_khi_chuyen_sang_cao():
    kq = chay(diem_kem="4")               # KEM lên toàn A -> thấp, không email
    assert kq["lan_cap_nhat_moi"] == 1 and kq["email"] == 0
    kq = chay()                           # tụt lại -> cao, gửi đúng một email
    assert kq["email"] == 1
    assert chay()["email"] == 0


def test_dang_nhap_bang_mssv():
    r = dang_nhap(GIOI.lower())           # không phân biệt hoa thường
    assert r.status_code == 200, r.text
    dau = {"Authorization": f"Bearer {r.json()['access_token']}"}
    toi = kh.get("/toi", headers=dau).json()
    assert toi["mssv"] == GIOI and toi["lop"] == "ITK46A" and toi["email"] == "2246a002@dlu.edu.vn"
    assert kh.get("/ket-qua/moi-nhat", headers=dau).json()["canh_bao"]["muc_nguy_co"] == "thap"
    assert dang_nhap(GIOI, "sai").status_code == 401
    assert dang_nhap("9999A999").status_code == 401


def test_luong_nhap_tay_bi_tat():
    assert kh.get("/cau-hinh").json() == {"cho_nhap_tay": False}
    r = kh.post("/auth/dang-ky", json={"email": "x@dlu.edu.vn", "mat_khau": "matkhau123", "ho_ten": "X"})
    assert r.status_code == 403
    dau = {"Authorization": f"Bearer {dang_nhap(GIOI).json()['access_token']}"}
    assert kh.post("/du-doan", headers=dau).status_code == 403
    assert {j.id for j in tac_vu_canh_bao.tao_scheduler().get_jobs()} == {"gui_hang_doi_email", "dong_bo"}


def test_khong_nhac_nhap_diem_tai_khoan_mssv():
    from datetime import datetime
    ids = set(repo_sinh_vien.id_theo_mssv().values())
    assert not ids & set(repo.nguoi_chua_cap_nhat_tu(datetime(2100, 1, 1)))
    assert not ids & set(repo.nguoi_chua_nhap_xong(2026, 1, datetime(2026, 1, 1), True))
    assert not ids & {u for u, _ in repo.lan_cap_nhat_moi_nhat_moi_nguoi()}


def test_email_mac_dinh_ve_hop_thu_thu_nghiem():
    cu = {k: os.environ.pop(k, None) for k in ("HT_EMAIL_GUI_THAT", "HT_EMAIL_THU_NGHIEM", "HT_SMTP_USER")}
    try:
        os.environ["HT_SMTP_USER"] = "nhom@example.test"
        assert cau_hinh.noi_nhan_email("2246a001@dlu.edu.vn") == "nhom@example.test"
        os.environ["HT_EMAIL_THU_NGHIEM"] = "thu@example.test"
        assert cau_hinh.noi_nhan_email("2246a001@dlu.edu.vn") == "thu@example.test"
        os.environ["HT_EMAIL_GUI_THAT"] = "1"
        assert cau_hinh.noi_nhan_email("2246a001@dlu.edu.vn") == "2246a001@dlu.edu.vn"
    finally:
        for k, v in cu.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    csdl_tam.dung_csdl_tam()
    loi = 0
    try:
        assert ket_noi.kiem_tra() == csdl_tam.TEN_CSDL_THU, "đang nối nhầm CSDL"
        for ten, ham in [(t, h) for t, h in globals().items() if t.startswith("test_")]:
            try:
                ham()
                print(f"OK    {ten}")
            except Exception as e:
                loi += 1
                print(f"LỖI   {ten}: {type(e).__name__}: {str(e)[:300]}")
                traceback.print_exc(limit=3)
    finally:
        ket_noi.engine().dispose()
        cn = csdl_tam._ket_noi_master()
        csdl_tam.xoa_csdl_tam(cn)
        cn.close()
    raise SystemExit(1 if loi else 0)
