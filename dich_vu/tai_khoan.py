"""Đăng ký, đăng nhập và token JWT (SPEC §12.4).

Mật khẩu băm bằng bcrypt như giao diện cũ (db/bao_mat.py). Token ký HS256,
chứa user_id ở "sub", hết hạn sau HT_JWT_HET_HAN_GIO giờ.
"""

import re
from datetime import datetime, timedelta, timezone

import jwt

from db import bao_mat
from db import repo_canh_bao as repo
from db import repo_sinh_vien
from dich_vu import LoiDuLieu, LoiTrung, LoiXacThuc, cau_hinh

MAT_KHAU_TOI_THIEU = 8
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def dang_ky(email: str, mat_khau: str, ho_ten: str) -> dict:
    """Tạo tài khoản, trả về hồ sơ. Email sai / mật khẩu ngắn -> LoiDuLieu; trùng -> LoiTrung."""
    email, ho_ten = email.strip(), ho_ten.strip()
    loi = []
    if not _EMAIL.match(email):
        loi.append("Email không hợp lệ.")
    if len(mat_khau) < MAT_KHAU_TOI_THIEU:
        loi.append(f"Mật khẩu cần ít nhất {MAT_KHAU_TOI_THIEU} ký tự.")
    if not ho_ten:
        loi.append("Chưa nhập họ tên.")
    if loi:
        raise LoiDuLieu("Thông tin đăng ký chưa hợp lệ.", loi)
    try:
        user_id = repo.tao_tai_khoan_moi(email, bao_mat.bam(mat_khau), ho_ten)
    except ValueError as e:
        raise LoiTrung("Email này đã được đăng ký.") from e
    return repo.ho_so_canh_bao(user_id)


def dang_nhap(ten: str, mat_khau: str) -> str:
    """Trả về token JWT. `ten` là MSSV, hoặc email với tài khoản tự đăng ký. Sai tên hay
    sai mật khẩu đều báo cùng một câu (không lộ MSSV / email nào có tài khoản)."""
    tk = repo_sinh_vien.tai_khoan_theo_mssv(ten) or repo.tai_khoan_theo_email(ten)
    if tk is None or not bao_mat.kiem_tra(mat_khau, tk["mat_khau_hash"]):
        ten_o = "Email" if cau_hinh.cho_nhap_tay() else "Mã số sinh viên"     # đúng tên ô trên màn đăng nhập
        raise LoiXacThuc(f"{ten_o} hoặc mật khẩu không đúng.")
    het_han = datetime.now(timezone.utc) + timedelta(hours=cau_hinh.jwt_het_han_gio())
    return jwt.encode({"sub": str(tk["id"]), "exp": het_han}, cau_hinh.jwt_secret(), algorithm="HS256")


def _kiem_mat_khau_hien_tai(user_id: int, mat_khau: str) -> None:
    """Sai mật khẩu hiện tại -> LoiDuLieu (422, không phải 401: phiên đăng nhập vẫn hợp lệ)."""
    chuoi_bam = repo.mat_khau_hash(user_id)
    if not chuoi_bam or not bao_mat.kiem_tra(mat_khau, chuoi_bam):
        raise LoiDuLieu("Mật khẩu hiện tại không đúng.")


def doi_mat_khau(user_id: int, mat_khau_cu: str, mat_khau_moi: str) -> None:
    """Đổi mật khẩu khi nhập đúng mật khẩu hiện tại; mới phải đủ dài và khác cũ.
    Token đang dùng vẫn còn hạn đến khi hết giờ (JWT không thu hồi được)."""
    _kiem_mat_khau_hien_tai(user_id, mat_khau_cu)
    if len(mat_khau_moi) < MAT_KHAU_TOI_THIEU:
        raise LoiDuLieu(f"Mật khẩu mới cần ít nhất {MAT_KHAU_TOI_THIEU} ký tự.")
    if mat_khau_moi == mat_khau_cu:
        raise LoiDuLieu("Mật khẩu mới phải khác mật khẩu hiện tại.")
    repo.doi_mat_khau(user_id, bao_mat.bam(mat_khau_moi))


def xoa_tai_khoan(user_id: int, mat_khau: str) -> None:
    """Xoá tài khoản và toàn bộ dữ liệu (lần cập nhật, dự đoán, email) khi nhập đúng
    mật khẩu. Sau đó mọi token của tài khoản này bị từ chối (user_id_tu_token)."""
    _kiem_mat_khau_hien_tai(user_id, mat_khau)
    repo.xoa_tai_khoan(user_id)


def user_id_tu_token(token: str) -> int:
    """Kiểm token, trả về user_id. Hết hạn / sai chữ ký / tài khoản đã xoá -> LoiXacThuc."""
    try:
        user_id = int(jwt.decode(token, cau_hinh.jwt_secret(), algorithms=["HS256"])["sub"])
    except jwt.ExpiredSignatureError as e:
        raise LoiXacThuc("Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.") from e
    except (jwt.InvalidTokenError, KeyError, ValueError) as e:
        raise LoiXacThuc("Token không hợp lệ.") from e
    if repo.ho_so_canh_bao(user_id) is None:
        raise LoiXacThuc("Tài khoản không còn tồn tại.")
    return user_id
