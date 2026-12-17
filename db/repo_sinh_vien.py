"""Đọc và ghi dữ liệu đồng bộ từ API của trường (db/nang_cap_api.sql).

Chỉ chứa phần riêng của nguồn API: tài khoản theo MSSV, điểm từng học phần,
quyết định cảnh báo. Các lần cập nhật, dự đoán và email dùng chung
db/repo_canh_bao.py.
"""

from sqlalchemy import text

from db.ket_noi import engine


def tai_khoan_theo_mssv(mssv: str) -> dict | None:
    """Dùng cho đăng nhập: {"id", "mat_khau_hash"}; không có thì None. Không phân biệt hoa thường."""
    with engine().connect() as cn:
        r = cn.execute(text("SELECT id, mat_khau_hash FROM dbo.nguoi_dung WHERE mssv = :m"),
                       {"m": mssv.strip()}).mappings().one_or_none()
    return dict(r) if r else None


def id_theo_mssv() -> dict[str, int]:
    """{mssv: user_id} của mọi tài khoản sinh viên."""
    with engine().connect() as cn:
        return dict(cn.execute(text(
            "SELECT mssv, id FROM dbo.nguoi_dung WHERE mssv IS NOT NULL")).tuples().all())


def them_tai_khoan(cac_sv: list[dict]) -> None:
    """Thêm tài khoản: mỗi dict có mssv, lop, email, ho_ten, mat_khau_hash."""
    if not cac_sv:
        return
    with engine().begin() as cn:
        cn.execute(text("""
            INSERT INTO dbo.nguoi_dung (mssv, lop, email, ho_ten, mat_khau_hash)
            VALUES (:mssv, :lop, :email, :ho_ten, :mat_khau_hash)
        """), cac_sv)


def thay_diem_va_quyet_dinh(diem_mon: list[dict], quyet_dinh: list[dict]) -> None:
    """Thay toàn bộ điểm học phần và quyết định của các tài khoản MSSV, trong một giao dịch."""
    with engine().begin() as cn:
        for bang in ("diem_mon", "quyet_dinh_canh_bao"):
            cn.execute(text(f"DELETE b FROM dbo.{bang} b JOIN dbo.nguoi_dung u ON u.id = b.user_id "
                            "WHERE u.mssv IS NOT NULL"))
        if diem_mon:
            cn.execute(text("""
                INSERT INTO dbo.diem_mon (user_id, nam_bat_dau, hoc_ky, ma_mon, ten_mon, so_tc,
                                          diem_10, diem_4, diem_chu, tinh_dtb)
                VALUES (:user_id, :nam_bat_dau, :hoc_ky, :ma_mon, :ten_mon, :so_tc,
                        :diem_10, :diem_4, :diem_chu, :tinh_dtb)
            """), diem_mon)
        if quyet_dinh:
            cn.execute(text("""
                INSERT INTO dbo.quyet_dinh_canh_bao (user_id, nam_bat_dau, hoc_ky, noi_dung, ngay_ky)
                VALUES (:user_id, :nam_bat_dau, :hoc_ky, :noi_dung, :ngay_ky)
            """), quyet_dinh)


def tinh_trang_dong_bo() -> dict[int, dict]:
    """{user_id: {"lcn_id", "dau_van", "phien_ban"}} của lần cập nhật nguồn 'api' mới nhất;
    phien_ban = các phiên bản mô hình của lượt dự đoán mới nhất trên lần đó (set, có thể rỗng)."""
    with engine().connect() as cn:
        ket_qua = {r["user_id"]: {"lcn_id": r["id"], "dau_van": r["dau_van"], "phien_ban": set()}
                   for r in cn.execute(text("""
            SELECT user_id, id, dau_van FROM (
                SELECT user_id, id, dau_van,
                       ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY thoi_diem DESC, id DESC) AS rn
                FROM dbo.lan_cap_nhat WHERE nguon = 'api') x
            WHERE rn = 1""")).mappings()}
        theo_lcn = {v["lcn_id"]: v for v in ket_qua.values()}
        for lcn, phien_ban in cn.execute(text("""
            SELECT DISTINCT d.lan_cap_nhat_id, d.phien_ban_mo_hinh
            FROM dbo.du_doan d
            JOIN (SELECT lan_cap_nhat_id, MAX(thoi_diem) AS td FROM dbo.du_doan GROUP BY lan_cap_nhat_id) m
              ON m.lan_cap_nhat_id = d.lan_cap_nhat_id AND m.td = d.thoi_diem""")):
            if lcn in theo_lcn:
                theo_lcn[lcn]["phien_ban"].add(phien_ban)
    return ket_qua


def ghi_dau_van(lan_cap_nhat_id: int, dau_van: str) -> None:
    with engine().begin() as cn:
        cn.execute(text("UPDATE dbo.lan_cap_nhat SET dau_van = :dv WHERE id = :id"),
                   {"dv": dau_van, "id": lan_cap_nhat_id})
