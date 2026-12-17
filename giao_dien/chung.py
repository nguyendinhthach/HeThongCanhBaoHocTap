"""Phần dùng chung của các trang: thương hiệu, gọi API, định dạng số và ngày.

Tách khỏi app.py vì app.py là file Streamlit chạy lại mỗi lần bấm, trang khác
không import được.
"""

import base64
import os

import numpy as np
import pandas as pd
import streamlit as st

import khach_api as api
from ui import blocks as b

TEN_UNG_DUNG = "Lighthouse"
TEN_LOGO = "Lighthouse DLU"                      # chữ trên logo
KHAU_HIEU = "Cảnh báo sớm nguy cơ học tập"
CHAN_TRANG = f"{TEN_UNG_DUNG} · {KHAU_HIEU} · Đồ án chuyên ngành — Trường Đại học Đà Lạt"

# Tông màu Lighthouse (theo logo), đè lên màu xanh dương của bộ UI cũ
MAU_DEM, MAU_DEN = "#12263f", "#ffd166"          # xanh đêm, vàng đèn
MAU_DEM_HOVER, MAU_KEM, MAU_KEM_DAM = "#1f3a5c", "#f6f3ec", "#ebe4d4"
MAU_NEN = "#fffdf8"                              # nền trang, trùng .streamlit/config.toml
MAU_TANG, MAU_GIAM = "#b9531f", "#2467a8"        # cam: tăng nguy cơ, xanh dương: giảm nguy cơ
# Logo: ngang nền tối cho thanh tiêu đề, ngang nền sáng cho màn đăng nhập, icon cho tab trình duyệt
THU_MUC_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
ICON = os.path.join(THU_MUC_ASSETS, "icon.svg")


def anh_svg(ten_file, cao, mo_ta=TEN_LOGO):
    """Thẻ <img> nhúng thẳng file SVG (data URI) để đặt được vào khối HTML."""
    with open(os.path.join(THU_MUC_ASSETS, ten_file), "rb") as f:
        du_lieu = base64.b64encode(f.read()).decode()
    return f'<img src="data:image/svg+xml;base64,{du_lieu}" alt="{mo_ta}" style="height:{cao}px;display:block">'


TEN_MUC = {"cao": "Nguy cơ cao", "trung_binh": "Nguy cơ trung bình", "thap": "Nguy cơ thấp",
           "chua_du_doan": "Chưa dự đoán"}


def ve_json(bang):
    """DataFrame -> list dict gửi API: NaN thành None, số numpy thành số Python."""
    return [{k: (None if not isinstance(v, (list, dict)) and pd.isna(v) else
                 v.item() if isinstance(v, np.generic) else v) for k, v in dong.items()}
            for dong in bang.astype(object).to_dict("records")]


def ngay_gio(chuoi):
    return "" if not chuoi else pd.to_datetime(chuoi).strftime("%d/%m/%Y %H:%M")


def ten_ky(dong):
    if pd.isna(dong.get("ky_trong_nam")) or pd.isna(dong.get("nam_bat_dau")):
        return f"Học kỳ {int(dong['hoc_ky'])}"
    nam = int(dong["nam_bat_dau"])
    return f"HK{int(dong['ky_trong_nam'])} {nam}–{nam + 1}"


def dang_xuat():
    for khoa in list(st.session_state.keys()):
        del st.session_state[khoa]


def di_toi(trang):
    st.session_state.trang = trang
    st.rerun()


def hien_loi(loi):
    st.error(loi.thong_bao + ("\n\n" + "\n".join(f"- {c}" for c in loi.chi_tiet) if loi.chi_tiet else ""))


def goi(ham, *tham_so, **tham_so_ten):
    """Gọi API; lỗi thì hiện lên và dừng trang. Phiên hết hạn thì về màn hình đăng nhập."""
    try:
        return ham(*tham_so, **tham_so_ten)
    except api.LoiApi as loi:
        if loi.ma_http == 401 and st.session_state.get("token"):
            dang_xuat()
            st.session_state.thong_bao = ("warning", loi.thong_bao)
            st.rerun()
        hien_loi(loi)
        st.stop()


def hien_thong_bao():
    if "thong_bao" in st.session_state:
        loai, noi_dung = st.session_state.pop("thong_bao")
        getattr(st, loai)(noi_dung)


def cho_nhap_tay():
    """Luồng tự đăng ký và nhập điểm tay có đang bật không (HT_CHO_NHAP_TAY của API)."""
    if "cho_nhap_tay" not in st.session_state:
        try:
            st.session_state.cho_nhap_tay = api.cau_hinh()["cho_nhap_tay"]
        except api.LoiApi:
            return False          # API chưa chạy: vẫn hiện màn đăng nhập, bấm vào sẽ báo lỗi kết nối
    return st.session_state.cho_nhap_tay


def so(x, chu_so=3):
    return f"{x:.{chu_so}f}".replace(".", ",")


def mo_hinh_danh_gia(d, tieu_de="Mô hình đánh giá"):
    """Khung gập: phương pháp, điểm nguy cơ so với ngưỡng và đóng góp SHAP của từng yếu tố,
    cho thấy kết quả do mô hình học máy tính chứ không phải một điều kiện của quy chế."""
    if not d.get("dong_gop") or d.get("diem_nguy_co") is None:
        return
    with st.expander(tieu_de):
        chi_tiet_mo_hinh(d)


def chi_tiet_mo_hinh(d):
    st.markdown(
        f"**{d['phuong_phap']}** cho điểm nguy cơ **{so(d['diem_nguy_co'])}**, "
        f"ngưỡng báo động **{so(d['nguong'])}** (nguy cơ trung bình từ {so(d['nguong'] / 2)}).")
    st.dataframe(pd.DataFrame({
        "Yếu tố": [x["ten"] for x in d["dong_gop"]],
        "Giá trị": [x["gia_tri"] for x in d["dong_gop"]],
        "Đóng góp (SHAP)": [("+" if x["shap"] > 0 else "−") + so(abs(x["shap"])) for x in d["dong_gop"]],
        "Tác động": ["làm tăng nguy cơ" if x["shap"] > 0 else "làm giảm nguy cơ" for x in d["dong_gop"]],
    }), hide_index=True, width="stretch")
    b.note("Mỗi yếu tố đẩy điểm nguy cơ lên (+) hoặc xuống (−); mô hình cộng các đóng góp này "
           "lại rồi đổi thành điểm nguy cơ để so với ngưỡng. Đóng góp tính bằng SHAP trên chính mô hình đã "
           "huấn luyện, không phải điều kiện cố định của quy chế.")
