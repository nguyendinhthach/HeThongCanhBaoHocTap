"""
Đặc trưng và nhãn từ dữ liệu API (data/api/, do tai_api.py tải về), cho hai
mục tiêu: "bị cảnh báo học vụ kỳ sau" (phần dưới đây) và "trượt môn" (bang_mon()).

Mỗi dòng = một sinh viên tại thời điểm vừa xong học kỳ k (HK1 hoặc HK2) và
chưa vào học kỳ k+1:
- X chỉ gồm thông tin đã có lúc đó;
- y = 1 nếu nhà trường ra quyết định cảnh báo học vụ cho kết quả của học kỳ k+1.

Ba điểm dễ sai của dữ liệu:
1. YearStudy/TermID của quyết định là kỳ BAN HÀNH; kỳ bị xét nằm trong
   FullText, vd "HK II, 2025-2026 (Cứu xét HK1, 2026-2027)".
2. Quyết định cho kỳ k ký muộn (HK1 ký tháng 3–4, HK2 ký tháng 9), đầu kỳ k+1
   có thể chưa có. Vì vậy chỉ đếm quyết định của các kỳ TRƯỚC k; riêng kỳ k thì
   tự áp luật QĐ 600 lên điểm (cột pham_luat).
3. AverageGatherScore4 chỉ là ĐTB các môn đạt trong kỳ, không phải ĐTB tích
   luỹ, nên ĐTB tích luỹ / TCTL / nợ tín chỉ phải tính lại từ điểm từng môn.

Học kỳ được đánh số liên tục: ky = 1 là HK1 2022-2023, 2 là HK2 2022-2023...

Chạy:  python ml/dac_trung_api.py     # in thống kê bộ dữ liệu
"""

import os
import re
import sys

import numpy as np
import pandas as pd

import gan_nhan


THU_MUC_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_MUC_API = os.path.join(THU_MUC_GOC, "data", "api")
NAM_GOC = 2022

KHONG_DAT = ("F", "VT")     # VT: vắng thi / không đủ điều kiện thi, tính 0 điểm
COT_DAC_TRUNG = [
    "ky_thu",               # đã học mấy học kỳ chính
    "dtb_hk", "dtb_hk_thay_doi", "tc_hk",
    "dtb_tl", "tctl", "no_tc",
    "so_mon_truot_hk", "ti_le_tc_truot_hk", "so_mon_vt_hk",
    "so_lan_truot_tong",
    "drl",
    "pham_luat",            # điểm kỳ k đã rơi vào diện cảnh báo của QĐ 600
    "so_quyet_dinh_truoc",  # số quyết định cảnh báo của các kỳ trước k
]

COT_MON = [
    # sinh viên, tính đến hết học kỳ chính gần nhất đã xong
    "dtb_hk", "dtb_tl", "no_tc", "so_lan_truot_tong", "drl",
    "tc_ky_nay",            # tổng TC đăng ký trong kỳ đang xét
    # môn học
    "so_tc", "ti_le_truot_mon", "so_lan_da_truot_mon",
]
# Môn ít lượt học thì kéo tỉ lệ trượt về mức chung, như thể có thêm từng này lượt
SO_LUOT_LAM_MUOT = 20

_MAU_KY_XET = re.compile(r"HK\s*(II|I|1|2|01|02)\b.*?(\d{4})\s*-\s*\d{4}")


def so_ky(nam_hoc, hoc_ky):
    """('2022-2023', 'HK02') -> 2. HK03 (hè) nằm giữa HK2 và HK1 năm sau: 2.5."""
    thu_tu = {"1": 1, "2": 2, "3": 2.5}[str(hoc_ky)[-1]]
    return (int(str(nam_hoc)[:4]) - NAM_GOC) * 2 + thu_tu


