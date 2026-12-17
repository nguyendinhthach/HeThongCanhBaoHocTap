"""Giao diện sinh viên của Lighthouse — hệ thống cảnh báo sớm nguy cơ học tập
(SPEC §12): đăng nhập, cập nhật kết quả học tập, xem dự đoán, quản lý email nhắc.

Khung trang (thanh tiêu đề, sidebar có logo DLU, nút điều hướng, màn đăng
nhập) dùng lại ui/styles.py, ui/blocks.py theo mockup; chỉ nội dung từng trang
là mới. Dữ liệu chỉ đi qua API (giao_dien/khach_api.py), không đọc CSDL hay mô
hình trực tiếp.

Chạy (API phải chạy trước):
    python -m uvicorn api.main:app --port 8000
    streamlit run giao_dien/app.py
"""

import base64
import os
import sys

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import khach_api as api
from ui import blocks as b
from ui import styles
from ui import tokens as t

TEN_UNG_DUNG = "Lighthouse"
KHAU_HIEU = "Cảnh báo sớm nguy cơ học tập"
CHAN_TRANG = f"{TEN_UNG_DUNG} · {KHAU_HIEU} · Đồ án chuyên ngành — Trường Đại học Đà Lạt"

# Logo Lighthouse (giao_dien/assets/): ngang nền tối cho thanh tiêu đề, ngang nền
# sáng cho màn đăng nhập, icon cho tab trình duyệt
# Tông màu Lighthouse (theo logo), đè lên màu xanh dương của bộ UI cũ
MAU_DEM, MAU_DEN = "#12263f", "#ffd166"          # xanh đêm, vàng đèn
MAU_DEM_HOVER, MAU_KEM, MAU_KEM_DAM = "#1f3a5c", "#f6f3ec", "#ebe4d4"
THU_MUC_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
ICON = os.path.join(THU_MUC_ASSETS, "icon.svg")


def anh_svg(ten_file, cao, mo_ta=TEN_UNG_DUNG):
    """Thẻ <img> nhúng thẳng file SVG (data URI) để đặt được vào khối HTML."""
    with open(os.path.join(THU_MUC_ASSETS, ten_file), "rb") as f:
        du_lieu = base64.b64encode(f.read()).decode()
    return f'<img src="data:image/svg+xml;base64,{du_lieu}" alt="{mo_ta}" style="height:{cao}px;display:block">'


def thanh_tieu_de():
    """Thanh xanh trên cùng của bộ UI cũ, chữ thay bằng logo Lighthouse."""
    st.markdown(f'<div class="mk-header" style="padding:6px 28px;background:{MAU_DEM};'
                f'border-bottom:3px solid {MAU_DEN}">'
                f'{anh_svg("logo_ngang_toi.svg", 46, f"{TEN_UNG_DUNG} · {KHAU_HIEU}")}</div>',
                unsafe_allow_html=True)

# Khoá nút điều hướng = tên icon trong ui/styles.py
TRANG = {"risk": "Kết quả của tôi", "add": "Cập nhật kết quả học tập", "account": "Tài khoản và email",
         "info": f"Cách {TEN_UNG_DUNG} dự đoán"}
CHUA_KHAI = "Chưa cung cấp"
COT_HOC_KY = {"tc_dat_hk": "TC đạt", "dtb_hk": "ĐTB học kỳ", "tctl": "TC tích luỹ",
              "tc_dang_ky": "TC đăng ký", "dtb_tl": "ĐTB tích luỹ", "drl": "ĐRL"}
TEN_MUC = {"cao": "Nguy cơ cao", "trung_binh": "Nguy cơ trung bình", "thap": "Nguy cơ thấp",
           "chua_du_doan": "Chưa dự đoán"}
TEN_LOAI_EMAIL = {"canh_bao": "Cảnh báo nguy cơ", "nhac_giua_ky": "Nhắc điểm giữa kỳ",
                  "nhac_cuoi_ky": "Nhắc kết quả học kỳ", "hen_nhac": "Nhắc theo hẹn",
                  "mo_hinh_moi": "Cập nhật mô hình"}
TEN_TRANG_THAI = {"cho_gui": "Đang chờ gửi", "da_gui": "Đã gửi", "loi": "Gửi lỗi"}

# Tab Đăng nhập / Đăng ký gạch chân và link "Đăng ký" cạnh nút, như ui/screens/auth.py
_CSS_AUTH = f"""
<style>
  .st-key-auth_col {{ max-width: {t.AUTH_W}px; }}
  .st-key-auth_tabs {{ border-bottom: 1px solid {t.BORDER}; gap: 24px !important; margin-bottom: 22px; }}
  .st-key-tab_login button, .st-key-tab_register button {{
    border: none !important; border-radius: 0 !important; padding: 10px 2px !important;
    font-size: 16px !important; font-weight: 400 !important; color: {t.MUTED} !important;
    white-space: nowrap !important; }}
  .st-key-{{active}} button {{
    color: {MAU_DEM} !important; font-weight: 600 !important;
    box-shadow: inset 0 -3px 0 0 {MAU_DEN} !important; }}
  .st-key-link_register button, .st-key-link_login button {{
    border: none !important; padding: 0 !important; font-size: 14px !important;
    font-weight: 600 !important; color: {MAU_DEM} !important; white-space: nowrap !important; }}
  .st-key-link_register button:hover, .st-key-link_login button:hover {{ text-decoration: underline !important; }}
</style>
"""


