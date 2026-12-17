"""
Logistic Regression (theo mẫu decision_tree.py).

Mô hình tuyến tính đơn giản nhất, dùng làm mốc học máy: nếu các phương pháp
phức tạp hơn không hơn nó thì không có lý do chọn chúng. Cần điền ô trống và
chuẩn hoá giống SVM, đặt trong pipeline để chỉ học từ phần train.

Chạy:  python ml/logistic_regression.py
"""

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from danh_gia import SEED, chay_thu


THAM_SO = {"C": 1.0, "class_weight": "balanced", "max_iter": 2000, "random_state": SEED}

# C nhỏ = kéo hệ số về 0 mạnh hơn (đặc trưng điểm số tương quan nhau nhiều)
LUOI_THAM_SO = {"C": [0.003, 0.01, 0.03, 0.1, 1, 10]}


def tao_mo_hinh(**tham_so):
    """Tham số ghi đè áp vào LogisticRegression (bước cuối của pipeline)."""
    return make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        LogisticRegression(**{**THAM_SO, **tham_so}),
    )


if __name__ == "__main__":
    chay_thu(tao_mo_hinh, "Logistic Regression", LUOI_THAM_SO)
