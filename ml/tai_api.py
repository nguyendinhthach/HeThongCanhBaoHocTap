"""
Tải dữ liệu từ API của thầy Hiếu (cấu trúc giống online.dlu) về data/api/.

Đợt 1, đủ để huấn luyện mô hình cảnh báo học vụ:
- sinh_vien.csv:   mã sinh viên, lớp, chương trình đào tạo.
- diem_hoc_ky.csv: một dòng = một sinh viên trong một học kỳ đã có điểm.
- quyet_dinh.csv:  quyết định của từng sinh viên. Nhãn nằm trong cột FullText
  ("Cảnh báo học vụ(...)"); YearStudy / TermID là học kỳ RA quyết định, không
  phải học kỳ bị xét.

Đợt 2, cho dự đoán trượt môn và kế hoạch học tập (thêm --dot2):
- diem_mon.csv:     một dòng = một môn của một sinh viên trong một học kỳ.
- chuong_trinh.csv: các môn của từng chương trình, môn học trước / tiên quyết.

Chỉ giữ các cột trong COT_*: họ tên, ngày sinh, nơi sinh... bị bỏ ngay khi nhận.
Gọi lần lượt, có nghỉ, thử lại khi máy chủ lỗi. Dừng giữa chừng thì chạy lại sẽ
tải tiếp phần còn thiếu, không gọi lại phần đã có (tam/*.jsonl).

Cần HT_DLU_API_KEY trong .env. Chạy: python ml/tai_api.py [--dot2]
"""

import json
import os
import sys
import time

import httpx
import pandas as pd
from dotenv import load_dotenv

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_MUC = os.path.join(GOC, "data", "api")
THU_MUC_TAM = os.path.join(THU_MUC, "tam")
DIA_CHI_MAC_DINH = "https://quan-ly-dao-tao-api.nguyentronghieu.io.vn"

CAC_LOP = ["ITK46A", "ITK46B", "ITK47A", "ITK47B", "ITK47C",
           "ITK48A", "ITK48B", "ITK49A", "ITK49B", "ITK49C"]
NAM_CUOI = 2025          # năm học cuối đã đủ điểm: 2025-2026
NGHI = 0.3               # giây nghỉ giữa hai lần gọi
SO_LAN_THU = 4

COT_SINH_VIEN = ["StudentID", "ClassStudentID", "StudyProgramID"]
COT_DIEM = ["StudentID", "STC", "AverageScore", "AverageScore4",
            "AverageGatherScore", "AverageGatherScore4", "BehaviorScore"]
COT_QUYET_DINH = ["StudentID", "YearStudy", "TermID", "FullText",
                  "DecisionName", "DecisionTypeID", "SignDate"]
COT_MON = ["StudentID", "YearStudy", "TermID", "CurriculumID", "CurriculumName", "Credits",
           "DiemTK_10", "DiemTK_4", "DiemTK_Chu", "IsPass", "NotComputeAverageScore"]
COT_CHUONG_TRINH = ["MaHP", "TenHP", "STC", "LT", "TH", "HocKy", "BatBuoc",
                    "HPHocTruoc", "HPTienQuyet"]


class LoiKhoa(Exception):
    """Key sai, hết hạn hoặc bị giới hạn: dừng hẳn, không thử lại."""


def goi(khach, chuc_nang, noi_dung):
    """Gọi một chức năng, trả về danh sách trong `body`; None nếu thử hết lượt vẫn lỗi."""
    for lan in range(SO_LAN_THU):
        time.sleep(NGHI if lan == 0 else 3 * lan)
        try:
            tra_loi = khach.post(f"/api/v1/{chuc_nang}", json=noi_dung)
        except httpx.HTTPError:
            continue
        if tra_loi.status_code in (401, 403, 429):
            raise LoiKhoa(f"{chuc_nang}: máy chủ trả mã {tra_loi.status_code}")
        if tra_loi.status_code == 404:      # không có dữ liệu cho khoá này
            return []
        if tra_loi.status_code == 200:
            try:
                du_lieu = tra_loi.json()
            except ValueError:
                continue
            if du_lieu.get("ok"):
                return du_lieu.get("body") or []
    return None


def goi_diem_mon(khach, _, noi_dung):
    """Bảng điểm chi tiết, trải phẳng năm -> học kỳ -> môn.

    Khoá 48 có mã chuyên ngành (CQ24CT-PM) nhưng bảng điểm nằm ở mã gốc (CQ24CT).
    """
    for ma_ct in dict.fromkeys([noi_dung["p2"], noi_dung["p2"].split("-")[0]]):
        body = goi(khach, "LayBangDiemSinhVien", {**noi_dung, "p2": ma_ct, "p3": "ALL", "p4": "ALL"})
        if body is None:
            return None
        mon = [m for nam in body for hk in nam.get("DanhSachDiem") or []
               for m in hk.get("DanhSachDiemHK") or []]
        if mon:
            return mon
    return []


