"""Các trang của luồng chính: dữ liệu do trường cập nhật, sinh viên đăng nhập là xem.

Tổng quan, Xem điểm, Diễn biến, Kế hoạch học tập, Cách dự đoán. Khung trang và
trang tài khoản ở app.py.
"""

import html

import altair as alt
import pandas as pd
import streamlit as st

import khach_api as api
from chung import (MAU_DEM, MAU_DEN, MAU_GIAM, MAU_KEM, MAU_KEM_DAM, MAU_TANG, TEN_MUC, TEN_UNG_DUNG,
                   chi_tiet_mo_hinh, di_toi, goi, hien_thong_bao, ngay_gio, so, ten_ky)
from ui import blocks as b
from ui import tokens as t

NGUONG_DTB_HK = 1.0             # QĐ 600, Điều 18.1: ĐTB học kỳ dưới mức này là bị cảnh báo
# Dự đoán trượt môn hay báo nhầm nên chỉ nói nhẹ, không gọi là "nguy cơ cao"
TEN_MUC_MON = {"cao": "Nên để ý", "trung_binh": "Theo dõi thêm", "thap": "Đang ổn", "chua_du_doan": "Chưa dự đoán"}
TEN_TRANG_THAI = {"dat": "Đạt", "chua_dat": "Chưa đạt", "da_hoc_lai": "Đã học lại đạt", "dang_hoc": "Đang học",
                  "du_kien": "Học kỳ tới", "chua_co_diem": "Chưa có điểm"}
MAU_NHAN = {"cao": "#fbe3d6", "trung_binh": "#fff1c9", "thap": "#e0efe4", "chua_dat": "#fbe3d6",
            "dat": "#e0efe4", "da_hoc_lai": "#e0efe4"}
CAU_MUC = {
    "cao": "Số liệu của bạn giống những sinh viên từng bị cảnh báo. Vẫn còn thời gian để thay đổi.",
    "trung_binh": "Chưa tới mức báo động, nhưng có vài điểm nên để ý.",
    "thap": "Kết quả đang ổn. Cứ giữ nhịp học như hiện tại."}

_HAI_DANG = (
    '<svg viewBox="0 0 300 270" role="img" aria-label="Ngọn hải đăng" style="width:100%;display:block">'
    '<path d="M150 72 0 20v112l150-40zM150 72 300 20v112L150 92z" fill="#ffd166" opacity=".26"/>'
    '<path d="M128 112h44l17 158h-78z" fill="#f6f3ec"/>'
    '<path d="M124 150h52l4 34h-60zM116 222h68l4 34h-76z" fill="#b9531f"/>'
    '<path d="M114 102h72v11h-72z" fill="#f6f3ec"/><path d="M132 64h36v38h-36z" fill="#ffd166"/>'
    '<path d="M126 65q24-38 48 0z" fill="#f6f3ec"/>'
    '<path d="M144 64v38M156 64v38" stroke="#12263f" stroke-width="2.5"/>'
    '<path d="M150 46V30" stroke="#f6f3ec" stroke-width="3"/></svg>')

_CSS = f"""
<style>
  .st-key-hero {{ background:{MAU_DEM}; border-radius:14px; padding:32px 36px 0 !important; overflow:hidden; }}
  .st-key-hero .stButton {{ margin-bottom:32px; }}
  .st-key-hero .nho {{ color:#dde4ec; font-size:16px; }}
  .st-key-hero .to {{ color:{MAU_DEN}; font-size:52px; line-height:1.1; font-weight:700; margin:6px 0 12px; }}
  .st-key-hero .stButton button {{ background:{MAU_DEN} !important; border-color:{MAU_DEN} !important; }}
  .st-key-hero .stButton button p {{ color:{MAU_DEM} !important; }}
  .lh-ly {{ margin-bottom:16px; }}
  .lh-ly div {{ display:flex; justify-content:space-between; gap:12px; font-size:15px; }}
  .lh-ly span {{ color:{t.MUTED}; font-size:14px; white-space:nowrap; }}
  .lh-ly i {{ display:block; height:12px; border-radius:6px; margin-top:6px; }}
  .lh-viec {{ padding:12px 0; border-top:1px solid {MAU_KEM_DAM}; }}
  .lh-viec b, .lh-viec span {{ display:block; }}
  .lh-viec span {{ color:{t.MUTED}; font-size:15px; }}
  table.lh {{ width:100%; border-collapse:collapse; font-size:15px; margin:0; }}
  table.lh th {{ text-align:left; font-size:14px; font-weight:600; color:{t.MUTED}; background:none;
                 border:0; border-bottom:1px solid #d8d0be; padding:9px 14px 9px 0; }}
  table.lh td {{ border:0; border-bottom:1px solid {MAU_KEM_DAM}; padding:10px 14px 10px 0; vertical-align:top; }}
  table.lh .so {{ text-align:right; padding-right:32px; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .lh-nhan {{ display:inline-block; padding:2px 10px; border-radius:99px; background:{MAU_KEM_DAM};
              color:{MAU_DEM}; font-size:14px; white-space:nowrap; }}
  .lh-so {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:20px; background:{MAU_KEM};
            border-radius:12px; padding:18px 24px; }}
  .lh-so b {{ display:block; font-size:28px; line-height:1.25; color:{MAU_DEM}; }}
  .lh-so span {{ font-size:14px; color:{t.MUTED}; }}
  .stMain [data-testid="stExpander"] details {{ background:#fff; }}
</style>
"""


