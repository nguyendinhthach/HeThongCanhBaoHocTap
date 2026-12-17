"""Khối giao diện dùng chung theo mockup (tiêu đề trang, tiêu đề mục, chú thích,
chân trang, khoảng cách, hàng logo DLU ở sidebar). Giao diện: giao_dien/app.py.
"""

import base64
import html
import pathlib

import streamlit as st

from ui import tokens as t


def _esc(x) -> str:
    return html.escape(str(x))


def page_title(title: str, subtitle: str = "") -> None:
    """Tiêu đề trang: 32px/700 + phụ đề 15px."""
    khoi = f'<div class="mk-h1">{_esc(title)}</div>'
    if subtitle:
        khoi += f'<div class="mk-sub">{subtitle}</div>'
    st.markdown(khoi, unsafe_allow_html=True)


def section_title(title: str, note: str = "") -> None:
    """Tiêu đề khối 20px/600, kèm chú thích cùng dòng nếu có."""
    phu = (f'<span class="mk-note" style="margin-left:10px">{note}</span>'
           if note else "")
    st.markdown(
        f'<div style="display:flex;align-items:baseline">'
        f'<span class="mk-h2">{_esc(title)}</span>{phu}</div>',
        unsafe_allow_html=True,
    )


def note(text: str) -> None:
    st.markdown(f'<div class="mk-note">{text}</div>', unsafe_allow_html=True)


def footer(text: str) -> None:
    st.markdown(f'<div class="mk-footer">{_esc(text)}</div>',
                unsafe_allow_html=True)


def spacer(px: int = 28) -> None:
    """Khoảng cách dọc giữa các khối — mockup dùng gap 28px."""
    st.markdown(f'<div style="height:{px}px"></div>', unsafe_allow_html=True)


# Logo nhúng thẳng dạng data URI: sidebar dựng bằng HTML nên st.image không
# đặt được vào đúng hàng với tên trường.
_LOGO = base64.b64encode(
    (pathlib.Path(__file__).parent / "assets" / "dlu-logo.webp").read_bytes()
).decode()


def sidebar_brand(ten: str, phu: str) -> None:
    """Hàng logo DLU + tên trường ở đầu sidebar."""
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:12px">'
        f'<img src="data:image/webp;base64,{_LOGO}" alt="Logo {_esc(ten)}" '
        f'style="width:52px;height:52px;flex:0 0 52px;object-fit:contain;'
        f'border-radius:10px" />'
        f'<div style="display:flex;flex-direction:column;line-height:1.25">'
        f'<div style="font-size:13px;font-weight:700;white-space:nowrap;color:{t.TEXT}">'
        f"{_esc(ten)}</div>"
        f'<div style="font-size:12px;color:{t.MUTED}">{_esc(phu)}</div>'
        f"</div></div>",
        unsafe_allow_html=True,
    )