_CSS_TONG_MAU = f"""
<style>
  .stButton button[kind="primary"] {{ background: {MAU_DEM} !important; border-color: {MAU_DEM} !important; }}
  .stButton button[kind="primary"]:hover {{ background: {MAU_DEM_HOVER} !important; border-color: {MAU_DEM_HOVER} !important; }}
  .stButton button[kind="secondary"]:hover {{ border-color: {MAU_DEM} !important; color: {MAU_DEM} !important; }}
  [data-testid="stSidebar"] {{ background: {MAU_KEM} !important; border-right: 1px solid {MAU_KEM_DAM} !important; }}
  [data-testid="stSidebar"] [class*="st-key-nav_"] .stButton button:hover {{ background: {MAU_KEM_DAM} !important; }}
  .st-key-btn_logout button p {{ color: {MAU_DEM} !important; font-weight: 600 !important; }}
</style>
"""


def css_muc_dang_chon(khoa):
    """Mục điều hướng đang chọn: nền trắng, vạch vàng đèn bên trái, chữ và icon xanh đêm."""
    chon = f'[data-testid="stSidebar"] [class*="st-key-nav_"].st-key-nav_{khoa} .stButton button'
    return (f"<style>{chon} {{ background: #fff !important; box-shadow: inset 3px 0 0 0 {MAU_DEN} !important; }}"
            f"{chon} p {{ color: {MAU_DEM} !important; font-weight: 600 !important; }}"
            f"{chon}::before {{ background-image: {styles._icon(khoa, MAU_DEM)}; }}</style>")


# --- Tiện ích ---------------------------------------------------------------------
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


# --- Đăng nhập / đăng ký --------------------------------------------------------------
def vao_he_thong(email, mat_khau, dang_ky_truoc=None):
    """Đăng ký (nếu có họ tên) rồi đăng nhập. Lỗi chỉ hiện ở form, không dừng cả trang."""
    try:
        if dang_ky_truoc is not None:
            api.dang_ky(email, mat_khau, dang_ky_truoc)
        token = api.dang_nhap(email, mat_khau)
        ho_so = api.toi(token)
    except api.LoiApi as loi:
        hien_loi(loi)
        return
    st.session_state.update(token=token, ho_so=ho_so, trang="risk")
    st.rerun()


def chuyen_tab(che_do):
    st.session_state.auth_mode = che_do
    st.rerun()


def man_dang_nhap():
    styles.hide_sidebar()
    nhap_tay = cho_nhap_tay()
    la_dang_nhap = not nhap_tay or st.session_state.get("auth_mode", "login") == "login"
    with st.container(key="auth_wrap"):
        with st.container(key="auth_col"):
            st.markdown(anh_svg("logo_ngang_sang.svg", 72), unsafe_allow_html=True)
            b.spacer(18)
            st.markdown(
                f'<div class="mk-h1-auth">Chào mừng đến với {TEN_UNG_DUNG}</div>'
                f'<div style="font-size:16px;color:{t.MUTED};margin-top:6px">{KHAU_HIEU} cho sinh viên '
                "Trường Đại học Đà Lạt: dự đoán nguy cơ bị cảnh báo học tập và trượt môn từ kết quả "
                "các học kỳ trước.</div>", unsafe_allow_html=True)
            b.spacer(22)
            with st.container(key="auth_card"):
                st.markdown(_CSS_AUTH.replace("{active}", "tab_login" if la_dang_nhap else "tab_register"),
                            unsafe_allow_html=True)
                if nhap_tay:
                    with st.container(horizontal=True, key="auth_tabs"):
                        if st.button("Đăng nhập", key="tab_login", type="tertiary"):
                            chuyen_tab("login")
                        if st.button("Đăng ký", key="tab_register", type="tertiary"):
                            chuyen_tab("register")
                hien_thong_bao()
                if not nhap_tay:
                    form_dang_nhap_mssv()
                elif la_dang_nhap:
                    form_dang_nhap()
                else:
                    form_dang_ky()
    b.footer(CHAN_TRANG)


def form_dang_nhap_mssv():
    with st.form("dang_nhap", border=False):           # trong form thì nhấn Enter cũng đăng nhập
        mssv = st.text_input("Mã số sinh viên", key="dn_mssv", placeholder="2246A054")
        mat_khau = st.text_input("Mật khẩu", type="password", key="dn_mat_khau")
        bam = st.form_submit_button("Đăng nhập", type="primary")
    b.note("Bản thử nghiệm: dùng mật khẩu được cấp, không nhập mật khẩu cổng thông tin của trường.")
    if bam:
        if not mssv.strip() or not mat_khau:
            st.error("Nhập đủ mã số sinh viên và mật khẩu.")
        else:
            vao_he_thong(mssv.strip(), mat_khau)


def form_dang_nhap():
    email = st.text_input("Email", key="dn_email", placeholder="ban@dlu.edu.vn")
    mat_khau = st.text_input("Mật khẩu", type="password", key="dn_mat_khau")
    b.spacer(4)
    bam = False
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        bam = st.button("Đăng nhập", type="primary", key="cta_login")
        st.markdown(f'<span style="font-size:14px;color:{t.MUTED};white-space:nowrap">'
                    "Chưa có tài khoản?</span>", unsafe_allow_html=True)
        if st.button("Đăng ký", key="link_register", type="tertiary"):
            chuyen_tab("register")
    if bam:
        if not email.strip() or not mat_khau:
            st.error("Nhập đủ email và mật khẩu.")
        else:
            vao_he_thong(email.strip(), mat_khau)


def form_dang_ky():
    ho_ten = st.text_input("Họ và tên", key="dk_ho_ten")
    email = st.text_input("Email (nhận cảnh báo và lời nhắc)", key="dk_email", placeholder="ban@dlu.edu.vn")
    mat_khau = st.text_input("Mật khẩu (ít nhất 8 ký tự)", type="password", key="dk_mat_khau")
    nhap_lai = st.text_input("Nhập lại mật khẩu", type="password", key="dk_nhap_lai")
    b.note("Không dùng mật khẩu cổng thông tin của trường. Hệ thống không cần và không lưu nó.")
    b.spacer(10)
    bam = False
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        bam = st.button("Tạo tài khoản", type="primary", key="cta_register")
        st.markdown(f'<span style="font-size:14px;color:{t.MUTED};white-space:nowrap">'
                    "Đã có tài khoản?</span>", unsafe_allow_html=True)
        if st.button("Đăng nhập", key="link_login", type="tertiary"):
            chuyen_tab("login")
    if bam:
        if mat_khau != nhap_lai:
            st.error("Hai lần nhập mật khẩu không khớp.")
        else:
            vao_he_thong(email.strip(), mat_khau, dang_ky_truoc=ho_ten)