def goi_chuong_trinh(khach, chuc_nang, noi_dung):
    body = goi(khach, chuc_nang, noi_dung)
    return body if not body else body.get("tbStudyPrograms") or []


def tai_nhom(khach, ten, chuc_nang, cac_viec, cot, ham_goi=goi):
    """Tải [(khoá, nội dung gửi, cột thêm)], ghi từng việc vào tam/<ten>.jsonl. Trả về DataFrame."""
    tep = os.path.join(THU_MUC_TAM, f"{ten}.jsonl")
    da_co = {}
    if os.path.exists(tep):
        with open(tep, encoding="utf-8") as f:
            for dong in f:
                try:
                    muc = json.loads(dong)
                except ValueError:      # dòng ghi dở khi bị ngắt
                    continue
                da_co[muc["khoa"]] = muc["dong"]
    con_lai = [v for v in cac_viec if v[0] not in da_co]
    print(f"{ten}: cần {len(cac_viec)}, đã có {len(cac_viec) - len(con_lai)}", flush=True)
    loi = []
    with open(tep, "a", encoding="utf-8") as f:
        for khoa, noi_dung, them in con_lai:
            body = ham_goi(khach, chuc_nang, noi_dung)
            if body is None:
                loi.append(khoa)
                continue
            dong = [{**{c: r.get(c) for c in cot}, **them} for r in body]
            da_co[khoa] = dong
            f.write(json.dumps({"khoa": khoa, "dong": dong}, ensure_ascii=False) + "\n")
            f.flush()
    if loi:
        print(f"  còn lỗi {len(loi)} việc, chạy lại để tải tiếp")
    return pd.DataFrame([d for v in cac_viec for d in da_co.get(v[0], [])]), len(loi)


def viec_diem():
    """Các học kỳ đã đủ điểm của từng lớp (khoá 46 nhập học năm 2022)."""
    return [(f"{lop}|{nam}|{hk}",
             {"YearStudy": f"{nam}-{nam + 1}", "TermId": hk, "Id": lop},
             {"ClassStudentID": lop, "YearStudy": f"{nam}-{nam + 1}", "TermID": hk})
            for lop in CAC_LOP
            for nam in range(1976 + int(lop[3:5]), NAM_CUOI + 1)
            for hk in ("HK01", "HK02")]


def main():
    load_dotenv(os.path.join(GOC, ".env"))
    khoa = os.getenv("HT_DLU_API_KEY")
    if not khoa:
        sys.exit("Thiếu HT_DLU_API_KEY trong .env")
    os.makedirs(THU_MUC_TAM, exist_ok=True)
    tong_loi = 0
    with httpx.Client(base_url=os.getenv("HT_DLU_API_URL", DIA_CHI_MAC_DINH),
                      headers={"X-API-KEY": khoa}, timeout=40) as khach:
        sinh_vien, loi = tai_nhom(khach, "sinh_vien", "LayDanhSachSinhVienTheoLop",
                                  [(lop, {"Id": lop}, {}) for lop in CAC_LOP], COT_SINH_VIEN)
        tong_loi += loi
        diem, loi = tai_nhom(khach, "diem_hoc_ky", "LayBangDiemSinhVienTheoLop", viec_diem(), COT_DIEM)
        tong_loi += loi
        quyet_dinh, loi = tai_nhom(khach, "quyet_dinh", "LayDanhSachQuyetDinh",
                                   [(ma, {"p1": ma}, {}) for ma in sinh_vien["StudentID"].unique()],
                                   COT_QUYET_DINH)
        tong_loi += loi
        cac_bang = [("sinh_vien", sinh_vien), ("diem_hoc_ky", diem), ("quyet_dinh", quyet_dinh)]
        if "--dot2" in sys.argv:
            cac_ct = sorted(sinh_vien["StudyProgramID"].unique())
            chuong_trinh, loi = tai_nhom(khach, "chuong_trinh", "LayDanhSachHocPhanTheoCTDT",
                                         [(ct, {"p1": ct}, {"StudyProgramID": ct}) for ct in cac_ct],
                                         COT_CHUONG_TRINH, goi_chuong_trinh)
            tong_loi += loi
            diem_mon, loi = tai_nhom(khach, "diem_mon", "LayBangDiemSinhVien",
                                     [(sv.StudentID, {"p1": sv.StudentID, "p2": sv.StudyProgramID}, {})
                                      for sv in sinh_vien.itertuples()],
                                     COT_MON, goi_diem_mon)
            tong_loi += loi
            cac_bang += [("chuong_trinh", chuong_trinh), ("diem_mon", diem_mon)]
    for ten, bang in cac_bang:
        bang.to_csv(os.path.join(THU_MUC, f"{ten}.csv"), index=False, encoding="utf-8-sig")
        print(f"{ten}.csv: {len(bang)} dòng")
    print("XONG" if tong_loi == 0 else f"CHƯA ĐỦ: còn {tong_loi} việc lỗi")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except LoiKhoa as e:
        sys.exit(f"Dừng: {e}")
