"""API của hệ thống cảnh báo sớm (SPEC §12.4).

Chạy (từ thư mục gốc dự án, ĐÚNG 1 worker vì tác vụ định kỳ chạy chung tiến trình):
    python -m uvicorn api.main:app --port 8000
Tài liệu API tự sinh: http://localhost:8000/docs (thử trực tiếp được, như Postman).

Endpoint chỉ nhận / trả dữ liệu; logic ở dich_vu/. Đăng nhập trả token JWT;
các API còn lại gửi kèm header "Authorization: Bearer <token>".
"""

from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from db import ket_noi
from db import repo_canh_bao as repo
from db import repo_sinh_vien
from dich_vu import (LoiDaTat, LoiNghiepVu, cau_hinh, du_doan, du_lieu, hoc_tap, tai_khoan,
                     tac_vu_canh_bao, thong_bao)
import mo_hinh_api


@asynccontextmanager
async def vong_doi(app: FastAPI):
    scheduler = tac_vu_canh_bao.tao_scheduler()
    scheduler.start()
    app.state.scheduler = scheduler
    try:
        yield
    finally:
        scheduler.shutdown(wait=True)


def gui_email_ngay():
    """Cho tác vụ gửi hàng đợi chạy ngay thay vì chờ tới lượt 5 phút. Dùng đúng
    job đó (max_instances=1) nên không có hai lượt gửi cùng lúc, không gửi trùng."""
    scheduler = getattr(app.state, "scheduler", None)
    job = scheduler.get_job("gui_hang_doi_email") if scheduler else None
    if job is not None:
        job.modify(next_run_time=datetime.now(scheduler.timezone))


app = FastAPI(title="Hệ thống cảnh báo sớm nguy cơ học tập", version="0.1.0", lifespan=vong_doi)
_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/dang-nhap")


@app.exception_handler(LoiNghiepVu)
async def _loi_nghiep_vu(request: Request, loi: LoiNghiepVu):
    headers = {"WWW-Authenticate": "Bearer"} if loi.ma_http == 401 else None
    return JSONResponse(status_code=loi.ma_http, headers=headers,
                        content={"detail": loi.thong_bao, "loi": loi.chi_tiet})


def nguoi_dung(token: str = Depends(_oauth2)) -> int:
    """user_id của người gửi token; sai / hết hạn -> 401."""
    return tai_khoan.user_id_tu_token(token)


def nhap_tay():
    """Chặn các API của luồng nhập tay khi cấu hình đang tắt."""
    if not cau_hinh.cho_nhap_tay():
        raise LoiDaTat("Chức năng nhập tay đang tắt: dữ liệu được đồng bộ từ trường.")


NHAP_TAY = [Depends(nhap_tay)]


# --- Dữ liệu vào ----------------------------------------------------------------
class DangKy(BaseModel):
    email: str
    mat_khau: str
    ho_ten: str


class CapNhatToi(BaseModel):
    nhan_email: bool


class DoiMatKhau(BaseModel):
    mat_khau_cu: str
    mat_khau_moi: str


class XacNhanMatKhau(BaseModel):
    mat_khau: str


class VanBan(BaseModel):
    van_ban: str = Field(description="Toàn bộ chữ trang Xem điểm (Ctrl+A, Ctrl+C)")


class LanCapNhat(BaseModel):
    nguon: Literal["cong_thong_tin", "nhap_tay"] = "cong_thong_tin"
    thong_tin: dict = Field(default_factory=dict, description="nam_nhap_hoc, nganh, he_dao_tao")
    hoc_ky: list[dict] = Field(description="Các học kỳ đã có điểm, cột như /du-lieu/doc trả về")
    mon: list[dict] = Field(default_factory=list, description="Các môn đang học")
    muc_vang: str | None = Field(None, description="Lựa chọn mức vắng của form, ghi vào học kỳ gần nhất")
    hoc_phi: str | None = Field(None, description="Lựa chọn tình trạng học phí, ghi vào học kỳ gần nhất")


