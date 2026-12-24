"""Bảng điểm và kế hoạch học tập của sinh viên, tính từ dữ liệu đồng bộ.

Không có học máy ở đây: danh sách môn cần học suy thẳng từ điểm, chương trình
đào tạo và các môn trường đã xếp cho học kỳ tới. Nguồn để trống cột môn tiên
quyết nên không kiểm tra được điều kiện đăng ký.
"""

import pandas as pd

import doc_cong_thong_tin as cong
from db import repo_canh_bao as repo
from db import repo_sinh_vien
from dich_vu import LoiDuLieu

DIEM_DAT = {"A", "B", "C", "D", "M"}        # M = được miễn
DIEM_TRUOT = {"F", "VT"}                    # VT = vắng thi
SO_BAT_BUOC_MOT_KY_TOI_DA = 15              # quá số này thì cột học kỳ của nguồn là sai
THU_TU_LOAI = {"hoc_lai": 0, "cai_thien": 1, "bat_buoc": 2, "tu_chon": 3}


def ky_sau(nam: int, hoc_ky: int, n: int = 1) -> tuple[int, int]:
    """Học kỳ chính thứ n sau (nam, hoc_ky)."""
    t = nam * 2 + hoc_ky - 1 + n
    return t // 2, t % 2 + 1


def _ten(mon: dict) -> str:
    return " ".join(mon["ten_mon"].lower().split())


def trang_thai(diem: list[dict], ky_co_diem: tuple[int, int]) -> list[dict]:
    """Thêm "trang_thai" cho từng dòng điểm (kỳ cũ trước). Một môn có thể học lại với mã
    khác nên so theo cả mã lẫn tên."""
    dat = {k for d in diem if d["diem_chu"] in DIEM_DAT for k in (d["ma_mon"], _ten(d))}
    ket_qua = []
    for d in diem:
        ky = (d["nam_bat_dau"], d["hoc_ky"])
        if d["diem_chu"] in DIEM_DAT:
            tt = "dat"
        elif d["diem_chu"] in DIEM_TRUOT:
            tt = "da_hoc_lai" if d["ma_mon"] in dat or _ten(d) in dat else "chua_dat"
        elif None in ky or ky <= ky_co_diem or ky[1] == 3:
            tt = "chua_co_diem"
        else:
            tt = "dang_hoc" if ky == ky_sau(*ky_co_diem) else "du_kien"
        ket_qua.append({**d, "trang_thai": tt})
    return ket_qua


def bang_diem(user_id: int) -> list[dict]:
    """Điểm từng học phần kèm trạng thái, kỳ cũ trước; môn được công nhận đứng đầu."""
    ky = repo_sinh_vien.ky_co_diem_gan_nhat()
    return trang_thai(repo_sinh_vien.diem_mon(user_id), ky) if ky else []


def cac_mon_nen_hoc(diem: list[dict], chuong_trinh: list[dict], ky_thu: int) -> list[dict]:
    """Các môn có thể đưa vào kế hoạch, theo thứ tự: học lại, học cải thiện, bắt buộc
    chưa học, tự chọn chưa học. `diem` là kết quả của trang_thai(); `ky_thu` là học kỳ
    thứ mấy của khoá, chỉ lấy môn chương trình xếp từ kỳ đó trở về trước."""
    ct_theo_khoa = {k: m for m in chuong_trinh for k in (m["ma_mon"], _ten(m))}
    xong = {k for d in diem if d["trang_thai"] in ("dat", "dang_hoc") for k in (d["ma_mon"], _ten(d))}
    du_kien = {k for d in diem if d["trang_thai"] == "du_kien" for k in (d["ma_mon"], _ten(d))}
    ket_qua, da_them = [], set()

    def them(mon, loai, hoc_ky_ct=None, **phu):
        if mon["ma_mon"] in da_them or _ten(mon) in da_them:
            return
        da_them.update((mon["ma_mon"], _ten(mon)))
        ket_qua.append({"ma_mon": mon["ma_mon"], "ten_mon": mon["ten_mon"], "so_tc": mon["so_tc"], "loai": loai,
                        "hoc_ky_ct": hoc_ky_ct, "da_xep": mon["ma_mon"] in du_kien or _ten(mon) in du_kien,
                        "diem_truoc": None, "tu_chon": None, **phu})

    for d in reversed(diem):                                # lần học gần nhất trước
        if d["trang_thai"] == "chua_dat" and d["ma_mon"] not in xong and _ten(d) not in xong:
            ct = ct_theo_khoa.get(d["ma_mon"]) or ct_theo_khoa.get(_ten(d))
            them(d, "hoc_lai", diem_truoc=d["diem_chu"], tu_chon=None if ct is None else not ct["bat_buoc"])
    for d in diem:
        if d["trang_thai"] == "du_kien":
            ct = ct_theo_khoa.get(d["ma_mon"]) or ct_theo_khoa.get(_ten(d))
            them(d, "cai_thien" if d["ma_mon"] in xong or _ten(d) in xong else
                    "bat_buoc" if ct and ct["bat_buoc"] else "tu_chon")
    for m in chuong_trinh:
        if m["ma_mon"] in xong or _ten(m) in xong or m["so_tc"] <= 0:
            continue
        if m["hoc_ky_ct"] is None or m["hoc_ky_ct"] <= ky_thu:
            them(m, "bat_buoc" if m["bat_buoc"] else "tu_chon", hoc_ky_ct=m["hoc_ky_ct"])
    # Môn bắt buộc bị bỏ lại từ kỳ sớm xếp trước; môn tự chọn thì ngược lại, kỳ gần nhất trước
    return sorted(ket_qua, key=lambda m: (
        THU_TU_LOAI[m["loai"]], not m["da_xep"],
        (m["hoc_ky_ct"] or 0) * (-1 if m["loai"] == "tu_chon" else 1), m["ten_mon"]))