# --- Khối dùng chung của các trang ----------------------------------------------------
def _html(noi_dung):
    st.markdown(noi_dung, unsafe_allow_html=True)


def _e(x):
    return html.escape(str(x))


def _gon(x):
    """Số gọn kiểu Việt Nam: 3.0 -> "3", 2.46 -> "2,46"."""
    return "–" if x is None or pd.isna(x) else f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _dtb(x):
    """Điểm trung bình luôn hiện 2 chữ số lẻ: 1.0 -> "1,00"."""
    return "–" if x is None or pd.isna(x) else so(x, 2)


def _nhan(khoa, ten):
    return f'<span class="lh-nhan" style="background:{MAU_NHAN.get(khoa, MAU_KEM_DAM)}">{_e(ten)}</span>'


def _bang(cot, cac_dong):
    """Bảng HTML. `cot`: [(tiêu đề, là cột số)]; ô đã là HTML (tự escape trước khi đưa vào)."""
    lop = [' class="so"' if la_so else "" for _, la_so in cot]
    dau = "".join(f"<th{l}>{_e(ten)}</th>" for l, (ten, _) in zip(lop, cot))
    than = "".join("<tr>" + "".join(f"<td{l}>{o}</td>" for l, o in zip(lop, d)) + "</tr>" for d in cac_dong)
    _html(f'<div style="overflow-x:auto"><table class="lh"><thead><tr>{dau}</tr></thead><tbody>{than}</tbody></table></div>')


def _cac_so(cap):
    _html('<div class="lh-so">' + "".join(f"<div><b>{_e(gt)}</b><span>{_e(ten)}</span></div>" for gt, ten in cap) + "</div>")


def _yeu_to(x):
    """(tên, giá trị) của một đóng góp, bỏ phần chú thích thang điểm và đổi tỉ lệ ra phần trăm."""
    ten, gia_tri = x["ten"].replace(" (thang 4)", ""), str(x["gia_tri"])
    if ten.startswith("Tỉ lệ"):
        return ten, f"{float(gia_tri):.0%}"
    return ten, gia_tri.replace(".", ",")


def _ten_ky(nam, hoc_ky):
    return f"{'Hè' if hoc_ky == 3 else f'HK{hoc_ky}'} {nam}–{nam + 1}"


def _viec(cac_viec):
    _html("".join(f'<div class="lh-viec"><b>{_e(ten)}</b>' + (f"<span>{_e(chi_tiet)}</span>" if chi_tiet else "")
                  + "</div>" for ten, chi_tiet in cac_viec))


