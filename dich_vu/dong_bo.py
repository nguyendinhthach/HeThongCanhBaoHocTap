"""Đồng bộ dữ liệu của trường (data/api/, do ml/tai_api.py tải) vào CSDL và dự
đoán cho mọi sinh viên. Sinh viên đăng nhập là thấy kết quả, không phải nhập gì.

Mỗi lần chạy:
1. tạo tài khoản cho sinh viên mới (đăng nhập bằng MSSV, mật khẩu chung);
2. thay toàn bộ điểm học phần, quyết định cảnh báo và chương trình đào tạo;
3. sinh viên nào có số liệu thay đổi thì thêm một lần cập nhật mới;
4. dự đoán cho sinh viên có số liệu mới, hoặc khi mô hình đã train lại;
5. xếp email cho người có mức "cao", mỗi học kỳ nhiều nhất một email
   (can_gui_email). Lượt nạp dữ liệu đầu tiên của hệ thống không gửi.

Chạy lại bao nhiêu lần cũng được: không có gì thay đổi thì không ghi thêm.
Tính đặc trưng phải làm trên cả trường một lượt (tỉ lệ trượt của môn cần điểm
của mọi sinh viên), nên dự đoán chạy ở đây chứ không chạy lúc mở trang.

Chạy:  python -m dich_vu.dong_bo
"""

import hashlib
import json
import logging
import os
import sys
from datetime import datetime

import pandas as pd

import dac_trung_api as dt
import doc_cong_thong_tin as cong
import goi_y
import mo_hinh_api
from db import bao_mat, repo_sinh_vien
from db import repo_canh_bao as repo
from dich_vu import LoiDuLieu, cau_hinh, thong_bao
from dich_vu.hoc_tap import SO_BAT_BUOC_MOT_KY_TOI_DA
from gan_nhan import SO_LAN_CANH_BAO_THOI_HOC
from mo_hinh_cuoi import muc_nguy_co

_log = logging.getLogger(__name__)
CHUA_DU_LUOT_HOC = "Môn này chưa có đủ người học trước đó nên chưa dự đoán được"


def nam_hoc_ky(ky: int) -> tuple[int, int]:
    """Số thứ tự kỳ của dac_trung_api (1 = HK1 2022-2023) -> (năm bắt đầu, học kỳ)."""
    return dt.NAM_GOC + (ky - 1) // 2, 2 if ky % 2 == 0 else 1


def _ten_ky(ky: int) -> str:
    nam, hoc_ky = nam_hoc_ky(ky)
    return cong.ten_mot_ky(hoc_ky, nam)


def _none(v):
    return None if pd.isna(v) else v


def _dong_diem_mon(diem_mon: pd.DataFrame, ids: dict) -> list[dict]:
    d = diem_mon[diem_mon["StudentID"].isin(ids)]
    ten = d["CurriculumName"].str.replace(r"<[^>]+>|\*", "", regex=True).str.strip()
    diem_10, diem_4 = (pd.to_numeric(d[c], errors="coerce") for c in ("DiemTK_10", "DiemTK_4"))
    return [{"user_id": ids[sv], "nam_bat_dau": None if pd.isna(nam) else int(nam[:4]),
             "hoc_ky": None if pd.isna(hk) else int(hk[-1]), "ma_mon": str(ma), "ten_mon": t,
             "so_tc": float(tc), "diem_10": _none(d10), "diem_4": _none(d4), "diem_chu": _none(chu),
             "tinh_dtb": int(not khong_tinh)}
            for sv, nam, hk, ma, t, tc, d10, d4, chu, khong_tinh in zip(
                d["StudentID"], d["YearStudy"], d["TermID"], d["CurriculumID"], ten, d["Credits"],
                diem_10, diem_4, d["DiemTK_Chu"], d["NotComputeAverageScore"].astype(bool))]


