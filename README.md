# Foreign Flow Radar — Ra-đa Dòng Tiền Khối Ngoại (NEO API VPBankS)

Đồ án cá nhân cuối kỳ môn **Gói phần mềm ứng dụng cho tài chính 1** (UEL).

> **Tuyên bố học thuật:** Đây là công cụ phân tích học thuật phục vụ nghiên cứu và học tập, **không phải khuyến nghị đầu tư** và không thực hiện bất kỳ lệnh giao dịch tiền thật nào.

---

## 1. Cấu trúc mã nguồn

```text
foreign-flow-radar/
├── .env.example              # Mẫu cấu hình biến môi trường (không chứa bí mật thật)
├── requirements.txt          # Thư viện Python cần thiết
├── run_collector.py          # Script thu thập dữ liệu REST + WebSocket từ NEO API
├── src/
│   ├── config.py             # Đọc .env, cấu hình múi giờ Asia/Ho_Chi_Minh (UTC+7)
│   ├── logger.py             # Ghi log ra logs/api.log và console
│   ├── neo_api/              # Lớp kết nối NEO API (Auth JWT, REST, WebSocket)
│   ├── data/                 # Chuẩn hóa dữ liệu & lưu trữ SQLite
│   ├── finance/              # Tính NetFlow, NetVolume, NFR, Room ngoại
│   ├── analytics/            # Xếp hạng, cảnh báo Room, phát hiện bất thường Z-score
│   └── app/                  # Giao diện tương tác Streamlit
├── tests/                    # Kiểm thử tự động (pytest)
├── data_sample/              # Dữ liệu JSON mẫu phục vụ kiểm thử offline
└── docs/                     # Tài liệu kiến trúc & từ điển dữ liệu
```

---

## 2. Hướng dẫn cài đặt & cấu hình

1. **Tạo môi trường ảo và cài thư viện:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. **Cấu hình tài khoản NEO API (tuyệt đối không đưa `.env` vào file nộp):**
   ```bash
   copy .env.example .env
   ```
   Mở `.env` và điền `VPBANKS_USERNAME`, `VPBANKS_PASSWORD`.

---

## 3. Hướng dẫn chạy

### Cách 1: Thu thập dữ liệu trực tiếp (REST + WebSocket)
```bash
# Chạy liên tục (lấy REST VN30 mỗi 30s + stream WebSocket stockInfo/marketInfo/marketSession)
python run_collector.py

# Hoặc lấy nhanh 1 snapshot REST rồi thoát
python run_collector.py --once --index VN30
```

### Cách 2: Mở giao diện Dashboard Streamlit
```bash
streamlit run src/app/dashboard.py
```
Trên thanh bên (Sidebar), bạn có thể nhấn **"Lấy dữ liệu trực tiếp (NEO API)"** để gọi API ngay từ giao diện, hoặc nhấn **"Nạp dữ liệu mẫu kiểm thử"** nếu muốn kiểm tra giao diện khi ngoài giờ / chưa có mạng.

### Chạy kiểm thử tự động (Unit Tests)
```bash
pytest -v
```

---

## 4. Giới hạn hệ thống đã biết
- Chức năng **Time-series Z-score ($t-1$)** yêu cầu tối thiểu **05 phiên giao dịch** đã lưu trong `data/foreign_flow.db`; khi chưa đủ 5 phiên, hệ thống tự động hiển thị trạng thái *"Chưa đủ lịch sử"* và dùng **Cross-sectional Z-score** trong phiên thay thế.
- Giá `bidPrice1`/`askPrice1` trong phiên `ATO`/`ATC` có thể là chuỗi ký tự thay vì số, bộ chuẩn hóa sẽ bỏ qua an toàn khi ép kiểu.
- Hệ thống chỉ sử dụng endpoint dữ liệu thị trường, **không tích hợp đặt lệnh thật**.


## Bổ sung dữ liệu lịch sử từ SSI FastConnect Data API v3

Hệ thống sử dụng **VPBankS NEO API** làm hạ tầng dữ liệu cốt lõi (REST snapshot & WebSocket stream) và cho phép bổ sung chuỗi lịch sử giao dịch khối ngoại nhiều phiên từ **SSI FastConnect Data API v3** (`/api/v3/auth/token` và `/api/v3/data/securitiesSummary`, gắn nhãn nguồn `SSI_HIST`) nhằm phục vụ tính toán chỉ báo Time-series Z-score ($t-1$) mà không ghi đè dữ liệu gốc của NEO API.

1. Điền `SSI_API_KEY` và `SSI_API_SECRET` vào tệp `.env` (sao chép từ `.env.example`).
2. Chạy lệnh kéo lịch sử các phiên giao dịch gần nhất:
   ```bash
   python scripts/fetch_ssi_history.py --from 2026/11/10 --to 2026/11/28
   ```