# --- Tổng quan ----------------------------------------------------------------------------
def trang_tong_quan():
    _html(_CSS)
    token = st.session_state.token
    kq = goi(api.ket_qua_moi_nhat, token)
    if not kq:
        b.page_title("Tổng quan", "Chưa có kết quả dự đoán")
        b.spacer(16)
        hien_thong_bao()
        st.info("Học kỳ vừa rồi bạn không có điểm nên hệ thống chưa dự đoán được. Kết quả sẽ có "
                "sau khi trường cập nhật điểm của học kỳ bạn học tiếp.")
        return
    hien_thong_bao()
    cb, mon = kq["canh_bao"], kq["truot_mon"]
    da_bi = len(goi(api.quyet_dinh, token))
    with st.container(key="hero"):
        trai, phai = st.columns([2.4, 1], gap="medium", vertical_alignment="bottom")
        with trai:
            _html(f'<div class="nho">Nguy cơ bị cảnh báo học vụ ở {_e(cb["cho_ten"])}</div>'
                  f'<div class="to">{TEN_MUC[cb["muc_nguy_co"]]}</div><div class="nho">'
                  + (f"Bạn đã bị cảnh báo {da_bi} học kỳ. " if da_bi else "Bạn chưa từng bị cảnh báo. ")
                  + CAU_MUC[cb["muc_nguy_co"]] + "</div>")
            b.spacer(6)
            if st.button("Lập kế hoạch học tập", type="primary", key="btn_ke_hoach"):
                di_toi("plan")
        with phai:
            _html(_HAI_DANG)
    ghi_chu = kq["thoi_hoc"].get("ghi_chu") or ""
    if not ghi_chu.startswith("Chưa thể"):
        b.spacer(8)
        st.error(f"**{ghi_chu}** Nếu bị cảnh báo thêm ở {cb['cho_ten']} thì thuộc diện buộc thôi học "
                 "(QĐ 600, Điều 18.2a).")

    b.spacer(16)
    trai, phai = st.columns(2, gap="large")
    with trai:
        b.section_title("Vì sao")
        b.spacer(10)
        vi_sao(cb["dong_gop"])
    with phai:
        b.section_title("Nên làm trước")
        b.spacer(10)
        viec = nen_lam(cb["goi_y"], goi(api.ke_hoach, token), mon)
        _viec(viec or [("Chưa có việc gì cần lưu ý thêm", "Xem tiếp các môn đang học ở bên dưới.")])

    b.spacer()
    b.section_title(f"Môn đang học ở {cb['cho_ten']}")
    if not mon:
        st.write("Trường chưa có môn nào bạn đăng ký ở học kỳ này.")
    else:
        bang_mon_dang_hoc(mon)

    b.spacer()
    with st.expander("Chi tiết mô hình"):
        muc = [cb, *[m for m in mon if m["dong_gop"]]]
        chon = st.selectbox("Xem cách tính của", range(len(muc)), filter_mode=None,
                            format_func=lambda i: muc[i]["ten_mon"] or "Cảnh báo học vụ")
        chi_tiet_mo_hinh(muc[chon])
    b.note(f"Cập nhật lúc {ngay_gio(kq['thoi_diem'])}. Đây là dự đoán để tham khảo, không phải quyết định của trường.")


def vi_sao(dong_gop, so_yeu_to=5):
    """Thanh ngang cho các yếu tố ảnh hưởng mạnh nhất, dài theo |SHAP|."""
    lon_nhat = max((abs(x["shap"]) for x in dong_gop), default=0) or 1
    _html("".join(
        f'<div class="lh-ly"><div><span style="font-size:15px;color:inherit;white-space:normal">{_e(ten)}: '
        f'<b>{_e(gia_tri)}</b></span><span>{"tăng" if x["shap"] > 0 else "giảm"} nguy cơ</span></div>'
        f'<i style="width:{max(2, abs(x["shap"]) / lon_nhat * 100):.0f}%;'
        f'background:{MAU_TANG if x["shap"] > 0 else MAU_GIAM}"></i></div>'
        for x in dong_gop[:so_yeu_to] for ten, gia_tri in [_yeu_to(x)]))
    b.note("Thanh càng dài thì ảnh hưởng càng nhiều. Tính bằng SHAP từ chính mô hình dự đoán.")


def nen_lam(goi_y, ke_hoach, mon):
    """[(việc, chi tiết)]: gợi ý theo quy chế, môn cần học lại, môn đang học nên để ý."""
    viec = []
    for g in goi_y:
        ten, _, chi_tiet = g.partition(": ")
        viec.append((ten.rstrip("."), chi_tiet[:1].upper() + chi_tiet[1:]))
    hoc_lai = [m["ten_mon"] for m in (ke_hoach or {}).get("mon", []) if m["loai"] == "hoc_lai"]
    if hoc_lai:
        con = len(hoc_lai) - 3
        viec.append((f"Xếp lịch học lại {len(hoc_lai)} môn chưa đạt",
                     ", ".join(hoc_lai[:3]) + (f" và {con} môn khác" if con > 0 else "")))
    de_y = [m["ten_mon"] for m in mon if m["muc_nguy_co"] == "cao"]
    if de_y:
        viec.append((f"Dành thêm thời gian cho {len(de_y)} môn đang học", ", ".join(de_y)))
    return viec