def _dong_quyet_dinh(quyet_dinh: pd.DataFrame, ids: dict) -> list[dict]:
    cb = quyet_dinh[quyet_dinh["FullText"].fillna("").str.contains("Cảnh báo học vụ")]
    ket_qua = {}
    for d in cb.itertuples():
        if d.StudentID in ids:
            ky = dt.ky_bi_xet(d.FullText, dt.so_ky(d.YearStudy, d.TermID))
            nam, hoc_ky = nam_hoc_ky(int(ky))
            ket_qua[d.StudentID, ky] = {
                "user_id": ids[d.StudentID], "nam_bat_dau": nam, "hoc_ky": hoc_ky, "noi_dung": d.FullText[:200],
                "ngay_ky": None if pd.isna(d.SignDate) else datetime.strptime(d.SignDate, "%d/%m/%Y").date()}
    return list(ket_qua.values())


def _dong_chuong_trinh(ct: pd.DataFrame) -> list[dict]:
    ct = ct.drop_duplicates(["StudyProgramID", "MaHP"])
    bat_buoc = ct["BatBuoc"].eq("Bắt Buộc")
    hoc_ky = pd.to_numeric(ct["HocKy"].str.extract(r"(\d+)")[0], errors="coerce")
    # Chương trình khoá 2022 ghi gần hết môn bắt buộc vào "Học kỳ 1": không dùng số học kỳ đó
    so_mon = ct[bat_buoc].groupby([ct["StudyProgramID"], hoc_ky]).size()
    sai = set(so_mon[so_mon > SO_BAT_BUOC_MOT_KY_TOI_DA].index)
    return [{"nganh": nganh, "ma_mon": str(ma), "ten_mon": ten.strip(), "so_tc": 0 if pd.isna(tc) else float(tc),
             "hoc_ky_ct": None if pd.isna(hk) or (nganh, hk) in sai else int(hk), "bat_buoc": int(bb)}
            for nganh, ma, ten, tc, hk, bb in zip(ct["StudyProgramID"], ct["MaHP"], ct["TenHP"], ct["STC"],
                                                  hoc_ky, bat_buoc)]


def _bang_hoc_ky(cua_sv: pd.DataFrame) -> pd.DataFrame:
    """Các dòng bang_dac_trung() của một sinh viên -> cột của repo.luu_lan_cap_nhat()."""
    nam_hk = [nam_hoc_ky(k) for k in cua_sv["ky"]]
    return pd.DataFrame({
        "hoc_ky": cua_sv["ky_thu"], "nam_bat_dau": [n for n, _ in nam_hk], "ky_trong_nam": [h for _, h in nam_hk],
        "tc_dat_hk": (cua_sv["tc_hk"] * (1 - cua_sv["ti_le_tc_truot_hk"])).round(1), "dtb_hk": cua_sv["dtb_hk"].round(2),
        "tctl": cua_sv["tctl"], "tc_dang_ky": cua_sv["tctl"] + cua_sv["no_tc"],
        "dtb_tl": cua_sv["dtb_tl"].round(2), "drl": cua_sv["drl"], "muc_vang": None, "hoc_phi": None,
    }).reset_index(drop=True)


def so_ky_canh_bao_lien_tiep(cua_sv: pd.DataFrame, ky_da_xet: int) -> int:
    """Số học kỳ gần nhất bị cảnh báo liên tiếp, theo quyết định của trường; kỳ
    chưa có quyết định (sau ky_da_xet) thì tự xét theo QĐ 600."""
    dem = 0
    for d in cua_sv.sort_values("ky", ascending=False).itertuples():
        if not (d.canh_bao_ky_nay if d.ky <= ky_da_xet else d.pham_luat):
            break
        dem += 1
    return dem