def ky_bi_xet(full_text, ky_ban_hanh):
    """Học kỳ bị xét cảnh báo, đọc từ nội dung quyết định.

    Vài quyết định chỉ ghi "(Cứu xét HK2, 2025-2026)", tức kỳ ban hành; kỳ bị
    xét khi đó là kỳ liền trước.
    """
    if re.search(r"học vụ\s*\(\s*Cứu xét", full_text):
        return ky_ban_hanh - 1
    khop = _MAU_KY_XET.search(full_text)
    if not khop:
        raise ValueError(f"Không đọc được học kỳ bị xét: {full_text!r}")
    hoc_ky = "2" if khop[1] in ("II", "2", "02") else "1"
    return so_ky(khop[2], hoc_ky)


def doc_canh_bao(quyet_dinh):
    """Bảng (StudentID, ky) các lần bị cảnh báo học vụ, mỗi kỳ một dòng."""
    c = quyet_dinh[quyet_dinh["FullText"].fillna("").str.contains("Cảnh báo học vụ")]
    ky = [ky_bi_xet(t, so_ky(n, h)) for t, n, h in zip(c["FullText"], c["YearStudy"], c["TermID"])]
    return c[["StudentID"]].assign(ky=ky).drop_duplicates().reset_index(drop=True)


def chuan_bi_mon(diem_mon, da_co_diem=True):
    """Các môn có tính điểm trung bình: bỏ GDTC/GDQP (*), môn 0 TC, môn chưa có
    điểm (da_co_diem=False thì ngược lại: chỉ lấy môn chưa có điểm)."""
    m = diem_mon[(diem_mon["DiemTK_Chu"].notna() == da_co_diem) & (diem_mon["Credits"] > 0)
                 & ~diem_mon["NotComputeAverageScore"].astype(bool)].copy()
    # không ghi học kỳ = môn được công nhận / chuyển điểm: coi như có từ trước (0)
    m["t"] = [0 if pd.isna(h) else so_ky(n, h) for n, h in zip(m["YearStudy"], m["TermID"])]
    m["truot"] = m["DiemTK_Chu"].isin(KHONG_DAT)
    m["diem_4"] = pd.to_numeric(m["DiemTK_4"], errors="coerce").fillna(0).where(~m["truot"], 0)
    m["mon"] = m["CurriculumName"].str.replace(r"<[^>]+>|\*", "", regex=True).str.strip().str.lower()
    return m


def _tich_luy(mon_da_hoc):
    """(ĐTB tích luỹ, TCTL, nợ TC, tổng số lần trượt) của một sinh viên.

    Môn học lại lấy lần điểm cao nhất (Điều 13.6); ĐTB tích luỹ chỉ tính các
    môn đạt (Điều 15.4).
    """
    tot_nhat = mon_da_hoc.sort_values("diem_4").drop_duplicates("mon", keep="last")
    dat = tot_nhat[~tot_nhat["truot"]]
    tctl = dat["Credits"].sum()
    dtb = float((dat["diem_4"] * dat["Credits"]).sum() / tctl) if tctl else 0.0
    return dtb, tctl, tot_nhat.loc[tot_nhat["truot"], "Credits"].sum(), int(mon_da_hoc["truot"].sum())