def bang_mon_dang_hoc(mon):
    def gia_tri(m, ten):
        return next((x["gia_tri"] for x in m["dong_gop"] if x["ten"].startswith(ten)), None)
    thu_tu = {"cao": 0, "trung_binh": 1, "thap": 2, "chua_du_doan": 3}
    dong = []
    for m in sorted(mon, key=lambda m: (thu_tu[m["muc_nguy_co"]], -(m["diem_nguy_co"] or 0))):
        ti_le, da_truot = gia_tri(m, "Tỉ lệ trượt của môn"), gia_tri(m, "Số lần đã trượt môn")
        dong.append([_e(m["ten_mon"]), _gon(m["so_tc"]), _nhan(m["muc_nguy_co"], TEN_MUC_MON[m["muc_nguy_co"]]),
                     "–" if ti_le is None else f"{float(ti_le):.0%}",
                     "–" if da_truot is None else f"{da_truot} lần" if float(da_truot) else "Chưa"])
    _bang([("Môn", False), ("TC", True), ("Mức", False), ("Tỉ lệ trượt các kỳ trước", True),
           ("Bạn từng trượt môn này", False)], dong)
    muc, ghi = {m["muc_nguy_co"] for m in mon}, []
    if "cao" in muc:
        ghi.append("“Nên để ý” nghĩa là mô hình thấy bạn dễ trượt môn này hơn mức thường, không phải bạn sẽ trượt.")
    if "chua_du_doan" in muc:
        ghi.append("Môn chưa dự đoán là môn còn quá ít người học ở các kỳ trước.")
    b.spacer(6)
    b.note(" ".join(ghi))


# --- Xem điểm ---------------------------------------------------------------------------------
def trang_diem():
    _html(_CSS)
    token = st.session_state.token
    diem, moi = goi(api.diem, token), goi(api.du_lieu_moi_nhat, token)
    b.page_title("Xem điểm", "Điểm từng học phần do trường cập nhật, bạn không cần nhập gì")
    b.spacer(16)
    if not diem:
        st.info("Trường chưa có điểm nào của bạn.")
        return
    hoc_ky = {(h["nam_bat_dau"], h["ky_trong_nam"]): h for h in (moi or {}).get("bang_hoc_ky", [])}
    canh_bao = {(q["nam_bat_dau"], q["hoc_ky"]) for q in goi(api.quyet_dinh, token)}
    chua_dat = {d["ten_mon"].lower() for d in diem if d["trang_thai"] == "chua_dat"}
    if hoc_ky:
        cuoi = hoc_ky[max(hoc_ky)]
        _cac_so([(_dtb(cuoi["dtb_tl"]), "ĐTB tích luỹ (thang 4)"),
                 (_gon(cuoi["tctl"]), "tín chỉ tích luỹ"), (len(chua_dat), "môn chưa đạt"),
                 (_gon(cuoi["drl"]), "điểm rèn luyện kỳ gần nhất")])
        b.spacer(12)
    chi_chua_dat = st.toggle("Chỉ xem môn chưa đạt", key="chi_chua_dat", disabled=not chua_dat)
    if chi_chua_dat:
        diem = [d for d in diem if d["trang_thai"] == "chua_dat"]

    theo_ky = {}
    for d in diem:
        theo_ky.setdefault((d["nam_bat_dau"], d["hoc_ky"]), []).append(d)
    cac_ky = sorted(theo_ky, key=lambda k: (k[0] or 0, k[1] or 0), reverse=True)
    co_diem = next((k for k in cac_ky if any(d["diem_chu"] for d in theo_ky[k])), None)
    for ky in cac_ky:
        mon = theo_ky[ky]
        ten = [_ten_ky(*ky) if None not in ky else "Môn được công nhận", f"{len(mon)} môn"]
        if ky in hoc_ky:
            ten.append(f"ĐTB {_dtb(hoc_ky[ky]['dtb_hk'])}")
        elif all(d["trang_thai"] in ("dang_hoc", "du_kien") for d in mon):
            ten.append(TEN_TRANG_THAI[mon[0]["trang_thai"]].lower())
        if ky in canh_bao:
            ten.append("bị cảnh báo học vụ")
        with st.expander(" · ".join(ten), expanded=chi_chua_dat or ky == co_diem):
            _bang([("Môn", False), ("TC", True), ("Điểm 10", True), ("Điểm chữ", False), ("Kết quả", False)],
                  [[_e(d["ten_mon"]) + ("" if d["tinh_dtb"] else f' <span style="color:{t.MUTED}">(không tính ĐTB)</span>'),
                    _gon(d["so_tc"]), _gon(d["diem_10"]),
                    {"VT": "Vắng thi", "M": "Miễn", None: "–"}.get(d["diem_chu"], d["diem_chu"]),
                    _nhan(d["trang_thai"], TEN_TRANG_THAI[d["trang_thai"]])] for d in mon])
    b.spacer(8)
    b.note("Không hiện các học phần 0 tín chỉ như Sinh hoạt công dân. Thấy điểm sai thì liên hệ trường, vì "
           f"{TEN_UNG_DUNG} chỉ đọc lại dữ liệu của trường.")


