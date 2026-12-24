"""Đọc và ghi dữ liệu đồng bộ từ API của trường (db/nang_cap_api.sql).

Chỉ chứa phần riêng của nguồn API: tài khoản theo MSSV, điểm từng học phần,
quyết định cảnh báo, chương trình đào tạo, kế hoạch học tập. Các lần cập nhật, dự đoán và email dùng chung
db/repo_canh_bao.py.
"""

from decimal import Decimal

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


# --- Điểm từng học phần, quyết định, chương trình --------------------------------
def _dong(cau_lenh: str, **tham_so) -> list[dict]:
    """Chạy một câu SELECT, trả về list dict; DECIMAL đổi thành float."""
    with engine().connect() as cn:
        return [{k: float(v) if isinstance(v, Decimal) else v for k, v in r.items()}
                for r in cn.execute(text(cau_lenh), tham_so).mappings()]


def diem_mon(user_id: int) -> list[dict]:
    """Mọi học phần có tín chỉ, kỳ cũ trước; nam_bat_dau None là môn được công nhận."""
    return _dong("""
        SELECT nam_bat_dau, hoc_ky, ma_mon, ten_mon, so_tc, diem_10, diem_4, diem_chu, tinh_dtb
        FROM dbo.diem_mon WHERE user_id = :u AND so_tc > 0
        ORDER BY nam_bat_dau, hoc_ky, ten_mon""", u=user_id)


def quyet_dinh(user_id: int) -> list[dict]:
    """Các quyết định cảnh báo học vụ, theo học kỳ bị xét, kỳ cũ trước."""
    return _dong("""
        SELECT nam_bat_dau, hoc_ky, noi_dung, ngay_ky FROM dbo.quyet_dinh_canh_bao
        WHERE user_id = :u ORDER BY nam_bat_dau, hoc_ky""", u=user_id)


def ky_co_diem_gan_nhat() -> tuple[int, int] | None:
    """(năm bắt đầu, học kỳ) mới nhất trường đã có điểm, tính trên mọi sinh viên."""
    r = _dong("""
        SELECT TOP 1 hk.nam_bat_dau, hk.hoc_ky
        FROM dbo.hoc_ky_tong_ket hk JOIN dbo.lan_cap_nhat l ON l.id = hk.lan_cap_nhat_id
        WHERE l.nguon = 'api' ORDER BY hk.nam_bat_dau DESC, hk.hoc_ky DESC""")
    return (r[0]["nam_bat_dau"], r[0]["hoc_ky"]) if r else None


def thay_chuong_trinh(cac_mon: list[dict]) -> None:
    with engine().begin() as cn:
        cn.execute(text("DELETE FROM dbo.chuong_trinh"))
        if cac_mon:
            cn.execute(text("""
                INSERT INTO dbo.chuong_trinh (nganh, ma_mon, ten_mon, so_tc, hoc_ky_ct, bat_buoc)
                VALUES (:nganh, :ma_mon, :ten_mon, :so_tc, :hoc_ky_ct, :bat_buoc)"""), cac_mon)


def chuong_trinh(nganh: str) -> list[dict]:
    """Học phần của chương trình `nganh`, gồm cả phần chung ở mã gốc (CQ23CT-PM + CQ23CT)."""
    return _dong("""
        SELECT ma_mon, ten_mon, so_tc, hoc_ky_ct, bat_buoc FROM dbo.chuong_trinh
        WHERE nganh IN (:n, :goc) ORDER BY hoc_ky_ct, ten_mon""", n=nganh, goc=nganh.split("-")[0])


# --- Kế hoạch học tập --------------------------------------------------------------
def ke_hoach(user_id: int, nam_bat_dau: int, hoc_ky: int) -> dict | None:
    """{"thoi_diem", "ma_mon": set} của kế hoạch đã lưu; chưa lưu thì None."""
    with engine().connect() as cn:
        r = cn.execute(text("""
            SELECT id, thoi_diem FROM dbo.ke_hoach
            WHERE user_id = :u AND nam_bat_dau = :n AND hoc_ky = :k"""),
            {"u": user_id, "n": nam_bat_dau, "k": hoc_ky}).mappings().one_or_none()
        if r is None:
            return None
        ma = cn.execute(text("SELECT ma_mon FROM dbo.ke_hoach_mon WHERE ke_hoach_id = :id"), {"id": r["id"]})
        return {"thoi_diem": r["thoi_diem"], "ma_mon": set(ma.scalars())}


def luu_ke_hoach(user_id: int, nam_bat_dau: int, hoc_ky: int, ma_mon: list[str]) -> None:
    """Ghi đè kế hoạch của học kỳ đó."""
    khoa = {"u": user_id, "n": nam_bat_dau, "k": hoc_ky}
    with engine().begin() as cn:
        cn.execute(text("DELETE FROM dbo.ke_hoach WHERE user_id = :u AND nam_bat_dau = :n AND hoc_ky = :k"), khoa)
        id_ = cn.execute(text("""
            INSERT INTO dbo.ke_hoach (user_id, nam_bat_dau, hoc_ky) OUTPUT INSERTED.id
            VALUES (:u, :n, :k)"""), khoa).scalar_one()
        if ma_mon:
            cn.execute(text("INSERT INTO dbo.ke_hoach_mon (ke_hoach_id, ma_mon) VALUES (:id, :m)"),
                       [{"id": id_, "m": m} for m in ma_mon])
