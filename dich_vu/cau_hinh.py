"""Cấu hình từ biến môi trường HT_* (SPEC §12.7), đọc thêm file .env nếu có.

Biến đã đặt sẵn trong môi trường thắng giá trị trong .env (để test / máy
chấm đè được).
"""

import logging
import os
import secrets

from dotenv import load_dotenv

THU_MUC_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(THU_MUC_GOC, ".env"), override=False)

_log = logging.getLogger(__name__)
_khoa_tam = None


def jwt_secret() -> str:
    """Khoá ký token. Chưa đặt HT_JWT_SECRET thì sinh khoá tạm cho lần chạy này
    (khởi động lại API là mọi token cũ hết hiệu lực) và ghi cảnh báo."""
    global _khoa_tam
    khoa = os.environ.get("HT_JWT_SECRET")
    if khoa:
        if len(khoa.encode("utf-8")) < 32:
            # HS256 cần khoá từ 32 byte (RFC 7518 §3.2); khoá ngắn thì token dễ bị dò
            raise RuntimeError("HT_JWT_SECRET phải dài ít nhất 32 ký tự. Tạo khoá: "
                               "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
        return khoa
    if _khoa_tam is None:
        _khoa_tam = secrets.token_urlsafe(48)
        _log.warning("Chưa đặt HT_JWT_SECRET trong .env: dùng khoá tạm, khởi động lại là phải đăng nhập lại.")
    return _khoa_tam


def jwt_het_han_gio() -> float:
    return float(os.environ.get("HT_JWT_HET_HAN_GIO", "8"))


def smtp() -> dict:
    """Thông số gửi email (tác vụ gửi hàng đợi dùng)."""
    return {
        "host": os.environ.get("HT_SMTP_HOST", "smtp.gmail.com"),
        "port": int(os.environ.get("HT_SMTP_PORT", "587")),
        "user": os.environ.get("HT_SMTP_USER", ""),
        "mat_khau": os.environ.get("HT_SMTP_APP_PASSWORD", ""),
        "tu": os.environ.get("HT_EMAIL_TU") or os.environ.get("HT_SMTP_USER", ""),
        # Tên hiện ở ô người gửi; Gmail lấy từ dòng From, không lấy tên tài khoản Google
        "ten_tu": os.environ.get("HT_EMAIL_TEN", "Lighthouse DLU"),
    }


def _bat(ten_bien: str) -> bool:
    return os.environ.get(ten_bien, "").strip() == "1"


def cho_nhap_tay() -> bool:
    """Luồng cũ (tự đăng ký, nhập điểm tay, nhắc nhập điểm). Mặc định TẮT vì dữ liệu
    đã đồng bộ từ trường; đặt HT_CHO_NHAP_TAY=1 để bật lại."""
    return _bat("HT_CHO_NHAP_TAY")


def mat_khau_mac_dinh() -> str:
    """Mật khẩu chung của tài khoản sinh viên tạo từ dữ liệu API (bản thử nghiệm)."""
    return os.environ.get("HT_MAT_KHAU_MAC_DINH") or "123"


def noi_nhan_email(den: str) -> str:
    """Địa chỉ thật sự nhận email. Địa chỉ mssv@dlu.edu.vn do hệ thống tự ghép, có thể
    trùng người thật, nên mặc định MỌI email chuyển về hộp thư thử nghiệm
    (HT_EMAIL_THU_NGHIEM, bỏ trống thì hộp thư gửi HT_SMTP_USER). Chỉ gửi đúng
    người nhận khi đặt HT_EMAIL_GUI_THAT=1."""
    if _bat("HT_EMAIL_GUI_THAT"):
        return den
    return os.environ.get("HT_EMAIL_THU_NGHIEM") or os.environ.get("HT_SMTP_USER", "")


def file_moc_hoc_ky() -> str:
    duong_dan = os.environ.get("HT_MOC_HOC_KY", "config/moc_hoc_ky.json")
    return duong_dan if os.path.isabs(duong_dan) else os.path.join(THU_MUC_GOC, duong_dan)