# --- Diễn biến ----------------------------------------------------------------------------------
def tieu_de_dien_bien(dtb):
    """Câu tóm tắt hướng đi của điểm trung bình các học kỳ."""
    if len(dtb) < 2:
        return "Mới có một học kỳ có điểm"
    giam = 0
    while giam < len(dtb) - 1 and dtb[-1 - giam] < dtb[-2 - giam]:
        giam += 1
    if giam >= 2:
        return f"Điểm giảm {giam} học kỳ liên tiếp"
    chenh = round(dtb[-1] - dtb[-2], 2)
    if chenh == 0:
        return "Điểm giữ nguyên so với kỳ trước"
    return f"Điểm {'tăng' if chenh > 0 else 'giảm'} {_dtb(abs(chenh))} so với kỳ trước"


def trang_dien_bien():
    _html(_CSS)
    token = st.session_state.token
    moi = goi(api.du_lieu_moi_nhat, token)
    hk = (moi or {}).get("bang_hoc_ky") or []
    if not hk:
        b.page_title("Diễn biến", "Chưa có học kỳ nào có điểm")
        return
    kq = goi(api.ket_qua_moi_nhat, token)
    b.page_title(tieu_de_dien_bien([h["dtb_hk"] for h in hk]), "Điểm trung bình từng học kỳ, thang 4")
    b.spacer(16)
    bieu_do_dien_bien(hk, kq["canh_bao"] if kq else None)

    b.spacer()
    b.section_title("Từng học kỳ")
    b.spacer(6)
    qd = {(q["nam_bat_dau"], q["hoc_ky"]) for q in goi(api.quyet_dinh, token)}
    truoc = [None, *hk[:-1]]
    _bang([("Học kỳ", False), ("ĐTB học kỳ", True), ("ĐTB tích luỹ", True), ("TC đạt", True), ("TC còn nợ", True),
           ("Rèn luyện", True), ("Thay đổi chính", False), ("Trường xét", False)],
          [[f"<b>{_e(ten_ky(h))}</b>", _dtb(h["dtb_hk"]), _dtb(h["dtb_tl"]), _gon(h["tc_dat_hk"]),
            _gon(h["tc_dang_ky"] - h["tctl"]), _gon(h["drl"]), _e(thay_doi(h, cu)),
            _nhan("cao", "Bị cảnh báo") if (h["nam_bat_dau"], h["ky_trong_nam"]) in qd else "Không cảnh báo"]
           for h, cu in reversed(list(zip(hk, truoc)))])
    b.spacer(6)
    b.note("Cột Trường xét là quyết định cảnh báo học vụ thật của trường, không phải dự đoán. "
           "Học kỳ hè được gộp vào học kỳ chính ngay trước.")

    lich_su = goi(api.lich_su_ket_qua, token)
    if len(lich_su) > 1:
        b.spacer()
        b.section_title("Các lần dự đoán")
        b.spacer(6)
        _bang([("Thời điểm", False), ("Dự đoán cho", False), ("Mức nguy cơ", False)],
              [[ngay_gio(d["thoi_diem"]), _e(d["cho_ten"]), _nhan(d["muc_nguy_co"], TEN_MUC[d["muc_nguy_co"]])]
               for d in lich_su])


def thay_doi(h, cu):
    """Thay đổi đáng kể nhất so với học kỳ trước, viết thành chữ."""
    if cu is None:
        return "Học kỳ đầu tiên"
    no = (h["tc_dang_ky"] - h["tctl"]) - (cu["tc_dang_ky"] - cu["tctl"])
    if no >= 3:
        return f"Nợ thêm {_gon(no)} tín chỉ"
    if no <= -3:
        return f"Trả được {_gon(-no)} tín chỉ nợ"
    chenh = round(h["dtb_hk"] - cu["dtb_hk"], 2)
    return "Điểm gần như giữ nguyên" if abs(chenh) < 0.1 else f"Điểm {'tăng' if chenh > 0 else 'giảm'} {_dtb(abs(chenh))}"


