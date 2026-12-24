/* ============================================================================
   HT_CANHBAOHOCTAP — Nâng cấp để dùng dữ liệu từ API của trường (bản 12/2026)

   Chạy SAU db\nang_cap_canh_bao.sql, trên cơ sở dữ liệu đã có:
     sqlcmd -S localhost -E -f 65001 -i db\nang_cap_api.sql
   rồi nạp dữ liệu:  python -m dich_vu.dong_bo

   Script này CHỈ THÊM, không xoá bảng hay dữ liệu nào, chạy lại nhiều lần vẫn
   an toàn.

   Dữ liệu học tập đến từ đồng bộ, sinh viên không nhập tay: mỗi lần số liệu
   của một sinh viên thay đổi là thêm một dòng lan_cap_nhat (nguon = 'api'),
   dùng chung các bảng hoc_ky_tong_ket, mon_dang_hoc, du_doan với luồng cũ.
   ============================================================================ */

USE HT_CANHBAOHOCTAP;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO


/* --- 1. nguoi_dung: đăng nhập bằng MSSV -------------------------------------
   mssv NULL = tài khoản tự đăng ký bằng email của luồng nhập tay.
   -------------------------------------------------------------------------- */
IF COL_LENGTH('dbo.nguoi_dung', 'mssv') IS NULL
    ALTER TABLE dbo.nguoi_dung ADD mssv VARCHAR(20) NULL, lop VARCHAR(20) NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_nguoi_dung_mssv')
    CREATE UNIQUE INDEX UX_nguoi_dung_mssv ON dbo.nguoi_dung (mssv) WHERE mssv IS NOT NULL;
GO


/* --- 2. lan_cap_nhat: thêm nguồn 'api' và dấu vân của số liệu -----------------
   dau_van = SHA-256 của các số liệu đã lưu; lần đồng bộ sau thấy giống thì
   không tạo thêm bản mới.
   -------------------------------------------------------------------------- */
IF COL_LENGTH('dbo.lan_cap_nhat', 'dau_van') IS NULL
    ALTER TABLE dbo.lan_cap_nhat ADD dau_van CHAR(64) NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints
               WHERE name = 'CK_lcn_nguon' AND definition LIKE '%''api''%')
BEGIN
    ALTER TABLE dbo.lan_cap_nhat DROP CONSTRAINT CK_lcn_nguon;
    ALTER TABLE dbo.lan_cap_nhat ADD CONSTRAINT CK_lcn_nguon
        CHECK (nguon IN ('cong_thong_tin', 'nhap_tay', 'api'));
END
GO


/* --- 3. diem_mon — kết quả từng học phần ----------------------------------------
   Bản sao của dữ liệu trường, mỗi lần đồng bộ thay toàn bộ (không giữ lịch sử
   như lan_cap_nhat). Không đặt UNIQUE theo môn + học kỳ vì nguồn có vài dòng trùng.
   -------------------------------------------------------------------------- */