# --- Khung sau khi đăng nhập --------------------------------------------------------
def sidebar():
    with st.sidebar:
        b.sidebar_brand("TRƯỜNG ĐẠI HỌC ĐÀ LẠT", "Dalat University")
        b.spacer(28)
        st.markdown(css_muc_dang_chon(st.session_state.trang), unsafe_allow_html=True)
        st.markdown('<div class="mk-side-label">Chức năng</div>', unsafe_allow_html=True)
        with st.container(key="nav_group"):
            for khoa, nhan in TRANG.items():
                if khoa == "add" and not cho_nhap_tay():
                    continue
                if st.button(nhan, key=f"nav_{khoa}", width="stretch"):
                    di_toi(khoa)

        ho_so = st.session_state.ho_so
        ten = (ho_so.get("ho_ten") or "").strip() or "Sinh viên"
        chu_cai = "SV" if ho_so.get("mssv") else "".join(w[0] for w in ten.split()[-2:]).upper()
        st.markdown(
            f'<div style="margin-top:28px;padding-top:20px;border-top:1px solid {t.BORDER_SOFT};'
            f'display:flex;align-items:center;gap:10px">'
            f'<div style="width:36px;height:36px;border-radius:50%;background:#dbe6f3;'
            f'color:{t.PRIMARY_DARK};font-size:14px;font-weight:700;display:flex;align-items:center;'
            f'justify-content:center;flex:0 0 36px">{chu_cai}</div>'
            f'<div style="min-width:0"><div style="font-size:14px;font-weight:600">{ten}</div>'
            f'<div style="font-size:12px;color:{t.MUTED};overflow:hidden;text-overflow:ellipsis">'
            f'{ho_so.get("email", "")}</div></div></div>', unsafe_allow_html=True)
        if st.button("Đăng xuất", key="btn_logout", type="tertiary"):
            dang_xuat()
            st.rerun()


# --- Cập nhật kết quả học tập -------------------------------------------------------
def trang_cap_nhat():
    if st.session_state.get("xem") is None:
        buoc_du_lieu()
    else:
        buoc_kiem_tra()


def ten_ky_tiep(dong):
    """Tên học kỳ chính sau dòng học kỳ `dong` (kỳ của các môn đang học)."""
    if pd.isna(dong.get("ky_trong_nam")) or pd.isna(dong.get("nam_bat_dau")):
        return "học kỳ đang học"
    nam, ky = int(dong["nam_bat_dau"]), int(dong["ky_trong_nam"])
    nam, ky = (nam, 2) if ky == 1 else (nam + 1, 1)
    return f"HK{ky} {nam}–{nam + 1}"


def nap_lan_truoc():
    """Đưa lần cập nhật gần nhất vào bước Kiểm tra ở chế độ cập nhật nhanh: học kỳ giữ
    nguyên, chỉ sửa điểm giữa kỳ / tỉ trọng / vắng của môn đang học. Lưu thành bản mới."""
    moi = goi(api.du_lieu_moi_nhat, st.session_state.token)
    if not moi:
        return False
    hoc_ky = [{**d, "ten": ten_ky(d)} for d in moi["bang_hoc_ky"]]
    lua_chon, cuoi = lua_chon_api(), moi["bang_hoc_ky"][-1]
    st.session_state.xem = {
        "nhanh": True, "nguon": moi["nguon"], "thoi_diem": moi["thoi_diem"],
        "thong_tin": moi["thong_tin"], "hoc_ky": hoc_ky, "mon": moi["bang_mon"],
        "ky_mon": ten_ky_tiep(cuoi), "canh_bao_du_lieu": [], "hop_le": True, "loi": []}
    st.session_state.vang_chon = cuoi.get("muc_vang") if cuoi.get("muc_vang") in lua_chon["muc_vang"][:4] else CHUA_KHAI
    st.session_state.hoc_phi_chon = cuoi.get("hoc_phi") if cuoi.get("hoc_phi") in lua_chon["hoc_phi"][:4] else CHUA_KHAI
    return True


def huong_dan_co_anh(mo_san):
    """Ảnh chụp trang Xem điểm (giao_dien/assets/huong_dan/), khoanh đỏ chỗ cần chọn / bấm."""
    thu_muc = os.path.join(THU_MUC_ASSETS, "huong_dan")
    with st.expander("Hướng dẫn có ảnh: lấy dữ liệu từ trang Xem điểm", expanded=mo_san):
        st.markdown("**Bước 1.** Đăng nhập **online.dlu.edu.vn**, ở thanh bên trái chọn **Chức năng tra cứu → "
                    "Xem điểm**.")
        st.image(os.path.join(thu_muc, "buoc1_sidebar.png"), width=260)
        st.markdown("**Bước 2.** Ở trang **Kết quả học tập**, để **Năm học** và **Học kỳ** là **Tất cả**, chọn "
                    "**Xem điểm sinh viên**.")
        st.image(os.path.join(thu_muc, "buoc2_xem_diem.png"), width="stretch")
        st.markdown("**Bước 3.** Ở **học kỳ đang học**, bấm **mũi tên** cuối dòng từng môn để mở chi tiết "
                    "(các học kỳ trước không cần mở).")
        st.image(os.path.join(thu_muc, "buoc3_mui_ten.png"), width="stretch")
        st.markdown("Mở đúng thì hiện bảng **Chi tiết học phần** có dòng **Điểm Thi giữa học phần**. Môn "
                    "chưa có điểm giữa kỳ thì dòng này để trống, không sao.")
        st.image(os.path.join(thu_muc, "buoc3_chi_tiet.png"), width="stretch")
        st.markdown("**Bước 4.** Nhấn **Ctrl+A** rồi **Ctrl+C** để sao chép cả trang.\n\n"
                    "**Bước 5.** Nhấp vào ô văn bản bên dưới, nhấn **Ctrl+V**, rồi bấm **Đọc dữ liệu**.")