def bieu_do_dien_bien(hk, cb):
    """Đường ĐTB học kỳ, ngưỡng cảnh báo 1,0 và dải nguy cơ của học kỳ đang học."""
    d = pd.DataFrame({"ky": [ten_ky(h) for h in hk], "dtb": [h["dtb_hk"] for h in hk]})
    d["chu"] = d["dtb"].map(lambda x: so(x, 2))
    cac_ky = list(d["ky"])
    ky_toi = cb["cho_ten"] if cb else None
    if cb and ky_toi not in cac_ky:
        cac_ky.append(ky_toi)
    truc_x = alt.X("ky:N", sort=cac_ky, title=None, scale=alt.Scale(domain=cac_ky),
                   axis=alt.Axis(labelExpr="split(datum.label, ' ')", labelAngle=0, labelFontSize=13,
                                 labelPadding=8, ticks=False))
    truc_y = alt.Y("dtb:Q", scale=alt.Scale(domain=[0, 4]), title=None,
                   axis=alt.Axis(values=[0, 1, 2, 3, 4], format="d", gridColor=MAU_KEM_DAM, labelFontSize=13, ticks=False,
                                 domain=False))
    goc = alt.Chart(d).encode(x=truc_x, y=truc_y)
    lop = []
    if cb:
        dai = alt.Chart(pd.DataFrame({"ky": [ky_toi], "duoi": [0], "tren": [4], "dtb": [3.5],
                                      "chu": [TEN_MUC[cb["muc_nguy_co"]].replace("cơ ", "cơ\n")]}))
        lop += [dai.mark_bar(color=MAU_DEN, opacity=0.3, width=alt.RelativeBandSize(0.9)).encode(
                    x=truc_x, y=alt.Y("duoi:Q"), y2="tren:Q"),
                dai.mark_text(fontSize=15, fontWeight="bold", color=MAU_DEM, lineHeight=20, lineBreak="\n").encode(
                    x=truc_x, y="dtb:Q", text="chu:N")]
    nguong = alt.Chart(pd.DataFrame({"dtb": [NGUONG_DTB_HK], "chu": ["Ngưỡng cảnh báo 1,0"]}))
    lop += [nguong.mark_rule(color=MAU_TANG, strokeDash=[7, 6], strokeWidth=2).encode(y="dtb:Q"),
            nguong.mark_text(align="left", dx=4, dy=13, color=MAU_TANG, fontSize=13).encode(
                x=alt.value(0), y="dtb:Q", text="chu:N"),
            goc.mark_line(color=MAU_DEM, strokeWidth=3.5),
            goc.mark_circle(color=MAU_DEM, size=130, opacity=1).encode(
                tooltip=[alt.Tooltip("ky:N", title="Học kỳ"), alt.Tooltip("chu:N", title="ĐTB")]),
            goc.mark_text(dy=-17, fontSize=16, fontWeight="bold", color=MAU_DEM).encode(text="chu:N")]
    st.altair_chart(alt.layer(*lop).properties(height=340, background="transparent").configure_view(
        stroke=None).configure(font="Be Vietnam Pro"), width="stretch")