def bang_dac_trung(thu_muc=THU_MUC_API):
    """Mỗi (sinh viên, học kỳ k có điểm) một dòng: COT_DAC_TRUNG + StudentID, ky,
    khoa, canh_bao_ky_nay, canh_bao_ky_sau (NaN nếu k+1 chưa xét)."""
    doc = lambda ten: pd.read_csv(os.path.join(thu_muc, ten + ".csv"))
    hk, mon, canh_bao = doc("diem_hoc_ky"), chuan_bi_mon(doc("diem_mon")), doc_canh_bao(doc("quyet_dinh"))
    hk["ky"] = [so_ky(n, h) for n, h in zip(hk["YearStudy"], hk["TermID"])]
    ky_cuoi = hk["ky"].max()
    hk_theo_sv = dict(tuple(hk.sort_values("ky").groupby("StudentID")))
    da_canh_bao = canh_bao.groupby("StudentID")["ky"].apply(set).to_dict()

    cac_dong = []
    for sv, cua_sv in mon.groupby("StudentID"):
        ky_bi = da_canh_bao.get(sv, set())
        dtb_truoc, ky_thu = np.nan, 0
        for d in hk_theo_sv.get(sv, hk.iloc[:0]).itertuples():
            trong_ky = cua_sv[cua_sv["t"] == d.ky]
            if trong_ky.empty or pd.isna(d.AverageScore4):
                continue          # không học kỳ này: không có gì để dự đoán từ nó
            ky_thu += 1
            # điểm học kỳ hè ngay sau HK2 đã có trước khi vào HK1
            dtb_tl, tctl, no_tc, lan_truot = _tich_luy(cua_sv[cua_sv["t"] <= d.ky + (0.5 if d.ky % 2 == 0 else 0)])
            tc, tc_truot = trong_ky["Credits"].sum(), trong_ky.loc[trong_ky["truot"], "Credits"].sum()
            ly_do = gan_nhan.ly_do_canh_bao(d.AverageScore4, dtb_tl, tctl, no_tc, ky_thu == 1,
                                            tc_truot, tc)
            cac_dong.append({
                "StudentID": sv, "ky": int(d.ky), "khoa": NAM_GOC + (int(sv[:2]) - 22),
                "ky_thu": ky_thu, "dtb_hk": d.AverageScore4,
                "dtb_hk_thay_doi": d.AverageScore4 - dtb_truoc, "tc_hk": tc,
                "dtb_tl": dtb_tl, "tctl": tctl, "no_tc": no_tc,
                "so_mon_truot_hk": int(trong_ky["truot"].sum()), "ti_le_tc_truot_hk": tc_truot / tc,
                "so_mon_vt_hk": int((trong_ky["DiemTK_Chu"] == "VT").sum()),
                "so_lan_truot_tong": lan_truot, "drl": d.BehaviorScore,
                "pham_luat": int(bool(ly_do)),
                "so_quyet_dinh_truoc": sum(k < d.ky for k in ky_bi),
                "canh_bao_ky_nay": int(d.ky in ky_bi),
                "canh_bao_ky_sau": np.nan if d.ky == ky_cuoi else float(d.ky + 1 in ky_bi),
            })
            dtb_truoc = d.AverageScore4
    return pd.DataFrame(cac_dong)


def tao_du_lieu(bang=None):
    """(X, y, nhom, ky_du_doan) của các dòng đã biết kết quả kỳ sau."""
    bang = bang_dac_trung() if bang is None else bang
    b = bang[bang["canh_bao_ky_sau"].notna()].reset_index(drop=True)
    return (b[COT_DAC_TRUNG].astype(float), b["canh_bao_ky_sau"].astype(int),
            b["StudentID"], b["ky"] + 1)


