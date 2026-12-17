"""
Mô hình cuối trên dữ liệu API: huấn luyện, lưu, dự đoán cho hai mục tiêu
- "canh_bao": bị cảnh báo học vụ ở học kỳ sau;
- "truot_mon": trượt từng môn của học kỳ đang học, dự đoán từ trước khi vào kỳ.

Phương pháp: Logistic Regression cho cả hai, theo cross-validation trong phần
train của so_sanh_api.py (cảnh báo: ngang SVM, cao nhất; trượt môn: ngang
XGBoost và SVM, chênh dưới 0,005 PR-AUC, chọn vì dễ giải thích hơn).

Bản dùng thật bỏ bớt đặc trưng so với bản trong bảng so sánh: các đặc trưng
trùng thông tin nhau (đa cộng tuyến) làm hệ số bị ngược chiều, vd "tín chỉ
tích luỹ càng nhiều càng nguy cơ", nên lý do đưa cho sinh viên sẽ vô lý. Bộ
rút gọn có PR-AUC cross-validation tương đương và mọi hệ số đúng chiều; bảng
"chieu" bắt buộc điều đó mỗi lần train lại.

Ngưỡng báo động: cảnh báo học vụ dùng F2 (bỏ sót nặng hơn báo nhầm). Trượt
môn dùng F1: mỗi sinh viên có 5–7 môn, ngưỡng F2 báo tới hơn 1/3 số môn thì
sinh viên sẽ lờn cảnh báo; môn bị hạ mức vẫn hiện ở mức "trung bình".

Chạy:  python ml/mo_hinh_api.py     # chấm lại trên các kỳ test, train toàn bộ, lưu, dự đoán kỳ đang học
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


SO_LUOT_TOI_THIEU = 20       # môn ít người học hơn (đồ án, thực tập, môn mới...) thì không dự đoán
CAC_KY_TEST = (8, 7, 6)      # như so_sanh_api.py; 8 = HK2 2025-2026
# Chỉ thử các mức co hệ số mạnh: C lớn làm hệ số của các cột tương quan đảo dấu
LUOI_THAM_SO = {"C": [0.003, 0.01, 0.03, 0.1]}

MUC_TIEU = {
    "canh_bao": {
        "nhan": "canh_bao_ky_sau",
        "ky_toi": 1,         # dòng của kỳ k dự đoán cho kỳ k + 1
        # đặc trưng -> chiều đúng của hệ số: -1 = càng cao càng an toàn, +1 = càng cao càng nguy cơ
        "chieu": {"dtb_hk": -1, "dtb_tl": -1, "tc_hk": -1, "drl": -1, "no_tc": 1, "so_lan_truot_tong": 1},
        "beta": 2,
        "thong_tin": ["pham_luat"],      # điểm kỳ vừa xong đã thuộc diện cảnh báo của QĐ 600
    },
    "truot_mon": {
        "nhan": "truot",
        "ky_toi": 0,
        "chieu": {"dtb_hk": -1, "dtb_tl": -1, "drl": -1, "no_tc": 1, "tc_ky_nay": 1, "so_tc": 1,
                  "ti_le_truot_mon": 1, "so_lan_da_truot_mon": 1},
        "beta": 1,
        "thong_tin": ["ten_mon"],
    },
}


def _lay_X(bang, muc_tieu):
    return bang[list(MUC_TIEU[muc_tieu]["chieu"])].astype(float).round(2)


def _da_co_ket_qua(bang, muc_tieu):
    """(X, y, nhom, kỳ được dự đoán) của các dòng đã biết kết quả."""
    mt = MUC_TIEU[muc_tieu]
    b = bang[bang[mt["nhan"]].notna()]
    return _lay_X(b, muc_tieu), b[mt["nhan"]].astype(int), b["StudentID"], b["ky"] + mt["ky_toi"]


def _du_du_lieu(bang):
    """Dòng nào được phép dự đoán: với trượt môn, môn phải có đủ lượt học trước đó."""
    if "so_luot_truoc" not in bang:
        return pd.Series(True, index=bang.index)
    return bang["so_luot_truoc"] >= SO_LUOT_TOI_THIEU


def _train(X, y, nhom, muc_tieu):
    """(mô hình, cấu hình, ngưỡng); báo lỗi nếu có hệ số ngược chiều."""
    chieu = MUC_TIEU[muc_tieu]["chieu"]
    cau_hinh, nguong = danh_gia.chon_cau_hinh(logistic_regression.tao_mo_hinh, LUOI_THAM_SO, X, y, nhom,
                                              beta=MUC_TIEU[muc_tieu]["beta"])
    mo_hinh = logistic_regression.tao_mo_hinh(**cau_hinh).fit(X, y)
    nguoc = [c for c, w in zip(X.columns, mo_hinh[-1].coef_[0]) if w * chieu[c] < 0]
    if nguoc:
        raise ValueError(f"Hệ số ngược chiều ở {nguoc}: lý do cho sinh viên sẽ vô lý, không lưu mô hình")
    return mo_hinh, cau_hinh, nguong


def _duong_dan(muc_tieu, thu_muc):
    return os.path.join(thu_muc, f"{muc_tieu}_api.joblib")


def huan_luyen(bang, muc_tieu, thu_muc=THU_MUC_MO_HINH):
    """Train trên mọi dòng đã biết kết quả rồi lưu."""
    X, y, nhom, _ = _da_co_ket_qua(bang, muc_tieu)
    mo_hinh, cau_hinh, nguong = _train(X, y, nhom, muc_tieu)
    goi = {"muc_tieu": muc_tieu, "phuong_phap": "Logistic Regression", "cau_hinh": cau_hinh,
           "nguong": nguong, "cot": list(X.columns), "mo_hinh": mo_hinh, "so_dong": len(X),
           "ti_le_duong": float(y.mean()), "du_lieu": "data/api",
           "thoi_diem": datetime.now().isoformat(timespec="seconds")}
    os.makedirs(thu_muc, exist_ok=True)
    joblib.dump(goi, _duong_dan(muc_tieu, thu_muc))
    return goi


def tai(muc_tieu, thu_muc=THU_MUC_MO_HINH):
    duong_dan = _duong_dan(muc_tieu, thu_muc)
    if not os.path.exists(duong_dan):
        raise FileNotFoundError(f"Chưa có {duong_dan}: chạy python ml/mo_hinh_api.py để train và lưu")
    return joblib.load(duong_dan)


def du_doan(bang, goi):
    """Dự đoán cho từng dòng của bang_dac_trung() (cảnh báo) hoặc bang_mon() (trượt môn).

    Trả về StudentID, du_doan_cho_ky, các cột "thong_tin" của mục tiêu,
    xac_suat (chỉ để xếp hạng và so ngưỡng, chưa hiệu chỉnh nên không hiện
    thành "x%"), muc, ly_do (rỗng khi mức thấp), dong_gop. Môn chưa đủ lượt
    học trước đó thì xac_suat trống và muc = "chua_du_doan".
    """
    mt = MUC_TIEU[goi["muc_tieu"]]
    X = _lay_X(bang, goi["muc_tieu"])
    xac_suat = pd.Series(goi["mo_hinh"].predict_proba(X)[:, 1], index=X.index).where(_du_du_lieu(bang))
    ly_do = giai_thich.ly_do(goi["mo_hinh"], X)
    kq = bang[["StudentID", *mt["thong_tin"]]].copy()
    kq.insert(1, "du_doan_cho_ky", bang["ky"] + mt["ky_toi"])
    kq["xac_suat"] = xac_suat.round(4)
    kq["muc"] = [muc_nguy_co(p, goi["nguong"]) for p in xac_suat]
    kq["ly_do"] = [ld if p >= TI_LE_TRUNG_BINH * goi["nguong"] else [] for ld, p in zip(ly_do, xac_suat)]
    kq["dong_gop"] = [dg if co else [] for dg, co in
                      zip(giai_thich.dong_gop(goi["mo_hinh"], X), xac_suat.notna())]
    return kq


def cham_ky_test(bang, muc_tieu, ky_test):
    """Train bằng các kỳ trước ky_test rồi chấm trên ky_test (chỉ các dòng được dự đoán)."""
    X, y, nhom, ky = _da_co_ket_qua(bang, muc_tieu)
    train, test = ky < ky_test, (ky == ky_test) & _du_du_lieu(bang.loc[X.index])
    mo_hinh, _, nguong = _train(X[train], y[train], nhom[train], muc_tieu)
    return danh_gia.tinh_chi_so(y[test], mo_hinh.predict_proba(X[test])[:, 1], nguong)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bang_hk = dac_trung_api.bang_dac_trung()
    bang_mon = dac_trung_api.bang_mon(bang_hk=bang_hk)
    ky_dang_hoc = bang_hk["ky"].max() + 1
    for muc_tieu, bang in (("canh_bao", bang_hk), ("truot_mon", bang_mon)):
        print(f"\n=== {muc_tieu} ===")
        for ky_test in CAC_KY_TEST:
            chi_so = cham_ky_test(bang, muc_tieu, ky_test)
            print(f"Kỳ test {ky_test}:", {k: round(v, 3) for k, v in chi_so.items()})
        goi = huan_luyen(bang, muc_tieu)
        print(f"Mô hình cuối: {goi['so_dong']} dòng, {goi['cau_hinh']}, ngưỡng F{MUC_TIEU[muc_tieu]['beta']} = {goi['nguong']:.3f}")
        print("Hệ số:", {c: round(float(w), 2) for c, w in zip(goi["cot"], goi["mo_hinh"][-1].coef_[0])})

        hien_tai = bang[bang["ky"] + MUC_TIEU[muc_tieu]["ky_toi"] == ky_dang_hoc]
        kq = du_doan(hien_tai, goi)
        kq.to_json(os.path.join(dac_trung_api.THU_MUC_API, f"du_doan_{muc_tieu}.json"),
                   orient="records", force_ascii=False, indent=1)
        print(f"Dự đoán kỳ {ky_dang_hoc}: {len(kq)} dòng, {kq['StudentID'].nunique()} sinh viên,",
              kq["muc"].value_counts().to_dict())
        for d in kq[kq["muc"] == "cao"].head(3).itertuples():
            print("  ví dụ mức cao:", getattr(d, "ten_mon", ""), d.ly_do)


if __name__ == "__main__":
    main()
