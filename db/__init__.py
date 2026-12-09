"""Tầng dữ liệu: kết nối SQL Server và các hàm đọc/ghi.

Không nơi nào khác viết câu lệnh SQL — chỉ gọi hàm trong db/repo_canh_bao.py. Nhờ vậy
đổi tên cột hay đổi hệ quản trị chỉ phải sửa ở đây, và tác vụ định kỳ với API
sau này dùng lại đúng các hàm đó thay vì chép lại truy vấn.
"""