class HenNhac(BaseModel):
    so_ngay: Literal[7, 14]


class KeHoach(BaseModel):
    ma_mon: list[str] = Field(max_length=100, description="Mã các môn định đăng ký")


# --- Tài khoản ------------------------------------------------------------------
@app.post("/auth/dang-ky", status_code=201, tags=["Tài khoản"], dependencies=NHAP_TAY)
def dang_ky(than: DangKy):
    return tai_khoan.dang_ky(than.email, than.mat_khau, than.ho_ten)


@app.post("/auth/dang-nhap", tags=["Tài khoản"])
def dang_nhap(form: OAuth2PasswordRequestForm = Depends()):
    """Form chuẩn OAuth2: username = MSSV (hoặc email), password = mật khẩu."""
    return {"access_token": tai_khoan.dang_nhap(form.username, form.password), "token_type": "bearer"}


@app.get("/toi", tags=["Tài khoản"])
def toi(user_id: int = Depends(nguoi_dung)):
    return repo.ho_so_canh_bao(user_id)


@app.patch("/toi", tags=["Tài khoản"])
def sua_toi(than: CapNhatToi, user_id: int = Depends(nguoi_dung)):
    repo.dat_nhan_email(user_id, than.nhan_email)
    return repo.ho_so_canh_bao(user_id)


@app.post("/toi/doi-mat-khau", status_code=204, tags=["Tài khoản"])
def doi_mat_khau(than: DoiMatKhau, user_id: int = Depends(nguoi_dung)):
    """Sai mật khẩu hiện tại / mật khẩu mới ngắn hoặc trùng cũ -> 422."""
    tai_khoan.doi_mat_khau(user_id, than.mat_khau_cu, than.mat_khau_moi)


@app.delete("/toi", status_code=204, tags=["Tài khoản"])
def xoa_tai_khoan(than: XacNhanMatKhau, user_id: int = Depends(nguoi_dung)):
    """Xoá tài khoản và toàn bộ dữ liệu; cần nhập lại mật khẩu (sai -> 422)."""
    tai_khoan.xoa_tai_khoan(user_id, than.mat_khau)


# --- Dữ liệu học tập ------------------------------------------------------------
@app.post("/du-lieu/doc", tags=["Dữ liệu"], dependencies=NHAP_TAY)
def doc_du_lieu(than: VanBan, user_id: int = Depends(nguoi_dung)):
    """Đọc văn bản trang Xem điểm để XEM TRƯỚC; không lưu gì."""
    return du_lieu.xem_truoc(than.van_ban)


@app.get("/du-lieu/lua-chon", tags=["Dữ liệu"])
def lua_chon_du_lieu():
    """Các lựa chọn hợp lệ của muc_vang, hoc_phi, vang_lt, vang_th (không cần đăng nhập)."""
    return du_lieu.lua_chon()


@app.post("/du-lieu", status_code=201, tags=["Dữ liệu"], dependencies=NHAP_TAY)
def luu_du_lieu(than: LanCapNhat, user_id: int = Depends(nguoi_dung)):
    lcn_id = du_lieu.luu(user_id, than.nguon, than.thong_tin, than.hoc_ky, than.mon,
                         than.muc_vang, than.hoc_phi)
    return {"lan_cap_nhat_id": lcn_id}


@app.get("/du-lieu/moi-nhat", tags=["Dữ liệu"])
def du_lieu_moi_nhat(user_id: int = Depends(nguoi_dung)):
    moi = repo.lan_cap_nhat_moi_nhat(user_id)
    if moi is None:
        return None
    return {**moi, "bang_hoc_ky": du_lieu.ve_json(moi["bang_hoc_ky"]),
            "bang_mon": du_lieu.ve_json(moi["bang_mon"])}


@app.get("/diem", tags=["Dữ liệu"])
def xem_diem(user_id: int = Depends(nguoi_dung)):
    """Điểm từng học phần do trường cập nhật, kèm trạng thái; kỳ cũ trước."""
    return hoc_tap.bang_diem(user_id)