def bang_mon(thu_muc=THU_MUC_API, bang_hk=None):
    """Mỗi (sinh viên, môn, học kỳ chính) một dòng: COT_MON + StudentID, mon,
    ten_mon, ky, so_luot_truoc (số lượt đã học môn này ở các kỳ trước), truot (NaN với các môn của kỳ đang học, chưa có điểm).

    X chỉ gồm thông tin có trước khi học kỳ bắt đầu: tỉ lệ trượt của môn tính
    từ các kỳ TRƯỚC, không dùng kết quả của chính kỳ đó. Bỏ học kỳ đầu tiên của
    mỗi sinh viên vì chưa có lịch sử học tập.
    """
    diem_mon = pd.read_csv(os.path.join(thu_muc, "diem_mon.csv"))
    bang_hk = bang_dac_trung(thu_muc) if bang_hk is None else bang_hk
    da_hoc, chua = chuan_bi_mon(diem_mon), chuan_bi_mon(diem_mon, da_co_diem=False)
    dang_hoc = chua[chua["t"] == bang_hk["ky"].max() + 1].assign(truot=np.nan)
    m = pd.concat([da_hoc, dang_hoc], ignore_index=True)
    m = m[(m["t"] >= 1) & (m["t"] % 1 == 0)].drop_duplicates(["StudentID", "mon", "t"], keep="last")
    m["truot"] = m["truot"].astype(float)
    m["tc_ky_nay"] = m.groupby(["StudentID", "t"])["Credits"].transform("sum")

    cac_ky = []
    for t, trong_ky in m.groupby("t"):
        truoc = da_hoc[da_hoc["t"] < t]
        if truoc.empty:
            continue
        theo_mon = truoc.groupby("mon")["truot"].agg(["sum", "size"])
        ti_le = ((theo_mon["sum"] + SO_LUOT_LAM_MUOT * truoc["truot"].mean())
                 / (theo_mon["size"] + SO_LUOT_LAM_MUOT))
        da_truot = truoc[truoc["truot"]].groupby(["StudentID", "mon"]).size().rename("so_lan_da_truot_mon")
        # học kỳ chính gần nhất đã học xong trước kỳ t
        lich_su = (bang_hk[bang_hk["ky"] < t].sort_values("ky").drop_duplicates("StudentID", keep="last")
                   [["StudentID", "dtb_hk", "dtb_tl", "no_tc", "so_lan_truot_tong", "drl"]])
        k = trong_ky.merge(lich_su, on="StudentID").join(da_truot, on=["StudentID", "mon"])
        k["ti_le_truot_mon"] = k["mon"].map(ti_le).fillna(truoc["truot"].mean())
        k["so_luot_truoc"] = k["mon"].map(theo_mon["size"]).fillna(0).astype(int)
        cac_ky.append(k)
    b = pd.concat(cac_ky, ignore_index=True)
    b["so_lan_da_truot_mon"] = b["so_lan_da_truot_mon"].fillna(0)
    b["ky"] = b["t"].astype(int)
    b["ten_mon"] = b["CurriculumName"].str.replace(r"<[^>]+>|\*", "", regex=True).str.strip()
    return b.rename(columns={"Credits": "so_tc"})[["StudentID", "mon", "ten_mon", "ky", "so_luot_truoc", *COT_MON, "truot"]]


def tao_du_lieu_mon(bang=None):
    """(X, y, nhom, ky) của các môn đã có kết quả."""
    bang = bang_mon() if bang is None else bang
    b = bang[bang["truot"].notna()].reset_index(drop=True)
    return b[COT_MON].astype(float), b["truot"].astype(int), b["StudentID"], b["ky"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bang = bang_dac_trung()
    X, y, nhom, ky = tao_du_lieu(bang)
    print(f"{len(X)} dòng, {y.sum()} ca bị cảnh báo kỳ sau ({y.mean():.1%}), {nhom.nunique()} sinh viên")
    print(pd.DataFrame({"ky_du_doan": ky, "y": y}).groupby("ky_du_doan")["y"].agg(["size", "sum"]).T.to_string())
    print("\nLuật QĐ 600 áp lên điểm tính lại, so với quyết định thật của cùng kỳ:")
    print(pd.crosstab(bang["pham_luat"], bang["canh_bao_ky_nay"]).to_string())
    print("\nÔ trống:", X.isna().sum()[lambda s: s > 0].to_dict())
    print(X.groupby(y).mean().T.round(2).to_string())

    bang_m = bang_mon(bang_hk=bang)
    X, y, nhom, ky = tao_du_lieu_mon(bang_m)
    print(f"\nTRƯỢT MÔN: {len(X)} lượt học, {y.sum()} trượt ({y.mean():.1%}), {nhom.nunique()} sinh viên; "
          f"{int(bang_m['truot'].isna().sum())} môn đang học")
    print(pd.DataFrame({"ky": ky, "y": y}).groupby("ky")["y"].agg(["size", "sum"]).T.to_string())
    print(X.groupby(y).mean().T.round(2).to_string())


if __name__ == "__main__":
    main()