def buoc_du_lieu():
    b.page_title("Cập nhật kết quả học tập", "Bước 1/2 · Lấy dữ liệu từ trang Xem điểm của cổng thông tin")
    b.spacer(20)
    moi = goi(api.du_lieu_moi_nhat, st.session_state.token)
    if moi:
        with st.container(border=True):
            b.section_title("Chỉ cần thêm điểm giữa kỳ?")
            b.note(f"Dùng lại số liệu đã lưu lúc {ngay_gio(moi['thoi_diem'])}, chỉ nhập thêm điểm giữa kỳ, "
                   "tỉ trọng hoặc mức vắng của môn vừa có, không phải sao chép lại trang Xem điểm. Khi có "
                   "điểm cả học kỳ thì hãy lấy lại dữ liệu từ trang Xem điểm ở bên dưới.")
            if st.button("Cập nhật nhanh từ lần trước", type="primary", key="btn_nhanh"):
                nap_lan_truoc()
                st.rerun()
        b.spacer(16)
    huong_dan_co_anh(mo_san=not moi)
    b.spacer(16)
    trai, phai = st.columns([1, 2], gap="large")
    with trai:
        b.section_title("Cách lấy dữ liệu")
        st.markdown(
            "1. Đăng nhập **online.dlu.edu.vn**, chọn **Chức năng tra cứu → Xem điểm**.\n"
            "2. Để Năm học và Học kỳ là **Tất cả**, chọn **Xem điểm sinh viên**.\n"
            "3. Muốn dự đoán từng môn: bấm **mũi tên** ở cuối dòng từng môn **của học kỳ "
            "đang học** để mở Chi tiết (có điểm giữa kỳ). Các học kỳ trước không cần mở.\n"
            "4. Nhấn **Ctrl+A** rồi **Ctrl+C**.\n"
            "5. Nhấp vào ô bên cạnh, nhấn **Ctrl+V**, rồi bấm **Đọc dữ liệu**.")
        b.note("Hệ thống không đọc họ tên, mã sinh viên và không lưu văn bản này; chỉ lưu các số liệu "
               "bạn xác nhận ở bước 2.")
    with phai:
        van_ban = st.text_area("Văn bản trang Xem điểm", height=340,
                               placeholder="Nhấn Ctrl+V để đưa toàn bộ trang vào đây")
        if st.button("Đọc dữ liệu", type="primary"):
            if not van_ban.strip():
                st.error("Ô văn bản đang trống.")
            else:
                st.session_state.xem = goi(api.doc_du_lieu, st.session_state.token, van_ban)
                st.session_state.vang_chon = st.session_state.hoc_phi_chon = CHUA_KHAI
                st.rerun()


def lua_chon_api():
    if "lua_chon" not in st.session_state:
        st.session_state.lua_chon = goi(api.lua_chon)
    return st.session_state.lua_chon


