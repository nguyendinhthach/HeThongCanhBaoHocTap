"""
So sánh luật đơn giản với 6 phương pháp học máy trên dữ liệu API, chia theo
THỜI GIAN: train bằng các học kỳ trước, test trên học kỳ sau, đúng như lúc
dùng thật.

- Kết quả chính: test trên HK2 2025-2026 (kỳ mới nhất đã có quyết định).
- Cấu hình tham số và ngưỡng F2 chọn bằng cross-validation theo sinh viên bên
  trong phần train (danh_gia.chon_cau_hinh); kỳ test chỉ dùng để chấm điểm.
- Khoảng tin cậy 95% và chênh lệch so với luật: bootstrap trên SINH VIÊN của
  kỳ test (với trượt môn, rút một sinh viên là rút mọi môn của người đó, vì
  các môn của cùng một người không độc lập).
- Để xem kết quả có ổn định không, lặp lại với kỳ test là hai kỳ trước đó.

- Chọn phương pháp theo cv_trong_train(), KHÔNG theo điểm trên kỳ test.

Kết quả ghi ra results/api_<mục tiêu>_cv.csv và results/api_<mục tiêu>.csv; xác
suất của từng dòng nằm ở data/api/<mục tiêu>_xac_suat.csv (không commit).

Chạy:  python ml/so_sanh_api.py [canh_bao | truot_mon]
"""

import os
import sys

import numpy as np
import pandas as pd

import dac_trung_api
import danh_gia
import decision_tree
import lightgbm_model
import logistic_regression
import random_forest
import svm
import xgboost_model


THU_MUC_KET_QUA = os.path.join(dac_trung_api.THU_MUC_GOC, "results")
CAC_KY_TEST = [8, 7, 6]      # 8 = HK2 2025-2026: kết quả chính
SO_LAN_BOOTSTRAP = 2000

LUAT = {
    # Điểm kỳ này đã thuộc diện cảnh báo của QĐ 600 -> kỳ sau bị cảnh báo
    "Luật QĐ 600": lambda X: X["pham_luat"],
    # Luật baseline đã dùng với dữ liệu mô phỏng
    "Luật QĐ 600 hoặc ĐTB < 1,5": lambda X: (X["pham_luat"] == 1) | (X["dtb_hk"] < 1.5),
    # "Nhìn điểm là biết": xếp hạng theo đúng một con số, ĐTB càng thấp càng nguy
    "Chỉ nhìn ĐTB học kỳ": lambda X: 1 - X["dtb_hk"] / 4,
}
LUAT_MON = {
    "Luật: đã trượt môn này hoặc ĐTB < 1,5": lambda X: (X["so_lan_da_truot_mon"] > 0) | (X["dtb_hk"] < 1.5),
    "Chỉ nhìn tỉ lệ trượt của môn": lambda X: X["ti_le_truot_mon"],
    "Chỉ nhìn ĐTB học kỳ": lambda X: 1 - X["dtb_hk"] / 4,
}
# chỉ trả lời 0/1: ngưỡng cố định 0,5, không có gì để chọn
LUAT_CO_KHONG = {"Luật QĐ 600", "Luật QĐ 600 hoặc ĐTB < 1,5", "Luật: đã trượt môn này hoặc ĐTB < 1,5"}
MOC_SO_SANH = "Chỉ nhìn ĐTB học kỳ"   # luật mạnh nhất về nguyên tắc: cho thứ hạng, không chỉ có/không
PHUONG_PHAP = {
    "Logistic Regression": logistic_regression,
    "Decision Tree": decision_tree,
    "SVM": svm,
    "XGBoost": xgboost_model,
    "Random Forest": random_forest,
    "LightGBM": lightgbm_model,
}


def _cac_phuong_phap(luat=LUAT):
    return ([(ten, danh_gia.tao_baseline_tu(ham), None) for ten, ham in luat.items()]
            + [(ten, mod.tao_mo_hinh, mod.LUOI_THAM_SO) for ten, mod in PHUONG_PHAP.items()])


def cv_trong_train(X, y, nhom, so_lan_lap=5, luat=LUAT):
    """PR-AUC trung bình của cross-validation lồng nhau, lặp với nhiều cách chia.

    Đây là căn cứ CHỌN phương pháp: chỉ dùng các kỳ train, không đụng kỳ test.
    """
    dong = []
    for lan in range(so_lan_lap):
        for ten, tao, luoi in _cac_phuong_phap(luat):
            bang, *_ = danh_gia.danh_gia_cheo(tao, X, y, nhom, luoi, seed=danh_gia.SEED + lan)
            dong.append({"phuong_phap": ten, "seed": danh_gia.SEED + lan, "pr_auc": bang["pr_auc"].mean()})
    return (pd.DataFrame(dong).groupby("phuong_phap", sort=False)["pr_auc"]
            .agg(pr_auc_cv="mean", lech_giua_cac_lan="std"))