IF OBJECT_ID('dbo.diem_mon') IS NULL
CREATE TABLE dbo.diem_mon (
    id           INT IDENTITY(1,1) NOT NULL,
    user_id      INT               NOT NULL,
    nam_bat_dau  INT               NULL,      -- 2025 = năm học 2025–2026; NULL = môn được công nhận
    hoc_ky       INT               NULL,      -- 1, 2, 3 (hè)
    ma_mon       NVARCHAR(20)      NOT NULL,
    ten_mon      NVARCHAR(200)     NOT NULL,
    so_tc        DECIMAL(4,1)      NOT NULL,
    diem_10      DECIMAL(4,2)      NULL,      -- NULL = chưa có điểm, hoặc vắng thi (diem_chu = 'VT')
    diem_4       DECIMAL(3,2)      NULL,
    diem_chu     VARCHAR(5)        NULL,      -- A, B, C, D, F, VT, M; NULL = đang học
    tinh_dtb     BIT               NOT NULL,  -- 0 = GDTC, GDQP: không tính vào ĐTB

    CONSTRAINT PK_diem_mon PRIMARY KEY (id),
    CONSTRAINT FK_diem_mon_nguoi_dung FOREIGN KEY (user_id)
        REFERENCES dbo.nguoi_dung (id) ON DELETE CASCADE,
    CONSTRAINT CK_diem_mon_hoc_ky CHECK (hoc_ky IS NULL OR hoc_ky IN (1, 2, 3)),
    CONSTRAINT CK_diem_mon_diem   CHECK ((diem_10 IS NULL OR diem_10 BETWEEN 0 AND 10) AND
                                         (diem_4 IS NULL OR diem_4 BETWEEN 0 AND 4))
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_diem_mon_nguoi_dung')
    CREATE INDEX IX_diem_mon_nguoi_dung ON dbo.diem_mon (user_id, nam_bat_dau, hoc_ky);
GO


/* --- 4. quyet_dinh_canh_bao — các lần trường ra quyết định cảnh báo học vụ ------
   nam_bat_dau, hoc_ky là học kỳ BỊ XÉT (đọc từ nội dung quyết định), không
   phải kỳ ban hành. Cũng thay toàn bộ mỗi lần đồng bộ.
   -------------------------------------------------------------------------- */
IF OBJECT_ID('dbo.quyet_dinh_canh_bao') IS NULL
CREATE TABLE dbo.quyet_dinh_canh_bao (
    id           INT IDENTITY(1,1) NOT NULL,
    user_id      INT               NOT NULL,
    nam_bat_dau  INT               NOT NULL,
    hoc_ky       INT               NOT NULL,
    noi_dung     NVARCHAR(200)     NOT NULL,
    ngay_ky      DATE              NULL,

    CONSTRAINT PK_quyet_dinh_canh_bao PRIMARY KEY (id),
    CONSTRAINT FK_qdcb_nguoi_dung FOREIGN KEY (user_id)
        REFERENCES dbo.nguoi_dung (id) ON DELETE CASCADE,
    CONSTRAINT UQ_qdcb_hoc_ky UNIQUE (user_id, nam_bat_dau, hoc_ky),
    CONSTRAINT CK_qdcb_hoc_ky CHECK (hoc_ky IN (1, 2))
);
GO


/* --- 5. chuong_trinh — các học phần của từng chương trình đào tạo ----------------
   nganh = mã chương trình của trường (CQ23CT-PM). Chương trình chuyên ngành
   của khoá 2023, 2024 chỉ chứa phần chuyên ngành; phần chung nằm ở mã gốc
   (CQ23CT), lúc đọc phải ghép hai phần. Thay toàn bộ mỗi lần đồng bộ.
   -------------------------------------------------------------------------- */
IF OBJECT_ID('dbo.chuong_trinh') IS NULL
CREATE TABLE dbo.chuong_trinh (
    nganh      VARCHAR(20)    NOT NULL,
    ma_mon     NVARCHAR(20)   NOT NULL,
    ten_mon    NVARCHAR(200)  NOT NULL,
    so_tc      DECIMAL(4,1)   NOT NULL,
    hoc_ky_ct  INT            NULL,      -- học kỳ thứ mấy của khoá; NULL = nguồn không ghi được
    bat_buoc   BIT            NOT NULL,

    CONSTRAINT PK_chuong_trinh PRIMARY KEY (nganh, ma_mon)
);
GO


/* --- 6. ke_hoach, ke_hoach_mon — môn sinh viên định đăng ký ở một học kỳ --------
   Sinh viên tự chọn và tự lưu, đồng bộ không đụng tới. Tách hai bảng để phân
   biệt "chưa lập kế hoạch" với "đã lưu kế hoạch không chọn môn nào".
   -------------------------------------------------------------------------- */
IF OBJECT_ID('dbo.ke_hoach') IS NULL
CREATE TABLE dbo.ke_hoach (
    id           INT IDENTITY(1,1) NOT NULL,
    user_id      INT               NOT NULL,
    nam_bat_dau  INT               NOT NULL,
    hoc_ky       INT               NOT NULL,
    thoi_diem    DATETIME2(0)      NOT NULL CONSTRAINT DF_ke_hoach_thoi_diem DEFAULT SYSDATETIME(),

    CONSTRAINT PK_ke_hoach PRIMARY KEY (id),
    CONSTRAINT FK_ke_hoach_nguoi_dung FOREIGN KEY (user_id)
        REFERENCES dbo.nguoi_dung (id) ON DELETE CASCADE,
    CONSTRAINT UQ_ke_hoach_hoc_ky UNIQUE (user_id, nam_bat_dau, hoc_ky),
    CONSTRAINT CK_ke_hoach_hoc_ky CHECK (hoc_ky IN (1, 2))
);
GO

IF OBJECT_ID('dbo.ke_hoach_mon') IS NULL
CREATE TABLE dbo.ke_hoach_mon (
    ke_hoach_id  INT           NOT NULL,
    ma_mon       NVARCHAR(20)  NOT NULL,

    CONSTRAINT PK_ke_hoach_mon PRIMARY KEY (ke_hoach_id, ma_mon),
    CONSTRAINT FK_ke_hoach_mon FOREIGN KEY (ke_hoach_id)
        REFERENCES dbo.ke_hoach (id) ON DELETE CASCADE
);
GO

PRINT N'Đã nâng cấp HT_CANHBAOHOCTAP cho dữ liệu từ API.';
GO