def _ket_qua(cb, mon: pd.DataFrame, hk: pd.DataFrame, lien_tiep: int, goi_cb: dict, goi_tm: dict) -> list[dict]:
    """Các dict cho repo.luu_du_doan(): cảnh báo, thôi học, từng môn."""
    cho = {"cho_thu_tu": int(hk["hoc_ky"].iloc[-1]) + 1, "cho_ten": _ten_ky(cb["du_doan_cho_ky"])}
    ban = lambda goi: {"phuong_phap": goi["phuong_phap"], "phien_ban_mo_hinh": goi["thoi_diem"], "nguong": goi["nguong"]}
    diem = float(cb["xac_suat"])
    ket_qua = [{**cho, **ban(goi_cb), "muc_tieu": "canh_bao", "diem_nguy_co": diem, "muc_nguy_co": cb["muc"],
                "bao_dong": cb["muc"] == "cao", "ly_do": cb["ly_do"], "dong_gop": cb["dong_gop"],
                "goi_y": goi_y.goi_y_hoc_ky(hk, lien_tiep=lien_tiep)}]

    can = SO_LAN_CANH_BAO_THOI_HOC - 1
    co_the = lien_tiep >= can      # Điều 18.2a: thôi học khi bị cảnh báo lần thứ 3 liên tiếp
    ket_qua.append({
        **cho, **ban(goi_cb), "muc_tieu": "thoi_hoc", "diem_nguy_co": diem if co_the else 0.0,
        "bao_dong": co_the and cb["muc"] == "cao", "muc_nguy_co": cb["muc"] if co_the else "thap",
        "ly_do": cb["ly_do"] if co_the else [], "dong_gop": cb["dong_gop"] if co_the else [], "goi_y": [],
        "ghi_chu": f"Đã bị cảnh báo {lien_tiep} kỳ liên tiếp." if co_the else
                   f"Chưa thể xảy ra ở kỳ này: mới bị cảnh báo {lien_tiep} kỳ liên tiếp, cần {can} kỳ liên tiếp."})

    for stt, d in enumerate(mon.to_dict("records"), start=1):
        chua = d["muc"] == "chua_du_doan"
        ket_qua.append({
            **cho, **ban(goi_tm), "muc_tieu": "truot_mon", "stt_mon": stt,
            "diem_nguy_co": None if chua else float(d["xac_suat"]), "muc_nguy_co": d["muc"],
            "bao_dong": d["muc"] == "cao", "ly_do": d["ly_do"], "dong_gop": d["dong_gop"], "goi_y": [],
            "ghi_chu": CHUA_DU_LUOT_HOC if chua else None})
    return ket_qua


def can_gui_email(lich_su: list[dict]) -> bool:
    """`lich_su`: các lần dự đoán của một sinh viên, mới nhất trước. Gửi khi mức "cao"
    là tin mới: lần dự đoán đầu tiên, trước đó chưa cao, hoặc cao nhưng cho học kỳ khác."""
    if lich_su[0]["muc_nguy_co"] != "cao":
        return False
    return (len(lich_su) < 2 or lich_su[1]["muc_nguy_co"] != "cao"
            or lich_su[1]["cho_ten"] != lich_su[0]["cho_ten"])