def du_doan_mot_ky(X, y, nhom, ky, ky_test, luat=LUAT):
    """Train trên mọi kỳ trước ky_test. Trả về ({tên: (xác suất, ngưỡng, cấu hình)}, mặt nạ test)."""
    train, test = ky < ky_test, ky == ky_test
    ket_qua = {}
    for ten, tao, luoi in _cac_phuong_phap(luat):
        cau_hinh, nguong = danh_gia.chon_cau_hinh(tao, luoi, X[train], y[train], nhom[train])
        if ten in LUAT_CO_KHONG:
            nguong = 0.5
        mo_hinh = tao(**cau_hinh).fit(X[train], y[train])
        ket_qua[ten] = (mo_hinh.predict_proba(X[test])[:, 1], nguong, cau_hinh)
    return ket_qua, test


def _pr_auc_f2(y, p, nguong, trong_so):
    """PR-AUC và F2 cho từng mẫu bootstrap (mỗi dòng của trong_so = số lần mỗi
    sinh viên được rút). Cùng công thức với sklearn, tính gộp cho nhanh."""
    thu_tu = np.argsort(-p, kind="stable")
    w, yy, pp = trong_so[:, thu_tu], y[thu_tu], p[thu_tu]
    cuoi_nhom = np.append(np.flatnonzero(np.diff(pp)), len(pp) - 1)   # gộp các điểm bằng nhau
    tp = np.cumsum(w * yy, axis=1)[:, cuoi_nhom]
    tat_ca = np.cumsum(w, axis=1)[:, cuoi_nhom]
    tong = tp[:, -1:]
    precision = tp / np.maximum(tat_ca, 1)
    pr_auc = (np.diff(tp / tong, axis=1, prepend=0) * precision).sum(axis=1)
    bao = p >= nguong
    tp_n, bao_n = (trong_so * (bao & (y == 1))).sum(axis=1), (trong_so * bao).sum(axis=1)
    b2 = danh_gia.BETA ** 2
    return pr_auc, (1 + b2) * tp_n / (b2 * tong[:, 0] + bao_n)


def bootstrap(y, ket_qua, moc, nhom, so_lan=SO_LAN_BOOTSTRAP, seed=danh_gia.SEED):
    """Khoảng 95% của PR-AUC, F2 và của chênh lệch so với `moc` (cùng mẫu bootstrap)."""
    y = np.asarray(y)
    ma_sv, cac_sv = pd.factorize(np.asarray(nhom))
    so_sv = len(cac_sv)
    trong_so = np.random.default_rng(seed).multinomial(so_sv, np.full(so_sv, 1 / so_sv), so_lan)[:, ma_sv]
    trong_so = trong_so[(trong_so * y).sum(axis=1) > 0]
    mau = {ten: _pr_auc_f2(y, np.asarray(p, dtype=float), n, trong_so)
           for ten, (p, n, _) in ket_qua.items()}
    dong = {}
    for ten, cac_mau in mau.items():
        dong[ten] = {}
        for chi_so, v, v_moc in zip(("pr_auc", "f2"), cac_mau, mau[moc]):
            dong[ten][f"{chi_so}_duoi"], dong[ten][f"{chi_so}_tren"] = np.percentile(v, [2.5, 97.5])
            (dong[ten][f"{chi_so}_hon_moc_duoi"],
             dong[ten][f"{chi_so}_hon_moc_tren"]) = np.percentile(v - v_moc, [2.5, 97.5])
    return pd.DataFrame(dong).T


def _nhom_con_canh_bao(X, da_gap):
    # nhóm khó: điểm kỳ k CHƯA vi phạm quy chế, nhìn quyết định thì chưa thấy gì
    return {"sv_da_gap": da_gap, "sv_moi": ~da_gap, "chua_pham_luat": (X["pham_luat"] == 0).to_numpy()}


def _nhom_con_mon(X, da_gap):
    # nhóm khó: sinh viên chưa từng trượt môn nào
    return {"sv_da_gap": da_gap, "sv_moi": ~da_gap,
            "chua_tung_truot": (X["so_lan_truot_tong"] == 0).to_numpy()}