def buoc_kiem_tra():
    xem, lua_chon = st.session_state.xem, lua_chon_api()
    nhanh = xem.get("nhanh", False)
    hk = pd.DataFrame(xem["hoc_ky"])
    if nhanh:
        b.page_title("Cập nhật nhanh điểm giữa kỳ",
                     f"Dùng lại số liệu đã lưu lúc {ngay_gio(xem['thoi_diem'])} · Nhập thêm điểm giữa kỳ, "
                     "tỉ trọng hoặc mức vắng rồi lưu")
        b.spacer(20)
        with st.expander(f"Các học kỳ đã có điểm ({len(hk)} kỳ, giữ nguyên từ lần trước)"):
            st.dataframe(hk[["ten", *COT_HOC_KY]].rename(columns={"ten": "Học kỳ", **COT_HOC_KY}),
                         hide_index=True, width="stretch")
    else:
        b.page_title("Kiểm tra dữ liệu đã đọc",
                     "Bước 2/2 · Đối chiếu với trang Xem điểm, số nào sai thì bấm vào ô để sửa")
        b.spacer(20)
        cot1, cot2, cot3 = st.columns(3)
        cot1.metric("Học kỳ đã có điểm", len(xem["hoc_ky"]))
        cot2.metric("Môn đang học", len(xem["mon"]))
        cot3.metric("Ngành", xem["thong_tin"].get("nganh") or "Chưa rõ")
        if xem["canh_bao_du_lieu"]:
            st.warning("Cần kiểm tra lại:\n\n" + "\n".join(f"- {c}" for c in xem["canh_bao_du_lieu"]))
        if not xem["hop_le"]:
            st.error("Dữ liệu chưa hợp lệ:\n\n" + "\n".join(f"- {l}" for l in xem["loi"]))

        b.spacer(12)
        b.section_title("Các học kỳ đã có điểm")
        sua_hk = st.data_editor(
            hk[["ten", *COT_HOC_KY]], hide_index=True, width="stretch", num_rows="fixed", disabled=["ten"],
            column_config={"ten": "Học kỳ",
                           **{c: st.column_config.NumberColumn(n, min_value=0.0) for c, n in COT_HOC_KY.items()}})
        hk[list(COT_HOC_KY)] = sua_hk[list(COT_HOC_KY)].to_numpy()

    vang, hoc_phi = [CHUA_KHAI, *lua_chon["muc_vang"][:4]], [CHUA_KHAI, *lua_chon["hoc_phi"][:4]]
    chon_vang = chon_hoc_phi = CHUA_KHAI
    if len(hk):
        b.spacer(12)
        b.section_title(f"Thông tin thêm về {hk['ten'].iloc[-1]}", "không bắt buộc")
        cot1, cot2 = st.columns(2)
        chon_vang = cot1.selectbox("Mức vắng học", vang, key="vang_chon")
        chon_hoc_phi = cot2.selectbox("Tình trạng học phí", hoc_phi, key="hoc_phi_chon")

    mon = pd.DataFrame(xem["mon"], columns=["stt_mon", "ten_mon", "so_tc", "diem_gk", "ti_trong_gk",
                                            "vang_lt", "vang_th"])
    if len(mon):
        b.spacer(12)
        b.section_title(f"Môn của {xem.get('ky_mon') or 'học kỳ đang học'}")
        b.note("Môn có điểm giữa kỳ và tỉ trọng (ví dụ 0,4 là 40%) mới dự đoán trượt được. "
               "Biết điểm giữa kỳ từ lớp mà trang chưa có thì nhập vào đây.")
        cot_sua = ["ten_mon", "so_tc", "diem_gk", "ti_trong_gk", "vang_lt", "vang_th"]
        sua_mon = st.data_editor(
            mon[cot_sua].astype({"vang_lt": "string", "vang_th": "string"}),
            hide_index=True, width="stretch", num_rows="fixed", disabled=["ten_mon", "so_tc"],
            column_config={
                "ten_mon": "Môn", "so_tc": "TC",
                "diem_gk": st.column_config.NumberColumn("Điểm giữa kỳ", min_value=0.0, max_value=10.0, step=0.1),
                "ti_trong_gk": st.column_config.NumberColumn("Tỉ trọng giữa kỳ", min_value=0.0, max_value=1.0,
                                                             step=0.05),
                "vang_lt": st.column_config.SelectboxColumn("Vắng lý thuyết", options=lua_chon["vang_lt"][:3]),
                "vang_th": st.column_config.SelectboxColumn("Vắng thực hành", options=lua_chon["vang_th"][:3]),
            })
        for cot in ["diem_gk", "ti_trong_gk"]:
            mon[cot] = pd.to_numeric(sua_mon[cot], errors="coerce").to_numpy()
        for cot in ["vang_lt", "vang_th"]:
            mon[cot] = sua_mon[cot].astype(object).where(sua_mon[cot].notna(), None).to_numpy()
    elif nhanh:
        st.info("Lần cập nhật trước không có môn đang học nào. Hãy lấy lại dữ liệu từ trang Xem điểm "
                "(bấm Huỷ rồi làm theo bước 1).")

    b.spacer(16)
    nut1, nut2, _ = st.columns([2, 1, 3])
    if nut1.button("Lưu và xem dự đoán", type="primary", width="stretch"):
        token = st.session_state.token
        goi(api.luu_du_lieu, token, xem["thong_tin"], ve_json(hk.drop(columns=["ten"])), ve_json(mon),
            None if chon_vang == CHUA_KHAI else chon_vang,
            None if chon_hoc_phi == CHUA_KHAI else chon_hoc_phi, nguon=xem.get("nguon", "cong_thong_tin"))
        ket_qua = goi(api.du_doan, token)
        st.session_state.xem = None
        st.session_state.thong_bao = (
            "success", "Đã lưu và dự đoán." + (" Hệ thống sẽ gửi email cảnh báo cho bạn."
                                               if ket_qua.get("email_canh_bao") else ""))
        di_toi("risk")
    if nut2.button("Huỷ" if nhanh else "Đọc lại", width="stretch"):
        st.session_state.xem = None
        st.rerun()


# --- Kết quả -------------------------------------------------------------------------
def the_nguy_co(tieu_de, d):
    b.section_title(tieu_de)
    muc, ghi_chu = d["muc_nguy_co"], d.get("ghi_chu")
    if ghi_chu and ghi_chu.startswith("Chưa thể"):
        st.info(f"**Chưa thể xảy ra ở kỳ này.** {ghi_chu.removeprefix('Chưa thể xảy ra ở kỳ này: ')}")
        return
    if muc == "cao":
        st.error("**Nguy cơ cao**")
    elif muc == "trung_binh":
        st.warning("**Nguy cơ trung bình**: chưa đến ngưỡng báo động nhưng nên để ý.")
    else:
        st.success("**Nguy cơ thấp**")
    if muc != "thap" and d["ly_do"]:
        st.markdown("**Lý do chính**\n\n" + "\n".join(f"- {l}" for l in d["ly_do"]))
    if ghi_chu:
        b.note(ghi_chu)
    mo_hinh_danh_gia(d)


def so(x, chu_so=3):
    return f"{x:.{chu_so}f}".replace(".", ",")


def mo_hinh_danh_gia(d, tieu_de="Mô hình đánh giá"):
    """Khung gập: phương pháp, điểm nguy cơ so với ngưỡng và đóng góp SHAP của từng yếu tố,
    cho thấy kết quả do mô hình học máy tính chứ không phải một điều kiện của quy chế."""
    if not d.get("dong_gop") or d.get("diem_nguy_co") is None:
        return
    with st.expander(tieu_de):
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
               "lại thành điểm nguy cơ rồi so với ngưỡng. Đóng góp tính bằng SHAP trên chính mô hình đã "
               "huấn luyện, không phải điều kiện cố định của quy chế.")