# --- Kế hoạch học tập -------------------------------------------------------------------------------
def trang_ke_hoach():
    _html(_CSS)
    token = st.session_state.token
    kh = goi(api.ke_hoach, token)
    if not kh:
        b.page_title("Kế hoạch học tập", "Chưa có dữ liệu học tập để lập kế hoạch")
        return
    b.page_title(f"Kế hoạch cho {kh['ten_ky']}", "Chọn môn bạn định đăng ký. Môn học lại được xếp lên đầu.")
    b.spacer(16)
    hien_thong_bao()
    tong = st.container()           # điền sau, khi đã biết ô nào được chọn
    nhom = {k: [m for m in kh["mon"] if m["loai"] == k] for k in ("hoc_lai", "cai_thien", "bat_buoc", "tu_chon")}
    chon = []
    for khoa, ten, chu in (
            ("hoc_lai", "Học lại", "môn chưa đạt, chưa tính môn bạn đang học lại"),
            ("cai_thien", "Học cải thiện", "môn đã đạt nhưng được xếp học lần nữa"),
            ("bat_buoc", "Môn bắt buộc chưa học", "theo chương trình đào tạo của bạn")):
        if nhom[khoa]:
            b.spacer(12)
            b.section_title(ten, chu)
            chon += o_chon_mon(nhom[khoa])
    if nhom["tu_chon"]:
        b.spacer(12)
        da_chon = sum(st.session_state.get(f"kh_{m['ma_mon']}", m["chon"]) for m in nhom["tu_chon"])
        with st.expander(f"Môn tự chọn ({len(nhom['tu_chon'])} môn" + (f", đang chọn {da_chon})" if da_chon else ")"),
                         expanded=any(m["da_xep"] for m in nhom["tu_chon"])):
            b.note("Không cần học hết. Chọn theo số tín chỉ tự chọn mà chương trình của bạn yêu cầu.")
            chon += o_chon_mon(nhom["tu_chon"])
    if not kh["mon"]:
        st.info("Không còn môn nào cần học theo chương trình đào tạo.")
        return

    ma_chon = {m["ma_mon"] for m in chon}
    tc = sum(m["so_tc"] for m in chon)
    hoc_lai = [m for m in chon if m["loai"] == "hoc_lai"]
    no = sum(m["so_tc"] for m in nhom["hoc_lai"])
    with tong:
        _cac_so([(_gon(tc), "tín chỉ sẽ học"), (f"{len(hoc_lai)}/{len(nhom['hoc_lai'])}", "môn học lại"),
                 (_gon(no - sum(m["so_tc"] for m in hoc_lai)), "tín chỉ chưa đạt còn lại nếu qua hết")])
        b.spacer(8)
        b.note(nhan_xet(kh, tc, hoc_lai, no))

    da_doi = ma_chon != {m["ma_mon"] for m in kh["mon"] if m["chon"]}
    b.spacer(16)
    with st.container(horizontal=True, vertical_alignment="center"):
        if st.button("Lưu kế hoạch", type="primary", key="btn_luu_kh"):
            goi(api.luu_ke_hoach, token, sorted(ma_chon))
            st.session_state.thong_bao = ("success", f"Đã lưu kế hoạch: {len(ma_chon)} môn, {_gon(tc)} tín chỉ.")
            st.rerun()
        b.note(f"Đang chọn {len(ma_chon)} môn, {_gon(tc)} tín chỉ. "
               + ("Có thay đổi chưa lưu." if da_doi else
                  f"Đã lưu lúc {ngay_gio(kh['luu_luc'])}." if kh["luu_luc"] else ""))
    b.spacer(8)
    b.note("Đây chỉ là bản nháp cho riêng bạn, không thay cho đăng ký học phần trên cổng của trường. Dữ liệu không có "
           "môn tiên quyết, nên hãy xem điều kiện của từng môn trước khi đăng ký.")


def o_chon_mon(cac_mon):
    """Một ô chọn cho mỗi môn, trả về các môn đang được chọn."""
    chon = []
    for m in cac_mon:
        chu = []
        if m["loai"] == "hoc_lai":
            chu.append("lần trước vắng thi" if m["diem_truoc"] == "VT" else f"lần trước điểm {m['diem_truoc']}")
            if m["tu_chon"]:
                chu.append("môn tự chọn")
        if m["hoc_ky_ct"]:
            chu.append(f"chương trình xếp ở học kỳ {m['hoc_ky_ct']}")
        if m["da_xep"]:
            chu.append("đã có trên hệ thống của trường")
        nhan = f"**{m['ten_mon']}** · {_gon(m['so_tc'])} TC" + (f" · :gray[{', '.join(chu)}]" if chu else "")
        if st.checkbox(nhan, value=m["chon"], key=f"kh_{m['ma_mon']}"):
            chon.append(m)
    return chon


def nhan_xet(kh, tc, hoc_lai, no):
    """Một câu về kế hoạch đang chọn, chỉ so với số liệu của chính sinh viên."""
    if not tc:
        return "Chưa chọn môn nào."
    cau = []
    tb = kh["tc_trung_binh"]
    if tb and tc > tb + 3:
        cau.append(f"Nhiều hơn mức bạn thường học ({_gon(tb)} tín chỉ mỗi kỳ).")
    elif tb:
        cau.append(f"Các kỳ trước bạn học trung bình {_gon(tb)} tín chỉ.")
    if no and not hoc_lai:
        cau.append("Chưa có môn học lại nào trong kế hoạch.")
    elif no and no == sum(m["so_tc"] for m in hoc_lai):
        cau.append("Qua hết các môn này là bạn không còn môn nào chưa đạt.")
    return " ".join(cau)


