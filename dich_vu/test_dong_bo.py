"""
Kiểm tra đồng bộ dữ liệu trường và đăng nhập bằng MSSV, trên CSDL tạm HT_THU_REPO,
với dữ liệu tự đặt (không cần data/api/).

Chạy:  python dich_vu/test_dong_bo.py      (cần models/*_api.joblib: python ml/mo_hinh_api.py)
"""

import os
import sys
import tempfile
import traceback
from unittest.mock import patch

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
from dich_vu import LoiDuLieu, cau_hinh, dong_bo, gui_thu, hoc_tap, tac_vu_canh_bao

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
    pd.DataFrame([("M00", "Môn 00", 3, "Học kỳ 1", "Bắt Buộc"), ("BB5", "Bắt buộc kỳ 5", 4, "Học kỳ 5", "Bắt Buộc"),
                  ("BB7", "Bắt buộc kỳ 7", 4, "Học kỳ 7", "Bắt Buộc"), ("TC3", "Tự chọn kỳ 3", 3, "Học kỳ 3", "Tự Chọn")],
                 columns=["MaHP", "TenHP", "STC", "HocKy", "BatBuoc"]
                 ).assign(StudyProgramID="CQ22CT").to_csv(os.path.join(thu_muc, "chuong_trinh.csv"), index=False)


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
    chay(diem_kem="4")                    # lên rồi tụt lại trong cùng học kỳ: không gửi thêm
    assert chay()["email"] == 0


def test_dieu_kien_gui_email():
    d = lambda muc, ky="HK1": {"muc_nguy_co": muc, "cho_ten": ky}
    assert dong_bo.can_gui_email([d("cao"), d("thap")])
    assert dong_bo.can_gui_email([d("cao", "HK2"), d("cao", "HK1")])      # học kỳ mới vẫn cao: nhắc lại
    assert not dong_bo.can_gui_email([d("cao"), d("cao")])                # train lại mô hình
    assert not dong_bo.can_gui_email([d("thap", "HK2"), d("cao", "HK1")])
    assert dong_bo.can_gui_email([d("cao")])                              # sinh viên mới có điểm kỳ đầu


def test_noi_dung_email():
    with ket_noi.engine().connect() as cn:
        noi_dung = cn.execute(text("SELECT noi_dung FROM dbo.email_da_gui WHERE loai = 'canh_bao'")).scalar_one()
    assert noi_dung.startswith(f"Chào sinh viên {KEM},") and "nguy cơ cao bị cảnh báo học tập ở HK2 2023–2024" in noi_dung
    assert "buộc thôi học" in noi_dung and "Điều làm tăng nguy cơ:" in noi_dung
    assert "%" not in noi_dung and " = " not in noi_dung and "bạn cập nhật" not in noi_dung


def test_gui_thu():
    with patch.object(tac_vu_canh_bao, "gui_email") as gui:
        assert "đã gửi" in gui_thu.gui_thu(KEM.lower()).lower()
        assert gui.call_args.args[0] == "2246a001@dlu.edu.vn"
        for mssv in (GIOI, NGHI, "9999A999"):             # không cao, không có dự đoán, không có tài khoản
            try:
                gui_thu.gui_thu(mssv)
                raise AssertionError(mssv)
            except LoiDuLieu:
                pass
        assert gui.call_count == 1
    lich_su = kh.get("/email/lich-su", headers=token(KEM)).json()
    assert [e["trang_thai"] for e in lich_su] == ["da_gui", "cho_gui"]    # email chờ khác không bị gửi theo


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


def token(mssv):
    return {"Authorization": f"Bearer {dang_nhap(mssv).json()['access_token']}"}


def test_bang_diem_va_quyet_dinh():
    diem = kh.get("/diem", headers=token(KEM)).json()
    assert len(diem) == 20                     # 3 kỳ × 6 môn + 2 môn đang học
    tt = {(d["ma_mon"], d["nam_bat_dau"], d["hoc_ky"]): d["trang_thai"] for d in diem}
    assert tt["M00", 2022, 1] == "chua_dat" and tt["M00", 2023, 2] == "dang_hoc" and tt["G0", 2022, 1] == "dat"
    qd = kh.get("/quyet-dinh", headers=token(KEM)).json()
    assert [(q["nam_bat_dau"], q["hoc_ky"]) for q in qd] == [(2022, 1), (2022, 2), (2023, 1)]
    assert kh.get("/quyet-dinh", headers=token(GIOI)).json() == []
    assert kh.get("/diem").status_code == 401


def test_ke_hoach():
    """Kỳ có điểm cuối là HK1 2023-2024 nên kế hoạch là cho HK1 2024-2025, học kỳ thứ 5."""
    dau = token(KEM)
    k = kh.get("/ke-hoach", headers=dau).json()
    assert k["ten_ky"] == "HK1 2024–2025" and k["ten_ky_dang_hoc"] == "HK2 2023–2024" and k["luu_luc"] is None
    loai = {m["ma_mon"]: m["loai"] for m in k["mon"]}
    assert sum(v == "hoc_lai" for v in loai.values()) == 14 and "M00" not in loai      # M00 đang học lại
    assert loai["BB5"] == "bat_buoc" and loai["TC3"] == "tu_chon" and "BB7" not in loai  # chưa tới kỳ 7
    assert k["mon"][0]["loai"] == "hoc_lai" and not any(m["chon"] for m in k["mon"])

    k = kh.put("/ke-hoach", headers=dau, json={"ma_mon": ["M01", "BB5"]}).json()
    assert {m["ma_mon"] for m in k["mon"] if m["chon"]} == {"M01", "BB5"} and k["luu_luc"]
    chay()                                     # đồng bộ lại không làm mất kế hoạch
    k = kh.put("/ke-hoach", headers=dau, json={"ma_mon": []}).json()
    assert not any(m["chon"] for m in k["mon"]) and k["luu_luc"]
    assert kh.put("/ke-hoach", headers=dau, json={"ma_mon": ["BB7"]}).status_code == 422
    assert [m["ma_mon"] for m in kh.get("/ke-hoach", headers=token(GIOI)).json()["mon"]] == ["BB5", "TC3"]


def test_mon_truong_da_xep_va_hoc_cai_thien():
    """Môn trường đã xếp cho kỳ tới được chọn sẵn; học lại bằng mã khác vẫn nhận ra qua tên."""
    def d(ma, ten, ky, chu=None):
        return {"nam_bat_dau": ky[0], "hoc_ky": ky[1], "ma_mon": ma, "ten_mon": ten, "so_tc": 3, "diem_chu": chu}
    diem = hoc_tap.trang_thai([d("A1", "Toán", (2022, 1), "F"), d("A2", "toán ", (2022, 2), "C"),
                               d("B", "Lý", (2022, 2), "VT"), d("C", "Hoá", (2022, 2), None),
                               d("A2", "Toán", (2023, 2)), d("B", "Lý", (2023, 2)), d("E", "Web", (2023, 2))], (2022, 2))
    assert [x["trang_thai"] for x in diem] == ["da_hoc_lai", "dat", "chua_dat", "chua_co_diem"] + ["du_kien"] * 3
    mon = hoc_tap.cac_mon_nen_hoc(diem, [{**d("E", "Web", (0, 0)), "hoc_ky_ct": 4, "bat_buoc": True}], 4)
    assert [(m["ma_mon"], m["loai"], m["da_xep"]) for m in mon] == [
        ("B", "hoc_lai", True), ("A2", "cai_thien", True), ("E", "bat_buoc", True)]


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