def dong_bo(thu_muc: str = dt.THU_MUC_API) -> dict:
    """Chạy một lượt đồng bộ, trả về số lượng đã làm ở từng bước."""
    if not os.path.exists(os.path.join(thu_muc, "sinh_vien.csv")):
        raise LoiDuLieu(f"Chưa có dữ liệu ở {thu_muc}: chạy python ml/tai_api.py --dot2 trước.")
    doc = lambda ten: pd.read_csv(os.path.join(thu_muc, ten + ".csv"))
    sinh_vien = doc("sinh_vien").drop_duplicates("StudentID")
    goi_cb, goi_tm = mo_hinh_api.tai("canh_bao"), mo_hinh_api.tai("truot_mon")

    # 1. Tài khoản
    da_co = repo_sinh_vien.id_theo_mssv()
    moi = sinh_vien[~sinh_vien["StudentID"].isin(da_co)]
    if len(moi):
        # bcrypt chậm có chủ ý; mật khẩu chung nên băm một lần dùng cho mọi tài khoản mới
        bam = bao_mat.bam(cau_hinh.mat_khau_mac_dinh())
        repo_sinh_vien.them_tai_khoan([
            {"mssv": d.StudentID, "lop": d.ClassStudentID, "email": f"{d.StudentID.lower()}@dlu.edu.vn",
             "ho_ten": f"Sinh viên {d.StudentID}", "mat_khau_hash": bam} for d in moi.itertuples()])
    tat_ca = repo_sinh_vien.id_theo_mssv()
    ids = {sv: tat_ca[sv] for sv in sinh_vien["StudentID"]}

    # 2. Điểm học phần, quyết định, chương trình đào tạo
    repo_sinh_vien.thay_diem_va_quyet_dinh(_dong_diem_mon(doc("diem_mon"), ids),
                                           _dong_quyet_dinh(doc("quyet_dinh"), ids))
    repo_sinh_vien.thay_chuong_trinh(_dong_chuong_trinh(doc("chuong_trinh")))

    # 3–5. Lần cập nhật, dự đoán, email
    bang_hk = dt.bang_dac_trung(thu_muc)
    bang_mon = dt.bang_mon(thu_muc, bang_hk)
    ky_cuoi = int(bang_hk["ky"].max())
    ky_da_xet = int(bang_hk.loc[bang_hk["canh_bao_ky_nay"] == 1, "ky"].max()) if bang_hk["canh_bao_ky_nay"].any() else 0
    kq_cb = mo_hinh_api.du_doan(bang_hk[bang_hk["ky"] == ky_cuoi], goi_cb).set_index("StudentID")
    mon_toi = bang_mon[bang_mon["ky"] == ky_cuoi + 1]
    kq_mon = mon_toi[["so_tc"]].join(mo_hinh_api.du_doan(mon_toi, goi_tm)) if len(mon_toi) else mon_toi
    mon_theo_sv = dict(tuple(kq_mon.sort_values("ten_mon").groupby("StudentID"))) if len(kq_mon) else {}
    nganh = sinh_vien.set_index("StudentID")["StudyProgramID"]
    phien_ban = {goi_cb["thoi_diem"], goi_tm["thoi_diem"]}
    tinh_trang = repo_sinh_vien.tinh_trang_dong_bo()
    # Hệ thống mới nạp dữ liệu lần đầu thì không gửi: ra hàng trăm email cùng lúc
    nap_lan_dau = not any(t["phien_ban"] for t in tinh_trang.values())

    dem = {"tai_khoan_moi": len(moi), "lan_cap_nhat_moi": 0, "du_doan": 0, "email": 0}
    for sv, cua_sv in bang_hk.groupby("StudentID"):
        if sv not in ids:
            continue
        uid, cu = ids[sv], tinh_trang.get(ids[sv])
        hk, mon = _bang_hoc_ky(cua_sv), mon_theo_sv.get(sv, kq_mon.iloc[:0])
        dau_van = hashlib.sha256((hk.to_json() + json.dumps(
            mon[["ten_mon", "so_tc"]].to_numpy().tolist() if len(mon) else [], ensure_ascii=False)
            ).encode()).hexdigest()
        if cu and cu["dau_van"] == dau_van:
            lcn = cu["lcn_id"]
        else:
            lcn = repo.luu_lan_cap_nhat(
                uid, "api", {"nam_nhap_hoc": int(cua_sv["khoa"].iloc[0]), "nganh": nganh[sv]}, hk,
                pd.DataFrame({"stt_mon": range(1, len(mon) + 1), "ten_mon": mon["ten_mon"].tolist(),
                              "so_tc": mon["so_tc"].tolist()}) if len(mon) else pd.DataFrame())
            repo_sinh_vien.ghi_dau_van(lcn, dau_van)
            dem["lan_cap_nhat_moi"] += 1
            cu = None
        if sv not in kq_cb.index or (cu and cu["phien_ban"] and cu["phien_ban"] <= phien_ban):
            continue          # nghỉ học kỳ vừa rồi nên không có gì để dự đoán, hoặc đã dự đoán rồi
        cb = kq_cb.loc[sv]
        ket_qua = _ket_qua(cb, mon, hk, so_ky_canh_bao_lien_tiep(cua_sv, ky_da_xet), goi_cb, goi_tm)
        ids_du_doan = repo.luu_du_doan(lcn, ket_qua)
        dem["du_doan"] += 1
        if not nap_lan_dau and can_gui_email(repo.lich_su_du_doan(uid, gioi_han=2)):
            tieu_de, noi_dung = thong_bao.soan_email_canh_bao(f"sinh viên {sv}", repo.ket_qua_moi_nhat(uid))
            # moc + lan_nhac: CSDL chặn email thứ hai cho cùng một học kỳ
            if repo.them_email(uid, "canh_bao", tieu_de, noi_dung, moc=ket_qua[0]["cho_ten"], lan_nhac=1,
                               du_doan_id=ids_du_doan[0]) is not None:
                dem["email"] += 1
    _log.info("Đồng bộ xong: %s", dem)
    return dem


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(dong_bo())
