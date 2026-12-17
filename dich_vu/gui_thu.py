"""Gửi thử email cảnh báo của một sinh viên đang ở mức nguy cơ cao, dùng khi trình bày.

Email soạn từ dự đoán hiện có, đi đúng đường SMTP thật và hiện ở trang "Tài khoản
và email" của sinh viên đó. Nơi nhận theo cau_hinh.noi_nhan_email(): mặc định là
hộp thư thử nghiệm, không phải địa chỉ sinh viên.

Chạy:  python -m dich_vu.gui_thu 2347C038
"""

import sys

from db import repo_canh_bao as repo
from db import repo_sinh_vien
from dich_vu import LoiDuLieu, cau_hinh, tac_vu_canh_bao, thong_bao


def gui_thu(mssv: str) -> str:
    """Gửi một email, trả về câu thông báo kết quả."""
    mssv = mssv.strip().upper()
    user_id = repo_sinh_vien.id_theo_mssv().get(mssv)
    if user_id is None:
        raise LoiDuLieu(f"Không có sinh viên {mssv}.")
    ket_qua = repo.ket_qua_moi_nhat(user_id)
    if not ket_qua or ket_qua["canh_bao"]["muc_nguy_co"] != "cao":
        raise LoiDuLieu(f"Sinh viên {mssv} không ở mức nguy cơ cao nên không có email cảnh báo.")
    ho_so = repo.ho_so_canh_bao(user_id)
    if not ho_so["nhan_email"]:
        raise LoiDuLieu(f"Sinh viên {mssv} đã tắt nhận email.")
    den = ho_so["email"]
    tieu_de, noi_dung = thong_bao.soan_email_canh_bao(f"sinh viên {mssv}", ket_qua)
    email_id = repo.them_email(user_id, "canh_bao", tieu_de, noi_dung, du_doan_id=ket_qua["canh_bao"]["id"])
    if tac_vu_canh_bao.gui_mot_email({"id": email_id, "den": den, "tieu_de": tieu_de, "noi_dung": noi_dung}):
        return f"Đã gửi email cảnh báo của {mssv} tới {cau_hinh.noi_nhan_email(den)}."
    return "Gửi không được, xem lỗi ở trên. Hệ thống sẽ tự thử lại khi API đang chạy."


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("Cách dùng: python -m dich_vu.gui_thu <MSSV>")
    try:
        print(gui_thu(sys.argv[1]))
    except LoiDuLieu as loi:
        raise SystemExit(str(loi))