def ke_hoach(user_id: int) -> dict | None:
    """Kế hoạch cho học kỳ sau học kỳ đang học. Chưa lưu lần nào thì chọn sẵn các môn
    trường đã xếp cho sinh viên ở học kỳ đó. Chưa có dữ liệu thì None."""
    ky_co_diem, moi = repo_sinh_vien.ky_co_diem_gan_nhat(), repo.lan_cap_nhat_moi_nhat(user_id)
    if ky_co_diem is None or moi is None:
        return None
    nam, hoc_ky = ky_sau(*ky_co_diem, 2)
    thong_tin = moi["thong_tin"]
    ky_thu = (nam - thong_tin["nam_nhap_hoc"]) * 2 + hoc_ky
    diem = trang_thai(repo_sinh_vien.diem_mon(user_id), ky_co_diem)
    mon = cac_mon_nen_hoc(diem, repo_sinh_vien.chuong_trinh(thong_tin["nganh"] or ""), ky_thu)
    da_luu = repo_sinh_vien.ke_hoach(user_id, nam, hoc_ky)
    for m in mon:
        m["chon"] = m["ma_mon"] in da_luu["ma_mon"] if da_luu else m["da_xep"]

    tc = pd.DataFrame([d for d in diem if d["diem_chu"] and d["tinh_dtb"] and d["hoc_ky"] in (1, 2)],
                      columns=["nam_bat_dau", "hoc_ky", "so_tc"])
    tc_moi_ky = tc.groupby(["nam_bat_dau", "hoc_ky"])["so_tc"].sum()
    return {"ten_ky": cong.ten_mot_ky(hoc_ky, nam), "nam_bat_dau": nam, "hoc_ky": hoc_ky, "mon": mon,
            "ten_ky_dang_hoc": cong.ten_mot_ky(*reversed(ky_sau(*ky_co_diem))),
            "tc_trung_binh": round(float(tc_moi_ky.mean()), 1) if len(tc_moi_ky) else None,
            "luu_luc": da_luu["thoi_diem"] if da_luu else None}


def luu_ke_hoach(user_id: int, ma_mon: list[str]) -> dict:
    """Lưu các môn đã chọn, trả về kế hoạch mới. Chỉ nhận môn có trong danh sách."""
    kh = ke_hoach(user_id)
    if kh is None:
        raise LoiDuLieu("Chưa có dữ liệu học tập nên chưa lập được kế hoạch.")
    la = set(ma_mon) - {m["ma_mon"] for m in kh["mon"]}
    if la:
        raise LoiDuLieu("Có môn không nằm trong danh sách có thể chọn.", sorted(la))
    repo_sinh_vien.luu_ke_hoach(user_id, kh["nam_bat_dau"], kh["hoc_ky"], sorted(set(ma_mon)))
    return ke_hoach(user_id)