@app.get("/quyet-dinh", tags=["Dữ liệu"])
def xem_quyet_dinh(user_id: int = Depends(nguoi_dung)):
    """Các quyết định cảnh báo học vụ của trường, theo học kỳ bị xét."""
    return repo_sinh_vien.quyet_dinh(user_id)


@app.get("/ke-hoach", tags=["Kế hoạch học tập"])
def xem_ke_hoach(user_id: int = Depends(nguoi_dung)):
    return hoc_tap.ke_hoach(user_id)


@app.put("/ke-hoach", tags=["Kế hoạch học tập"])
def luu_ke_hoach(than: KeHoach, user_id: int = Depends(nguoi_dung)):
    """Ghi đè kế hoạch của học kỳ tới; môn ngoài danh sách gợi ý -> 422."""
    return hoc_tap.luu_ke_hoach(user_id, than.ma_mon)


# --- Dự đoán --------------------------------------------------------------------
@app.post("/du-doan", tags=["Dự đoán"], dependencies=NHAP_TAY)
def chay_du_doan(user_id: int = Depends(nguoi_dung)):
    """Dự đoán trên lần cập nhật mới nhất, lưu, xếp email cảnh báo nếu cần
    (có email cảnh báo thì gửi ngay, không chờ lượt gửi hàng đợi kế tiếp)."""
    ket_qua = du_doan.chay(user_id)
    if ket_qua.get("email_canh_bao"):
        gui_email_ngay()
    return ket_qua


@app.get("/ket-qua/moi-nhat", tags=["Dự đoán"])
def ket_qua_moi_nhat(user_id: int = Depends(nguoi_dung)):
    return repo.ket_qua_moi_nhat(user_id)


@app.get("/ket-qua/lich-su", tags=["Dự đoán"])
def lich_su_ket_qua(muc_tieu: Literal["canh_bao", "thoi_hoc"] = "canh_bao", gioi_han: int = 20,
                    user_id: int = Depends(nguoi_dung)):
    return repo.lich_su_du_doan(user_id, muc_tieu, min(max(gioi_han, 1), 100))


# --- Nhắc và email ----------------------------------------------------------------
@app.post("/hen-nhac", status_code=201, tags=["Email"], dependencies=NHAP_TAY)
def hen_nhac(than: HenNhac, user_id: int = Depends(nguoi_dung)):
    return {"email_id": thong_bao.hen_nhac(user_id, than.so_ngay)}


@app.get("/email/lich-su", tags=["Email"])
def lich_su_email(gioi_han: int = 50, user_id: int = Depends(nguoi_dung)):
    return repo.lich_su_email(user_id, min(max(gioi_han, 1), 200))


# --- Hệ thống -------------------------------------------------------------------
@app.get("/cau-hinh", tags=["Hệ thống"])
def xem_cau_hinh():
    """Cho giao diện biết phần nào đang bật (không cần đăng nhập)."""
    return {"cho_nhap_tay": cau_hinh.cho_nhap_tay()}


@app.get("/suc-khoe", tags=["Hệ thống"])
def suc_khoe():
    """Trạng thái API, CSDL và mô hình đang dùng."""
    trang_thai = {"api": "ok"}
    try:
        trang_thai["csdl"] = ket_noi.kiem_tra()
    except Exception as loi:                       # báo lỗi rõ thay vì 500
        trang_thai["csdl"] = f"lỗi: {type(loi).__name__}"
    mo_hinh = {}
    for muc_tieu in ("canh_bao", "truot_mon"):
        try:
            goi = du_doan.goi_mo_hinh(muc_tieu) if cau_hinh.cho_nhap_tay() else mo_hinh_api.tai(muc_tieu)
            mo_hinh[muc_tieu] = {"phuong_phap": goi["phuong_phap"], "thoi_diem_train": goi["thoi_diem"]}
        except (LoiNghiepVu, FileNotFoundError) as loi:
            mo_hinh[muc_tieu] = str(loi)
    trang_thai["mo_hinh"] = mo_hinh
    return trang_thai
