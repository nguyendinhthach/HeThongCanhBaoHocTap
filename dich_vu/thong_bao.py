"""Soạn nội dung email và hẹn nhắc (SPEC §12.6).

Chỉ SOẠN và XẾP vào hàng đợi email_da_gui; việc gửi thật (SMTP) là của tác
vụ gửi hàng đợi. Nội dung là văn bản thuần, không ghi điểm nguy cơ dạng %.
"""

from datetime import datetime, timedelta

from db import repo_canh_bao as repo
from dich_vu import LoiDuLieu

SO_NGAY_HEN = (7, 14)
DONG_CUOI = ("\n\nKết quả chỉ để tham khảo, không thay thế quyết định học vụ của nhà trường.\n"
             "Muốn ngừng nhận email: tắt mục \"Nhận email cảnh báo\" ở trang \"Tài khoản và email\".")


def _dong(muc):
    return "\n".join(f"  - {m}" for m in muc)


def _de_doc(ly_do: str) -> str:
    """"Điểm trung bình học kỳ (thang 4) = 1.63" -> "Điểm trung bình học kỳ (thang 4): 1,63"."""
    ten, dau, gia_tri = ly_do.partition(" = ")
    return f"{ten}: {gia_tri.replace('.', ',')}" if dau else ly_do


def soan_email_canh_bao(ho_ten: str, ket_qua: dict) -> tuple[str, str]:
    """(tiêu đề, nội dung) email cảnh báo từ ket_qua_moi_nhat() của repo."""
    cb = ket_qua["canh_bao"]
    ky = cb["cho_ten"] or "học kỳ tới"
    phan = [f"Chào {ho_ten},\n",
            f"Dựa trên kết quả học tập đến nay, hệ thống dự đoán bạn có nguy cơ cao bị cảnh báo học tập ở {ky}. "
            "Đây là dự đoán để bạn chuẩn bị sớm, chưa phải quyết định của trường."]
    if cb["ly_do"]:
        phan.append("\nĐiều làm tăng nguy cơ:\n" + _dong(_de_doc(x) for x in cb["ly_do"]))
    if cb["goi_y"]:
        phan.append("\nBạn nên làm:\n" + _dong(cb["goi_y"]))
    mon = [m for m in ket_qua["truot_mon"] if m["muc_nguy_co"] == "cao"]
    if mon:
        phan.append(f"\nMôn nên để ý ở {ky}:\n" + _dong(
            m["ten_mon"] + (f": {' '.join(m['goi_y'])}" if m["goi_y"] else "") for m in mon))
    phan.append("\nĐăng nhập Lighthouse DLU để xem chi tiết và lập kế hoạch học tập.")
    return f"Cảnh báo sớm: nguy cơ bị cảnh báo học tập ở {ky}", "\n".join(phan) + DONG_CUOI


def hen_nhac(user_id: int, so_ngay: int) -> int:
    """"Nhắc tôi sau" so_ngay ngày (7 hoặc 14): xếp một email hen_nhac, trả về id."""
    if so_ngay not in SO_NGAY_HEN:
        raise LoiDuLieu(f"Chỉ hẹn nhắc sau {SO_NGAY_HEN[0]} hoặc {SO_NGAY_HEN[1]} ngày.")
    hs = repo.ho_so_canh_bao(user_id)
    noi_dung = (f"Chào {hs['ho_ten']},\n\nBạn đã hẹn hệ thống nhắc sau {so_ngay} ngày: nếu đã có điểm "
                "giữa kỳ (trên lớp hoặc trên cổng thông tin), hãy cập nhật kết quả học tập để xem dự "
                "đoán nguy cơ trượt môn." + DONG_CUOI)
    return repo.them_email(user_id, "hen_nhac", "Nhắc cập nhật kết quả học tập", noi_dung,
                           hen_gui=datetime.now() + timedelta(days=so_ngay))
