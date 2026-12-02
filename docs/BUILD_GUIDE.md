# Hướng dẫn build

## Build trên Windows x64

Dùng Python 3.12 trong môi trường phát triển riêng. Loại gói là PyInstaller one-folder. Môi trường kiểm thử dùng Python 3.12.10 và PyInstaller 6.22.3. [Tài liệu Qt for Python](https://doc.qt.io/qtforpython-6/deployment/deployment-pyinstaller.html)

```powershell
python -m pip install ".[dev]"
python scripts/test.py
python scripts/build.py
```

Để mở giao diện từ mã nguồn, chạy `python main.py` tại thư mục dự án. Nếu Python đang chạy thiếu dependency, trình khởi động thử dùng `.devtools/python312/tools/python.exe` khi môi trường phát triển này có sẵn. Nếu lệnh `python` mở Microsoft Store hoặc không khởi động, gọi Python của workspace trực tiếp.

```powershell
& .\.devtools\python312\tools\python.exe .\main.py
```

Khi cần cài dependency ngoại tuyến, chuẩn bị wheelhouse đã được cơ quan duyệt từ môi trường build, rồi cài với `python -m pip install --no-index --find-links .\wheelhouse ".[dev]"`. Wheelhouse cần cả dependency xây dựng và kiểm thử. Việc tải dependency chỉ dùng khi chuẩn bị môi trường phát triển.

Kết quả build nằm ở `dist/InvestigationManager/`. Giữ toàn bộ thư mục cạnh EXE, gồm `_internal`. Đường dẫn nguồn và thư mục chương trình được tách khỏi workspace. Khi phân phối dùng cả thư mục gói.

Smoke test chạy trong phiên Windows có hồ sơ người dùng tải đầy đủ. Lệnh tạo workspace tạm với dữ liệu giả lập, mở giao diện, mã hóa DB, sao lưu và phục hồi, sau đó dọn các thư mục kiểm thử.

```powershell
$run = Start-Process -FilePath '.\dist\InvestigationManager\InvestigationManager.exe' -ArgumentList '--self-test' -WindowStyle Hidden -Wait -PassThru
$run.ExitCode
```

Mã 0 biểu thị luồng smoke test thành công.

## Trước khi phát hành

Chốt ma trận Windows, khóa phiên bản và hash dependency, kiểm tra nguồn cung và giấy phép, kiểm thử Windows sạch ngoại tuyến với tài khoản chuẩn và giữ dữ liệu khi cập nhật/gỡ. Đánh giá Inno Setup per-user ở Phase 7.