def bieu_do_xu_huong(bang_hoc_ky):
    hk = pd.DataFrame(bang_hoc_ky)
    hk["ky"] = [ten_ky(d) for d in bang_hoc_ky]
    du_lieu = hk.melt(id_vars="ky", value_vars=["dtb_hk", "dtb_tl"], var_name="loai", value_name="dtb")
    du_lieu["loai"] = du_lieu["loai"].map({"dtb_hk": "ĐTB học kỳ", "dtb_tl": "ĐTB tích luỹ"})
    bieu_do = alt.Chart(du_lieu).mark_line(point=alt.OverlayMarkDef(size=64), strokeWidth=2).encode(
        x=alt.X("ky:N", sort=list(hk["ky"]), title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("dtb:Q", scale=alt.Scale(domain=[0, 4]), title="Điểm trung bình (thang 4)"),
        color=alt.Color("loai:N", title=None, scale=alt.Scale(
            domain=["ĐTB học kỳ", "ĐTB tích luỹ"], range=["#2a78d6", "#eb6834"]),
            legend=alt.Legend(orient="top")),
        tooltip=[alt.Tooltip("ky:N", title="Học kỳ"), alt.Tooltip("loai:N", title="Loại"),
                 alt.Tooltip("dtb:Q", title="Điểm", format=".2f")])
    st.altair_chart(bieu_do, width="stretch")


def trang_ket_qua():
    token = st.session_state.token
    kq = goi(api.ket_qua_moi_nhat, token)
    if not kq:
        b.page_title("Kết quả của tôi", "Chưa có kết quả dự đoán nào")
        b.spacer(16)
        hien_thong_bao()
        if not cho_nhap_tay():
            st.info("Học kỳ vừa rồi bạn không có điểm nên hệ thống chưa dự đoán được. Kết quả sẽ có "
                    "sau khi trường cập nhật điểm của học kỳ bạn học tiếp.")
            return
        st.info("Bạn chưa có kết quả dự đoán nào. Hãy cập nhật kết quả học tập để hệ thống dự đoán.")
        if st.button("Cập nhật kết quả học tập", type="primary"):
            di_toi("add")
        return

    cb = kq["canh_bao"]
    b.page_title(f"Dự đoán cho {cb['cho_ten']}",
                 f"Cập nhật lúc {ngay_gio(kq['thoi_diem'])} · Kết quả chỉ để tham khảo, không thay thế "
                 "quyết định học vụ của trường")
    b.spacer(16)
    hien_thong_bao()
    trai, phai = st.columns(2, gap="large")
    with trai:
        the_nguy_co("Bị cảnh báo học tập", cb)
    with phai:
        the_nguy_co("Bị buộc thôi học do cảnh báo", kq["thoi_hoc"])

    b.spacer()
    b.section_title("Trượt từng môn")
    if not kq["truot_mon"]:
        st.write("Không có môn đang học nào để dự đoán.")
    else:
        st.dataframe(pd.DataFrame({
            "Môn": [m["ten_mon"] for m in kq["truot_mon"]],
            "TC": [m["so_tc"] for m in kq["truot_mon"]],
            "Kết quả": [m.get("ghi_chu") if m["muc_nguy_co"] == "chua_du_doan" and m.get("ghi_chu")
                        else TEN_MUC[m["muc_nguy_co"]] for m in kq["truot_mon"]],
            "Lý do chính": ["; ".join(m["ly_do"]) if m["muc_nguy_co"] != "thap" else ""
                            for m in kq["truot_mon"]],
        }), hide_index=True, width="stretch")
        # Gợi ý thường dài: hiện thành danh sách dưới bảng thay vì một cột bị cắt chữ
        for m in kq["truot_mon"]:
            mo_hinh_danh_gia(m, f"Mô hình đánh giá: {m['ten_mon']}")
        co_goi_y = [m for m in kq["truot_mon"] if m["goi_y"]]
        if co_goi_y:
            st.markdown("**Gợi ý cho từng môn**\n\n" + "\n".join(
                f"- **{m['ten_mon']}** ({TEN_MUC[m['muc_nguy_co']].lower()}): {' '.join(m['goi_y'])}"
                for m in co_goi_y))
        chua = cho_nhap_tay() and sum(m["muc_nguy_co"] == "chua_du_doan" for m in kq["truot_mon"])
        if chua:
            b.note(f"{chua} môn chưa có điểm giữa kỳ nên chưa dự đoán được. Có điểm rồi thì nhập thêm, "
                   "không cần sao chép lại trang Xem điểm.")
            if st.button("Nhập thêm điểm giữa kỳ", key="btn_nhap_gk"):
                if nap_lan_truoc():
                    di_toi("add")

    b.spacer()
    b.section_title("Gợi ý cải thiện")
    if cb["goi_y"]:
        st.markdown("\n".join(f"- {g}" for g in cb["goi_y"]))
    else:
        st.write("Chưa có điều gì cần lưu ý thêm cho học kỳ tới.")
    b.note("Gợi ý tính theo số liệu bạn đã cập nhật và quy chế QĐ 600; gợi ý cho từng môn nằm ngay dưới "
           "bảng Trượt từng môn.")

    du_lieu = goi(api.du_lieu_moi_nhat, token)
    if du_lieu and du_lieu["bang_hoc_ky"]:
        b.spacer()
        b.section_title("Xu hướng điểm trung bình")
        bieu_do_xu_huong(du_lieu["bang_hoc_ky"])

    lich_su = goi(api.lich_su_ket_qua, token)
    if len(lich_su) > 1:
        b.spacer()
        b.section_title("Các lần dự đoán trước")
        st.dataframe(pd.DataFrame({
            "Thời điểm": [ngay_gio(d["thoi_diem"]) for d in lich_su],
            "Dự đoán cho": [d["cho_ten"] for d in lich_su],
            "Cảnh báo học tập": [TEN_MUC[d["muc_nguy_co"]] for d in lich_su],
        }), hide_index=True, width="stretch")


# --- Tài khoản và email ----------------------------------------------------------------
def trang_tai_khoan():
    token = st.session_state.token
    ho_so = goi(api.toi, token)
    b.page_title("Tài khoản và email", f"{ho_so['ho_ten']} · {ho_so['email']}")
    b.spacer(16)
    hien_thong_bao()

    bat = st.toggle("Nhận email cảnh báo và lời nhắc cập nhật", value=ho_so["nhan_email"])
    if bat != ho_so["nhan_email"]:
        goi(api.dat_nhan_email, token, bat)
        st.session_state.thong_bao = ("success", "Đã bật nhận email." if bat else "Đã tắt nhận email.")
        st.rerun()
    if cho_nhap_tay():
        b.note("Hệ thống gửi email khi bạn có nguy cơ cao, và nhắc cập nhật vài lần mỗi học kỳ nếu bạn chưa "
               "nhập đủ điểm.")
        hen_nhac(token, ho_so)
    else:
        b.note("Hệ thống gửi email khi kết quả của bạn chuyển sang nguy cơ cao.")

    b.spacer()
    b.section_title("Email của bạn")
    emails = goi(api.lich_su_email, token)
    if not emails:
        st.write("Chưa có email nào.")
    else:
        st.dataframe(pd.DataFrame({
            "Loại": [TEN_LOAI_EMAIL.get(e["loai"], e["loai"]) for e in emails],
            "Tiêu đề": [e["tieu_de"] for e in emails],
            "Trạng thái": [TEN_TRANG_THAI.get(e["trang_thai"], e["trang_thai"]) for e in emails],
            "Tạo lúc": [ngay_gio(e["thoi_diem_tao"]) for e in emails],
            "Gửi lúc": [ngay_gio(e["thoi_diem_gui"]) for e in emails],
        }), hide_index=True, width="stretch")

    b.spacer()
    if ho_so.get("mssv"):            # tài khoản do trường cấp: không tự xoá được
        doi_mat_khau(token)
        return
    trai, phai = st.columns(2, gap="large")
    with trai:
        doi_mat_khau(token)
    with phai:
        xoa_tai_khoan(token)


def hen_nhac(token, ho_so):
    b.spacer()
    b.section_title("Nhắc tôi cập nhật sau")
    if not ho_so["nhan_email"]:
        st.write("Bật nhận email để dùng chức năng này.")
    else:
        cot1, cot2, _ = st.columns([1, 1, 3])
        for cot, so_ngay in [(cot1, 7), (cot2, 14)]:
            if cot.button(f"Sau {so_ngay} ngày", width="stretch"):
                goi(api.hen_nhac, token, so_ngay)
                st.session_state.thong_bao = ("success", f"Đã hẹn: hệ thống sẽ nhắc bạn sau {so_ngay} ngày.")
                st.rerun()


def doi_mat_khau(token):
    b.section_title("Đổi mật khẩu")
    with st.form("doi_mat_khau", clear_on_submit=True):
        cu = st.text_input("Mật khẩu hiện tại", type="password")
        moi = st.text_input("Mật khẩu mới (ít nhất 8 ký tự)", type="password")
        nhap_lai = st.text_input("Nhập lại mật khẩu mới", type="password")
        if st.form_submit_button("Đổi mật khẩu", type="primary"):
            if moi != nhap_lai:
                st.error("Hai lần nhập mật khẩu mới không khớp.")
            else:
                try:
                    api.doi_mat_khau(token, cu, moi)
                except api.LoiApi as loi:
                    hien_loi(loi)
                else:
                    st.session_state.thong_bao = ("success", "Đã đổi mật khẩu. Lần đăng nhập sau dùng mật khẩu mới.")
                    st.rerun()


def xoa_tai_khoan(token):
    b.section_title("Xoá tài khoản")
    st.markdown(f'<style>.st-key-vung_xoa {{ border:1px solid #f3c9c9 !important; background:#fdf6f6; }}'
                f'.st-key-vung_xoa .stFormSubmitButton button {{ background:{t.DANGER} !important; '
                f'border-color:{t.DANGER} !important; color:#fff !important; }}</style>', unsafe_allow_html=True)
    with st.container(key="vung_xoa", border=True):
        b.note("Xoá vĩnh viễn tài khoản cùng mọi lần cập nhật kết quả học tập, kết quả dự đoán và email. "
               "Không khôi phục được.")
        with st.form("xoa_tai_khoan", clear_on_submit=True, border=False):
            mat_khau = st.text_input("Nhập mật khẩu để xác nhận", type="password")
            hieu = st.checkbox("Tôi hiểu dữ liệu sẽ bị xoá vĩnh viễn")
            if st.form_submit_button("Xoá tài khoản"):
                if not hieu:
                    st.error("Hãy đánh dấu ô xác nhận trước khi xoá.")
                else:
                    try:
                        api.xoa_tai_khoan(token, mat_khau)
                    except api.LoiApi as loi:
                        hien_loi(loi)
                    else:
                        dang_xuat()
                        st.session_state.thong_bao = ("success", "Đã xoá tài khoản và toàn bộ dữ liệu của bạn.")
                        st.rerun()


# --- Cách Lighthouse dự đoán ------------------------------------------------------------
def trang_gioi_thieu():
    mo_hinh = goi(api.suc_khoe).get("mo_hinh", {})
    ten_pp = {m: (v.get("phuong_phap") if isinstance(v, dict) else None) or "chưa có mô hình"
              for m, v in {"canh_bao": mo_hinh.get("canh_bao"), "truot_mon": mo_hinh.get("truot_mon")}.items()}
    b.page_title(f"Cách {TEN_UNG_DUNG} dự đoán",
                 "Dữ liệu nào được dùng, mô hình học từ đâu, và đọc kết quả thế nào")
    b.spacer(20)

    b.section_title(f"{TEN_UNG_DUNG} dự đoán gì")
    st.markdown(
        "Từ kết quả học tập của bạn đến học kỳ gần nhất, hệ thống ước lượng nguy cơ ở **học kỳ đang học**:\n"
        "- **Bị cảnh báo học tập** khi học kỳ kết thúc (QĐ 600/QĐ-ĐHĐL, Điều 18.1).\n"
        "- **Bị buộc thôi học do cảnh báo**: chỉ có thể xảy ra khi đã bị cảnh báo 2 kỳ liên tiếp trước đó "
        "(Điều 18.2a); nếu chưa thì hệ thống ghi rõ là chưa thể xảy ra.\n"
        "- **Trượt từng môn** đang học, khi môn đó đã có điểm giữa kỳ và tỉ trọng.\n\n"
        "Điểm khác với tự tra quy chế: quy chế chỉ xét được khi đã có điểm cả kỳ, còn hệ thống dự đoán "
        "**ngay trong học kỳ**, khi vẫn còn thời gian để cải thiện.")

    b.spacer()
    b.section_title("Dữ liệu được dùng")
    st.markdown(
        "- Mỗi học kỳ đã có điểm: số tín chỉ đạt, ĐTB học kỳ, tín chỉ tích luỹ và đăng ký, ĐTB tích luỹ, "
        "điểm rèn luyện. Học kỳ hè được gộp vào học kỳ chính ngay trước (Điều 15.8).\n"
        "- Học kỳ gần nhất: mức vắng học, tình trạng học phí nếu bạn khai (không bắt buộc).\n"
        "- Môn đang học: số tín chỉ, điểm giữa kỳ và tỉ trọng, mức vắng lý thuyết / thực hành.")
    b.note("Không dùng họ tên, mã sinh viên, và không lưu văn bản trang Xem điểm; chỉ lưu các số liệu bạn "
           "xác nhận. Không hỏi và không lưu mật khẩu cổng thông tin của trường.")

    b.spacer()
    b.section_title("Mô hình học từ đâu")
    st.markdown(
        "- **Học có giám sát, phân loại nhị phân**: mô hình học từ các ví dụ đã biết kết quả (có bị cảnh "
        "báo / có trượt hay không), nhãn gán đúng theo QĐ 600.\n"
        "- **Dữ liệu huấn luyện mô phỏng**: khảo sát thật quá ít người và không có trường hợp bị cảnh báo, "
        "nên nhóm sinh dữ liệu sinh viên ảo theo đúng quy tắc tín chỉ và quy chế của trường.\n"
        "- **So sánh 5 phương pháp**: Decision Tree, Random Forest, SVM, XGBoost, LightGBM; đánh giá chéo "
        "theo từng sinh viên, chọn phương pháp có PR-AUC cao nhất (chỉ số hợp với dữ liệu ít ca nguy cơ).\n"
        f"- **Đang dùng**: cảnh báo học tập: **{ten_pp['canh_bao']}**; trượt môn: **{ten_pp['truot_mon']}**. "
        "Buộc thôi học suy ra từ mô hình cảnh báo.")

    b.spacer()
    b.section_title("Ba mức nguy cơ")
    cot1, cot2, cot3 = st.columns(3)
    cot1.error("**Cao**: điểm nguy cơ từ ngưỡng báo động trở lên. Hệ thống gửi email cảnh báo.")
    cot2.warning("**Trung bình**: từ một nửa ngưỡng trở lên. Chưa báo động nhưng nên để ý.")
    cot3.success("**Thấp**: dưới một nửa ngưỡng.")
    b.note("Ngưỡng báo động được chọn để ưu tiên không bỏ sót người có nguy cơ (chấp nhận báo nhầm nhiều "
           "hơn bỏ sót). Điểm nguy cơ chỉ dùng để so với ngưỡng, không phải xác suất phần trăm, nên giao diện "
           "chỉ hiện mức.")

    b.spacer()
    b.section_title("Lý do và gợi ý")
    st.markdown(
        "- **Lý do chính**: những số liệu đẩy nguy cơ của bạn lên nhiều nhất, tính bằng SHAP (giải thích "
        "từng dự đoán của mô hình). Chỉ hiện khi nguy cơ cao.\n"
        "- **Gợi ý cải thiện**: tính theo quy chế, không phải đoán: điểm thi cuối kỳ cần đạt để qua môn, "
        "ĐTB học kỳ tới cần đạt để không dưới ngưỡng cảnh báo, số tín chỉ còn nợ.")

    b.spacer()
    b.section_title("Email")
    st.markdown(
        "- **Cảnh báo**: khi kết quả chuyển sang nguy cơ cao (không gửi lại nếu vẫn cao như lần trước).\n"
        "- **Nhắc cập nhật**: mỗi học kỳ tối đa 3 lần nhắc nhập điểm giữa kỳ và 2 lần sau thi, cách nhau 15 "
        "ngày, chỉ khi bạn chưa nhập đủ; hoặc theo hẹn 7 / 14 ngày bạn đặt. Tắt được ở trang Tài khoản và email.")

    b.spacer()
    b.section_title("Giới hạn")
    st.markdown(
        "- Kết quả **chỉ để tham khảo**, không thay thế quyết định học vụ của trường.\n"
        "- Mô hình học trên dữ liệu mô phỏng nên có thể lệch so với thực tế; sẽ tốt hơn khi có dữ liệu thật.\n"
        "- Trang Xem điểm không ghi kỳ nào bị cảnh báo, nên lịch sử cảnh báo là hệ thống tự xét theo quy chế.\n"
        "- Môn chưa có điểm giữa kỳ thì chưa dự đoán trượt được.")


# --- Khung trang -------------------------------------------------------------------------
st.set_page_config(page_title=f"{TEN_UNG_DUNG} · {KHAU_HIEU}", page_icon=ICON, layout="wide",
                   initial_sidebar_state="expanded")
styles.inject()
st.markdown(_CSS_TONG_MAU, unsafe_allow_html=True)
thanh_tieu_de()

if not st.session_state.get("token"):
    man_dang_nhap()
else:
    st.session_state.setdefault("trang", "risk")
    sidebar()
    {"risk": trang_ket_qua, "add": trang_cap_nhat, "account": trang_tai_khoan,
     "info": trang_gioi_thieu}[st.session_state.trang]()
    b.footer(CHAN_TRANG)