# --- Cách dự đoán ---------------------------------------------------------------------------------------
def trang_cach_du_doan():
    _html(_CSS)
    mo_hinh = goi(api.suc_khoe).get("mo_hinh", {})
    ten_pp = {m: (v.get("phuong_phap") if isinstance(v, dict) else None) or "chưa có mô hình" for m, v in mo_hinh.items()}
    b.page_title(f"Cách {TEN_UNG_DUNG} dự đoán",
                 "Mô hình học từ kết quả của các học kỳ trước rồi áp dụng vào số liệu của bạn")
    b.spacer(20)

    b.section_title("Dự đoán những gì")
    _viec([("Bị cảnh báo học vụ ở học kỳ đang học",
            "Dựa trên kết quả đến hết học kỳ trước, nên biết được từ đầu kỳ, khi vẫn còn thời gian thay đổi."),
           ("Môn đang học nào dễ trượt",
            "Xét cả kết quả học của bạn lẫn tỉ lệ trượt của môn đó ở các kỳ trước."),
           ("Nguy cơ bị buộc thôi học do cảnh báo",
            "Chỉ xét khi bạn đã bị cảnh báo hai kỳ liên tiếp (QĐ 600/QĐ-ĐHĐL, Điều 18.2a).")])

    b.spacer()
    b.section_title("Dùng số liệu nào")
    b.spacer(6)
    _bang([("Dự đoán", False), ("Số liệu", False)], [
        ["<b>Cảnh báo học vụ</b>", "Điểm trung bình học kỳ và tích luỹ, số tín chỉ đã đăng ký, tín chỉ còn nợ, "
         "số lần trượt môn từ đầu khoá, điểm rèn luyện"],
        ["<b>Trượt từng môn</b>", "Điểm trung bình học kỳ và tích luỹ, tín chỉ còn nợ, điểm rèn luyện, số tín chỉ của môn và "
         "của cả kỳ, tỉ lệ trượt của môn ở các kỳ trước, số lần bạn đã trượt môn này"]])
    b.spacer(6)
    b.note("Mô hình không dùng họ tên, mã số sinh viên, lớp hay giới tính. Điểm do trường cập nhật, bạn không phải nhập gì.")

    b.spacer()
    b.section_title("Mô hình học thế nào")
    st.markdown(
        "- **Học từ kết quả đã biết trong dữ liệu của trường.** Với mỗi học kỳ đã qua, mô hình xem số liệu trước đó của "
        "sinh viên và kết quả cuối kỳ: có quyết định cảnh báo hay không, có trượt môn hay không.\n"
        f"- **Đang dùng {ten_pp.get('canh_bao')}** cho cảnh báo học vụ và **{ten_pp.get('truot_mon')}** cho trượt môn. "
        "Nhóm đã so với Decision Tree, Random Forest, SVM, XGBoost, LightGBM và với cách chỉ nhìn điểm trung bình. "
        "Logistic Regression nằm trong nhóm tốt nhất ở phần dữ liệu huấn luyện và giải thích được từng kết quả.\n"
        "- **Thử trên học kỳ chưa từng thấy.** Mô hình học từ các kỳ trước rồi dự đoán kỳ sau, giống như lúc dùng thật.")

    b.spacer()
    b.section_title("Ba mức nguy cơ")
    b.spacer(6)
    _bang([("Mức", False), ("Nghĩa là", False)], [
        [_nhan("cao", "Cao"), "Điểm nguy cơ vượt ngưỡng báo động. Hệ thống gửi email khi bạn vừa chuyển sang mức này."],
        [_nhan("trung_binh", "Trung bình"), "Từ một nửa ngưỡng trở lên. Chưa báo động nhưng nên theo dõi."],
        [_nhan("thap", "Thấp"), "Dưới một nửa ngưỡng. Tiếp tục như hiện tại."]])
    b.spacer(6)
    b.note("Với cảnh báo học vụ, ngưỡng ưu tiên không bỏ sót người có nguy cơ, nên chấp nhận báo nhầm nhiều hơn. Với từng "
           "môn, ngưỡng cân bằng giữa bỏ sót và báo nhầm để bạn không bị nhắc ở quá nhiều môn.")

    b.spacer()
    b.section_title("Điều cần biết")
    _viec([("Đây là dự đoán, không phải quyết định của trường", "Cảnh báo học vụ chính thức do trường ban hành."),
           ("Mô hình có thể báo nhầm và bỏ sót",
            "Hãy xem phần Vì sao và so với tình hình thật của bạn. Sinh viên chưa trượt môn nào là nhóm khó dự đoán nhất."),
           ("Không hiện phần trăm", "Điểm nguy cơ chỉ để so với ngưỡng, dễ bị hiểu nhầm là xác suất chắc chắn."),
           ("Có môn chưa dự đoán được", "Môn mới hoặc quá ít người học, như đồ án và thực tập, thì chưa đủ dữ liệu."),
           ("Không biết chuyện ngoài điểm số", "Sức khoẻ, công việc hay gia đình không có trong dữ liệu.")])
