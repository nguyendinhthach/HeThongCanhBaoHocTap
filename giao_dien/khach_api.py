"""Gọi API của hệ thống (SPEC §12.2, phương án A): giao diện chỉ đi qua HTTP,
không import ml/ hay db/.

Địa chỉ API lấy từ biến môi trường HT_API_URL (mặc định http://localhost:8000).
Test thay client bằng fastapi.testclient.TestClient (cũng là httpx.Client) qua
dat_client(), nên giao diện được kiểm thử với API thật mà không cần mở cổng.
"""

import os

import httpx

URL_API = os.environ.get("HT_API_URL", "http://localhost:8000")
_client = None


class LoiApi(Exception):
    """Lỗi trả về từ API, đã chuyển thành câu tiếng Việt để hiện cho người dùng."""

    def __init__(self, thong_bao, chi_tiet=None, ma_http=None):
        super().__init__(thong_bao)
        self.thong_bao = thong_bao
        self.chi_tiet = chi_tiet or []
        self.ma_http = ma_http


def dat_client(client):
    global _client
    _client = client


def _client_hien_tai():
    global _client
    if _client is None:
        _client = httpx.Client(base_url=URL_API, timeout=120)
    return _client


def _goi(phuong_thuc, duong_dan, token=None, **tham_so):
    dau = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        r = _client_hien_tai().request(phuong_thuc, duong_dan, headers=dau, **tham_so)
    except httpx.HTTPError as loi:
        raise LoiApi(f"Không kết nối được máy chủ API ({URL_API}). Hãy chạy: "
                     "python -m uvicorn api.main:app --port 8000") from loi
    if r.status_code >= 400:
        try:
            than = r.json()
        except ValueError:
            than = {}
        chi_tiet = than.get("detail")
        if isinstance(chi_tiet, list):                       # lỗi kiểm tra dạng dữ liệu của FastAPI
            raise LoiApi("Dữ liệu gửi lên không đúng dạng.",
                         [d.get("msg", str(d)) for d in chi_tiet], r.status_code)
        raise LoiApi(chi_tiet or f"Máy chủ báo lỗi ({r.status_code}).", than.get("loi", []), r.status_code)
    return r.json() if r.content else None


# --- Tài khoản ------------------------------------------------------------------
def dang_ky(email, mat_khau, ho_ten):
    return _goi("POST", "/auth/dang-ky", json={"email": email, "mat_khau": mat_khau, "ho_ten": ho_ten})


def dang_nhap(ten, mat_khau):
    """Trả về token. `ten` là MSSV (hoặc email với tài khoản tự đăng ký)."""
    return _goi("POST", "/auth/dang-nhap", data={"username": ten, "password": mat_khau})["access_token"]


def toi(token):
    return _goi("GET", "/toi", token)


def dat_nhan_email(token, bat):
    return _goi("PATCH", "/toi", token, json={"nhan_email": bool(bat)})


def doi_mat_khau(token, mat_khau_cu, mat_khau_moi):
    return _goi("POST", "/toi/doi-mat-khau", token, json={"mat_khau_cu": mat_khau_cu, "mat_khau_moi": mat_khau_moi})


def xoa_tai_khoan(token, mat_khau):
    return _goi("DELETE", "/toi", token, json={"mat_khau": mat_khau})


# --- Dữ liệu và dự đoán ---------------------------------------------------------
def suc_khoe():
    """Trạng thái API, CSDL và mô hình đang dùng (phương pháp, thời điểm train)."""
    return _goi("GET", "/suc-khoe")


def cau_hinh():
    """{"cho_nhap_tay": bool}"""
    return _goi("GET", "/cau-hinh")


def lua_chon():
    return _goi("GET", "/du-lieu/lua-chon")


def doc_du_lieu(token, van_ban):
    return _goi("POST", "/du-lieu/doc", token, json={"van_ban": van_ban})


def luu_du_lieu(token, thong_tin, hoc_ky, mon, muc_vang=None, hoc_phi=None, nguon="cong_thong_tin"):
    return _goi("POST", "/du-lieu", token, json={
        "nguon": nguon, "thong_tin": thong_tin, "hoc_ky": hoc_ky, "mon": mon,
        "muc_vang": muc_vang, "hoc_phi": hoc_phi})


def du_lieu_moi_nhat(token):
    return _goi("GET", "/du-lieu/moi-nhat", token)


def diem(token):
    return _goi("GET", "/diem", token)


def quyet_dinh(token):
    return _goi("GET", "/quyet-dinh", token)


def ke_hoach(token):
    return _goi("GET", "/ke-hoach", token)


def luu_ke_hoach(token, ma_mon):
    return _goi("PUT", "/ke-hoach", token, json={"ma_mon": list(ma_mon)})


def du_doan(token):
    return _goi("POST", "/du-doan", token)


def ket_qua_moi_nhat(token):
    return _goi("GET", "/ket-qua/moi-nhat", token)


def lich_su_ket_qua(token, gioi_han=20):
    return _goi("GET", "/ket-qua/lich-su", token, params={"muc_tieu": "canh_bao", "gioi_han": gioi_han})


# --- Nhắc và email ----------------------------------------------------------------
def hen_nhac(token, so_ngay):
    return _goi("POST", "/hen-nhac", token, json={"so_ngay": so_ngay})


def lich_su_email(token, gioi_han=50):
    return _goi("GET", "/email/lich-su", token, params={"gioi_han": gioi_han})