# mục tiêu: (hàm tạo dữ liệu, các luật, các nhóm con để chấm riêng, số lần lặp CV)
# Trượt môn nhiều dòng gấp 6 nên CV chỉ chạy 1 lần chia cho đỡ lâu
MUC_TIEU = {"canh_bao": (dac_trung_api.tao_du_lieu, LUAT, _nhom_con_canh_bao, 5),
            "truot_mon": (dac_trung_api.tao_du_lieu_mon, LUAT_MON, _nhom_con_mon, 1)}


def so_sanh(X, y, nhom, ky, luat, nhom_con, cac_ky=CAC_KY_TEST):
    khoa = dac_trung_api.NAM_GOC + nhom.str[:2].astype(int) - 22
    cac_bang, xac_suat_chinh = [], None
    for ky_test in cac_ky:
        ket_qua, test = du_doan_mot_ky(X, y, nhom, ky, ky_test, luat)
        y_test = y[test]
        da_gap = nhom[test].isin(nhom[ky < ky_test]).to_numpy()
        cac_nhom = {"tat_ca": np.ones(len(y_test), bool), **nhom_con(X[test], da_gap)}
        for ten_nhom, o in cac_nhom.items():
            if y_test[o].nunique() < 2:
                continue
            b = pd.DataFrame({ten: danh_gia.tinh_chi_so(y_test[o], p[o], n)
                              for ten, (p, n, _) in ket_qua.items()}).T
            b["bao_dong"] = [int((p[o] >= n).sum()) for p, n, _ in ket_qua.values()]
            b["cau_hinh"] = [str(c) for *_, c in ket_qua.values()]
            b = b.join(bootstrap(y_test[o], {t: (p[o], n, c) for t, (p, n, c) in ket_qua.items()},
                                 MOC_SO_SANH, nhom[test][o]))
            b.insert(0, "so_ca", int(y_test[o].sum()))
            b.insert(0, "so_dong", int(o.sum()))
            b.insert(0, "nhom", ten_nhom)
            b.insert(0, "ky_test", ky_test)
            cac_bang.append(b.rename_axis("phuong_phap").reset_index())
        if ky_test == cac_ky[0]:
            xac_suat_chinh = pd.DataFrame({t: p for t, (p, *_) in ket_qua.items()}).assign(
                y=y_test.to_numpy(), khoa=khoa[test].to_numpy())
        print(f"  xong kỳ test {ky_test}", flush=True)
    return pd.concat(cac_bang, ignore_index=True), xac_suat_chinh


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pd.set_option("display.width", 220)
    muc_tieu = sys.argv[1] if len(sys.argv) > 1 else "canh_bao"
    tao_du_lieu, luat, nhom_con, so_lan_lap = MUC_TIEU[muc_tieu]
    X, y, nhom, ky = tao_du_lieu()
    train = ky < CAC_KY_TEST[0]
    cv = cv_trong_train(X[train], y[train], nhom[train], so_lan_lap, luat)
    os.makedirs(THU_MUC_KET_QUA, exist_ok=True)
    cv.to_csv(os.path.join(THU_MUC_KET_QUA, f"api_{muc_tieu}_cv.csv"), encoding="utf-8-sig", float_format="%.4f")
    print(f"CV trong train ({train.sum()} dòng, {y[train].sum()} ca), căn cứ chọn phương pháp:")
    print(cv.round(3).to_string(), flush=True)
    bang, xac_suat = so_sanh(X, y, nhom, ky, luat, nhom_con)
    bang.to_csv(os.path.join(THU_MUC_KET_QUA, f"api_{muc_tieu}.csv"), index=False, encoding="utf-8-sig",
                float_format="%.4f")
    xac_suat.to_csv(os.path.join(dac_trung_api.THU_MUC_API, f"{muc_tieu}_xac_suat.csv"), index=False,
                    encoding="utf-8-sig", float_format="%.4f")
    for (ky, nhom), b in bang.groupby(["ky_test", "nhom"], sort=False):
        print(f"\n=== kỳ test {ky} | {nhom} | {b.so_dong.iloc[0]} dòng, {b.so_ca.iloc[0]} ca ===")
        hien = b.set_index("phuong_phap")[["pr_auc", "roc_auc", "precision", "recall", "f2", "bao_dong"]].round(3)
        for c in ("pr_auc", "f2"):
            hien[f"{c}_hon_moc_95%"] = [f"[{d:+.3f}; {t:+.3f}]" for d, t in
                                        zip(b[f"{c}_hon_moc_duoi"], b[f"{c}_hon_moc_tren"])]
        print(hien.to_string())
    print("\nCấu hình:", bang[(bang.ky_test == CAC_KY_TEST[0]) & (bang.nhom == "tat_ca")]
          .set_index("phuong_phap")["cau_hinh"].to_dict())


if __name__ == "__main__":
    main()
