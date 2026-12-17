"""
Mô hình cảnh báo học vụ kỳ sau trên dữ liệu API: huấn luyện, lưu, dự đoán.

Phương pháp: Logistic Regression, chọn theo cross-validation trong phần train
của so_sanh_api.py. Bản dùng thật khác bản trong bảng so sánh ở một điểm: chỉ
giữ 6 trong 14 đặc trưng. 14 đặc trưng trùng thông tin nhau (đa cộng tuyến)
làm hệ số bị ngược chiều, vd "tín chỉ tích luỹ càng nhiều càng nguy cơ", nên
lý do đưa cho sinh viên sẽ vô lý. Bộ 6 có PR-AUC cross-validation tương đương
và mọi hệ số đúng chiều; CHIEU_DUNG bắt buộc điều đó mỗi lần train lại.

Chạy:  python ml/mo_hinh_api.py     # chấm lại trên kỳ test, train toàn bộ, lưu, dự đoán kỳ đang học
"""

import os
import sys
from datetime import datetime

import joblib
import pandas as pd

import dac_trung_api
import danh_gia
import giai_thich
import logistic_regression
from mo_hinh_cuoi import THU_MUC_MO_HINH, TI_LE_TRUNG_BINH, muc_nguy_co


TEN_FILE = "canh_bao_api.joblib"
KY_TEST = 8                  # HK2 2025-2026, như so_sanh_api.py

# Đặc trưng -> chiều đúng của hệ số: -1 = càng cao càng an toàn, +1 = càng cao càng nguy cơ
CHIEU_DUNG = {"dtb_hk": -1, "dtb_tl": -1, "tc_hk": -1, "drl": -1, "no_tc": 1, "so_lan_truot_tong": 1}
COT = list(CHIEU_DUNG)
# Chỉ thử các mức co hệ số mạnh: C lớn làm hệ số của các cột tương quan đảo dấu
LUOI_THAM_SO = {"C": [0.003, 0.01, 0.03, 0.1]}


def _lay_X(bang):
    return bang[COT].astype(float).round(2)


def _train(X, y, nhom):
    """(mô hình, cấu hình, ngưỡng F2); báo lỗi nếu có hệ số ngược chiều."""
    cau_hinh, nguong = danh_gia.chon_cau_hinh(logistic_regression.tao_mo_hinh, LUOI_THAM_SO, X, y, nhom)
    mo_hinh = logistic_regression.tao_mo_hinh(**cau_hinh).fit(X, y)
    nguoc = [c for c, w in zip(COT, mo_hinh[-1].coef_[0]) if w * CHIEU_DUNG[c] < 0]
    if nguoc:
        raise ValueError(f"Hệ số ngược chiều ở {nguoc}: lý do cho sinh viên sẽ vô lý, không lưu mô hình")
    return mo_hinh, cau_hinh, nguong


def huan_luyen(bang, thu_muc=THU_MUC_MO_HINH):
    """Train trên mọi dòng đã biết kết quả kỳ sau rồi lưu."""
    b = bang[bang["canh_bao_ky_sau"].notna()]
    y = b["canh_bao_ky_sau"].astype(int)
    mo_hinh, cau_hinh, nguong = _train(_lay_X(b), y, b["StudentID"])
    goi = {"muc_tieu": "canh_bao", "phuong_phap": "Logistic Regression", "cau_hinh": cau_hinh,
           "nguong": nguong, "cot": COT, "mo_hinh": mo_hinh, "so_dong": len(b),
           "ti_le_duong": float(y.mean()), "du_lieu": "data/api",
           "thoi_diem": datetime.now().isoformat(timespec="seconds")}
    os.makedirs(thu_muc, exist_ok=True)
    joblib.dump(goi, os.path.join(thu_muc, TEN_FILE))
    return goi


def tai(thu_muc=THU_MUC_MO_HINH):
    duong_dan = os.path.join(thu_muc, TEN_FILE)
    if not os.path.exists(duong_dan):
        raise FileNotFoundError(f"Chưa có {duong_dan}: chạy python ml/mo_hinh_api.py để train và lưu")
    return joblib.load(duong_dan)


def du_doan(bang, goi):
    """Dự đoán kỳ ky + 1 cho từng dòng của bang_dac_trung().

    Trả về StudentID, du_doan_cho_ky, xac_suat (chỉ để xếp hạng và so ngưỡng,
    chưa hiệu chỉnh nên không hiện thành "x%"), muc, ly_do (rỗng khi mức thấp),
    dong_gop, da_pham_luat (điểm kỳ vừa xong đã thuộc diện cảnh báo QĐ 600).
    """
    X = _lay_X(bang)
    xac_suat = pd.Series(goi["mo_hinh"].predict_proba(X)[:, 1], index=X.index)
    ly_do = giai_thich.ly_do(goi["mo_hinh"], X)
    return pd.DataFrame({
        "StudentID": bang["StudentID"], "du_doan_cho_ky": bang["ky"] + 1,
        "xac_suat": xac_suat.round(4), "muc": [muc_nguy_co(p, goi["nguong"]) for p in xac_suat],
        "ly_do": [ld if p >= TI_LE_TRUNG_BINH * goi["nguong"] else [] for ld, p in zip(ly_do, xac_suat)],
        "dong_gop": giai_thich.dong_gop(goi["mo_hinh"], X),
        "da_pham_luat": bang["pham_luat"].astype(bool),
    })


def cham_ky_test(bang, ky_test=KY_TEST):
    """Train bằng các kỳ trước ky_test rồi chấm trên ky_test."""
    b = bang[bang["canh_bao_ky_sau"].notna()]
    train, test = b[b["ky"] + 1 < ky_test], b[b["ky"] + 1 == ky_test]
    mo_hinh, _, nguong = _train(_lay_X(train), train["canh_bao_ky_sau"].astype(int), train["StudentID"])
    return danh_gia.tinh_chi_so(test["canh_bao_ky_sau"].astype(int),
                                mo_hinh.predict_proba(_lay_X(test))[:, 1], nguong)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bang = dac_trung_api.bang_dac_trung()
    for ky_test in (8, 7, 6):
        print(f"Kỳ test {ky_test}:", {k: round(v, 3) for k, v in cham_ky_test(bang, ky_test).items()})
    goi = huan_luyen(bang)
    print(f"Mô hình cuối: {goi['so_dong']} dòng, {goi['cau_hinh']}, ngưỡng F2 = {goi['nguong']:.3f}")
    print("Hệ số:", {c: round(float(w), 2) for c, w in zip(COT, goi["mo_hinh"][-1].coef_[0])})

    hien_tai = bang[bang["ky"] == bang["ky"].max()]
    kq = du_doan(hien_tai, goi)
    kq.to_json(os.path.join(dac_trung_api.THU_MUC_API, "du_doan_canh_bao.json"),
               orient="records", force_ascii=False, indent=1)
    print(f"\nDự đoán kỳ {kq['du_doan_cho_ky'].iloc[0]} cho {len(kq)} sinh viên:")
    print(pd.crosstab(hien_tai["khoa"], kq["muc"]).to_string())
    print("Lý do đứng đầu ở mức cao:")
    print(kq[kq["muc"] == "cao"]["ly_do"].str[0].str.split(" = ").str[0].value_counts().to_string())
    for muc in ("cao", "trung_binh"):
        for d in kq[kq["muc"] == muc].head(2).itertuples():
            print(f"  ví dụ {muc}: {d.ly_do}")


if __name__ == "__main__":
    main()
