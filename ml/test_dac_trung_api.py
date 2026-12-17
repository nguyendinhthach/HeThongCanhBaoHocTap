"""
Kiểm tra dac_trung_api.py và so_sanh_api.py bằng dữ liệu nhỏ tự đặt (không cần data/api/).

Chạy:  python ml/test_dac_trung_api.py     (hoặc pytest ml/ nếu đã cài pytest)
"""

import os
import tempfile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, fbeta_score

import dac_trung_api as dt
import so_sanh_api


def test_ky_bi_xet():
    # (nội dung, kỳ ban hành) -> kỳ bị xét; 7 = HK1 2025-2026, 8 = HK2 2025-2026
    for chu, ban_hanh, dung in [
        ("Cảnh báo học vụ HK II, 2025-2026 (Cứu xét HK1, 2026-2027)", 9, 8),
        ("Cảnh báo học vụ HK 2, 2024-2025 - Cứu xét HKI, 2025-2026", 7, 6),
        ("Cảnh báo học vụ HK1, NH 2024-2025", 6, 5),
        ("Cảnh báo học vụ HK I, 2022-2023", 2, 1),
        ("Cảnh báo học vụ(Cứu xét HK2, 2025-2026)", 8, 7),
    ]:
        assert dt.ky_bi_xet(chu, ban_hanh) == dung, chu


def _ghi(thu_muc, mon_ky_3_truot=False):
    """Một sinh viên, 3 học kỳ; môn 'A' trượt ở kỳ 1 rồi học lại đạt ở kỳ hè."""
    mon = [("2022-2023", "HK01", "A", 3, "0", "F", False), ("2022-2023", "HK01", "B", 3, "2", "C", False),
           ("2022-2023", "HK01", 'GDTC <span style="color:red">*</span>', 3, "0", "F", True),
           ("2022-2023", "HK02", "C", 4, "3", "B", False), ("2022-2023", "HK03", "A", 3, "4", "A", False),
           ("2023-2024", "HK01", "D", 4, *(("VT", "VT") if mon_ky_3_truot else ("4", "A")), False)]
    pd.DataFrame(mon, columns=["YearStudy", "TermID", "CurriculumName", "Credits", "DiemTK_4",
                               "DiemTK_Chu", "NotComputeAverageScore"]).assign(StudentID="2246A001").to_csv(
        os.path.join(thu_muc, "diem_mon.csv"), index=False)
    pd.DataFrame({"StudentID": "2246A001", "YearStudy": ["2022-2023", "2022-2023", "2023-2024"],
                  "TermID": ["HK01", "HK02", "HK01"], "BehaviorScore": [70, 80, 60],
                  "AverageScore4": [1.0, 3.0, 0.0 if mon_ky_3_truot else 4.0]}).to_csv(
        os.path.join(thu_muc, "diem_hoc_ky.csv"), index=False)
    pd.DataFrame({"StudentID": "2246A001", "YearStudy": ["2022-2023", "2023-2024"], "TermID": ["HK02", "HK02"],
                  "FullText": ["Cảnh báo học vụ HK1, 2022-2023", "Cảnh báo học vụ HK1, 2023-2024"]}).to_csv(
        os.path.join(thu_muc, "quyet_dinh.csv"), index=False)


def _bang(**kw):
    with tempfile.TemporaryDirectory() as t:
        _ghi(t, **kw)
        return dt.bang_dac_trung(t).set_index("ky")


def test_tich_luy_va_nhan():
    b = _bang()
    # kỳ 1: chỉ môn B đạt; môn (*) không tính
    assert (b.loc[1, "tctl"], b.loc[1, "no_tc"], b.loc[1, "dtb_tl"]) == (3, 3, 2.0)
    # hết kỳ 2 (kèm hè): A học lại đạt -> hết nợ, lấy điểm cao nhất
    assert (b.loc[2, "tctl"], b.loc[2, "no_tc"]) == (10, 0)
    assert np.isclose(b.loc[2, "dtb_tl"], (4 * 3 + 2 * 3 + 3 * 4) / 10)
    assert list(b["canh_bao_ky_nay"]) == [1, 0, 1]
    assert list(b["canh_bao_ky_sau"])[:2] == [0, 1] and np.isnan(b.loc[3, "canh_bao_ky_sau"])
    # quyết định của chính kỳ k chưa được dùng ở kỳ k
    assert list(b["so_quyet_dinh_truoc"]) == [0, 1, 1]


def test_khong_ro_thong_tin_ky_sau():
    """Đổi kết quả kỳ 3 không được làm đổi đặc trưng của kỳ 1, 2."""
    a, b = _bang(), _bang(mon_ky_3_truot=True)
    pd.testing.assert_frame_equal(a.loc[[1, 2], dt.COT_DAC_TRUNG], b.loc[[1, 2], dt.COT_DAC_TRUNG])


def test_bootstrap_khop_sklearn():
    rng = np.random.default_rng(0)
    y, p = rng.integers(0, 2, 60), rng.integers(0, 6, 60) / 5      # nhiều điểm bằng nhau
    ap, f2 = so_sanh_api._pr_auc_f2(y, p, 0.6, np.ones((1, 60), dtype=int))
    assert np.isclose(ap[0], average_precision_score(y, p))
    assert np.isclose(f2[0], fbeta_score(y, p >= 0.6, beta=2))


if __name__ == "__main__":
    for ten, ham in list(globals().items()):
        if ten.startswith("test_"):
            ham()
            print("OK", ten)
