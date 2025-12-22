# Hệ Thống Phân Tích An Toàn Đường Bộ - Hướng Dẫn Sử Dụng

**Phiên bản:** 1.0.0  
**Ngày:** 22 tháng 12, 2025  
**Trạng thái:** Sẵn sàng triển khai

---

## Mục Lục

1. [Tổng Quan](#1-tổng-quan)
2. [Hướng Dẫn Sử Dụng Website](#2-hướng-dẫn-sử-dụng-website)
3. [Các Trường Hợp Sử Dụng](#3-các-trường-hợp-sử-dụng)

---

## 1. Tổng Quan

### Hệ thống là gì?

Hệ Thống Phân Tích An Toàn Đường Bộ là công cụ web giúp bạn xác định các đoạn đường có vấn đề bằng cách phân tích dữ liệu rung động từ cảm biến điện thoại thông minh. Chỉ cần tải lên tệp dữ liệu GPS và gia tốc kế, hệ thống sẽ tự động:

- **Phát hiện khu vực rung động cao** cho biết đường gồ ghề hoặc hư hỏng
- **Tìm ảnh đường phố** từ Mapillary hiển thị các khu vực này trông như thế nào
- **Tạo bản đồ tương tác** với cường độ rung động được mã hóa màu
- **Tạo báo cáo trực quan** với biểu đồ và thống kê

### Dành cho ai?

- 🏛️ **Cán bộ thành phố** lập kế hoạch bảo trì đường
- 🚴 **Nhóm đi xe đạp** tìm tuyến đường an toàn
- 🚌 **Cơ quan vận tải** tối ưu hóa tuyến xe buýt
- 🚨 **Dịch vụ khẩn cấp** đánh giá tình trạng đường
- 🔬 **Nhà nghiên cứu** nghiên cứu cơ sở hạ tầng giao thông
- 🏗️ **Kỹ sư** đánh giá chất lượng đường

### Điểm đặc biệt?

✅ **Không cần lập trình** - Chỉ cần kéo thả tệp của bạn  
✅ **Tự động tìm ảnh** - Tìm ảnh đường phố phù hợp cho bạn  
✅ **Trực quan hóa tương tác** - Nhấp để khám phá dữ liệu chi tiết  
✅ **Xuất kết quả** - Tải bản đồ và báo cáo để chia sẻ  
✅ **Dựa trên web** - Truy cập từ bất kỳ thiết bị nào có trình duyệt

---

## 2. Hướng Dẫn Sử Dụng Website

### Giao Diện Chính

Website bao gồm các thành phần sau:

#### 📤 **Khu Vực Tải File**

**Dữ liệu vị trí (Location.csv)**
- Nút "Browse files" để chọn file GPS
- Hiển thị preview dữ liệu sau khi tải
- Đếm số lượng điểm GPS (ví dụ: 2,150 rows loaded)

**Dữ liệu gia tốc (Accelerometer.csv)**
- Nút "Browse files" để chọn file cảm biến
- Hiển thị preview dữ liệu sau khi tải
- Đếm số lượng mẫu gia tốc (ví dụ: 215,000 rows loaded)

#### ⚙️ **Thanh Cấu Hình (Sidebar)**

**Toggle "Enable Mapillary Search"**
- ✅ BẬT: Tự động tìm ảnh đường phố
- ⬜ TẮT: Bỏ qua tìm ảnh (xử lý nhanh hơn)

**Thanh trượt "High Vibration Threshold"** (30% - 70%)
- Kéo trái (30%): Tìm nhiều khu vực có vấn đề hơn
- Kéo phải (70%): Chỉ tìm khu vực tệ nhất
- Mặc định: 40% (cân bằng)

**Thanh trượt "Search Radius"** (5m - 20m)
- Giá trị nhỏ (5m): Chỉ tìm ảnh rất gần
- Giá trị lớn (20m): Tìm nhiều ảnh hơn, có thể xa hơn
- Mặc định: 10m (cân bằng tốt)

**Thanh trượt "Lookback Points"** (0 - 5)
- Số điểm GPS nhìn lại để tìm camera
- Mặc định: 2 điểm (tốt cho tốc độ lái xe)
- Tăng lên cho tốc độ cao (đường cao tốc)
- Giảm xuống cho tốc độ thấp (đi bộ/đạp xe)

#### 🚀 **Nút Tạo Bản Đồ**

Nút lớn màu xanh "🚀 Generate Visualization"
- Nhấn để bắt đầu xử lý
- Hiển thị thanh tiến trình 4 giai đoạn
- Chờ khoảng 70-100 giây

#### 📊 **Khu Vực Thống Kê**

Hiển thị sau khi xử lý xong, bao gồm các thẻ metric:
- **Total Points**: Tổng số điểm GPS phân tích
- **Avg Vibration**: Độ rung trung bình (%)
- **Max Vibration**: Độ rung cao nhất phát hiện (%)
- **High Vib Points**: Số khu vực có vấn đề tìm thấy
- **Images Found**: Số ảnh đường phố thu thập được
- **360° Photos**: Số ảnh panorama
- **Avg Distance**: Khoảng cách trung bình của ảnh (m)

#### 🗺️ **Bản Đồ Tương Tác**

**Các thành phần trên bản đồ:**

**Đường sóng màu (Waveform Lines)**
- Đường hình sóng sin thể hiện cường độ rung động
- 🟢 Xanh lá: Đường mượt (an toàn)
- 🟡 Vàng: Gồ ghề vừa (cẩn thận)
- 🟠 Cam: Mặt đường xấu (khó chịu)
- 🔴 Đỏ: Rất xấu (cần sửa chữa)

**Icon camera**
- 📷 Xanh dương: Ảnh thường (30px)
- 📷 Xanh lơ: Ảnh 360° (34px, lớn hơn một chút)

**Điểm trong suốt**
- Điểm đo rung động (ẩn, opacity = 0)
- Chỉ hiện khi hover chuột

**Nút điều khiển**
- **Nút Fullscreen (⛶)**: Góc phải trên - Mở rộng toàn màn hình
- **Nút Close (×)**: Trong sidebar - Đóng thanh bên
- **Phím ESC**: Đóng sidebar/thoát fullscreen

#### 📈 **Biểu Đồ Gia Tốc**

Hiện ra khi nhấp vào đường sóng:
- 🔴 Đường đỏ: Trục X (chuyển động ngang)
- 🟢 Đường xanh lá: Trục Y (tiến/lùi)
- 🔵 Đường xanh dương: Trục Z (dọc/va chạm)

Biểu đồ Plotly tương tác:
- Zoom: Kéo chuột
- Pan: Giữ Shift + kéo
- Reset: Double click

#### 📸 **Sidebar Xem Ảnh**

Hiện ra khi nhấp vào icon camera:
- Ảnh Mapillary nhúng trong iframe
- Nút điều hướng (← →) xem ảnh kế tiếp
- Thông tin: Ngày chụp, người chụp
- Điều khiển 360° (cho ảnh panorama)

#### 📥 **Nút Xuất Dữ Liệu**

Hai nút tải xuống:

**"📥 Download HTML Map"**
- File: `road_safety_map_[timestamp].html`
- Bản đồ tương tác hoàn chỉnh
- Mở được trên bất kỳ trình duyệt nào
- Không cần internet (sau khi tải)

**"📥 Download Metadata CSV"**
- File: `mapillary_images_metadata.csv`
- Bảng tính chứa tất cả thông tin camera
- Các cột: index, image_id, lat, lon, distance, creator, captured_at, is_pano

---

### Thao Tác Tương Tác

#### Với Đường Sóng (Waveforms)

**Hover chuột:**
- Hiển thị tooltip với phần trăm rung động
- Ví dụ: "Vibration: 67.5%"

**Click chuột:**
- Mở biểu đồ gia tốc 3 trục trong sidebar
- Hiển thị tín hiệu chi tiết tại điểm đó
- Phân tích pattern: đường bằng phẳng = mượt, đường nhọn = gồ ghề

#### Với Icon Camera

**Hover chuột:**
- Tooltip hiển thị:
  - Tên người chụp
  - Ngày chụp
  - Khoảng cách từ điểm rung động (m)
  - Loại: Regular/360°

**Click chuột:**
- Mở ảnh Mapillary trong sidebar
- Xem street view tại vị trí đó
- Có thể điều hướng trong Mapillary viewer
- Xoay 360° (nếu là ảnh panorama)

#### Với Điểm Rung Động

**Hover chuột:**
- Hiển thị tooltip với:
  - Vibration: X.X%
  - Speed: X.X m/s

**Không thể click:**
- Điểm có opacity = 0 (trong suốt)
- Chỉ dùng để hiển thị thông tin khi hover

#### Phím Tắt

- **ESC**: Đóng sidebar (biểu đồ hoặc ảnh)
- **ESC** (trong fullscreen): Thoát chế độ toàn màn hình
- **Scroll**: Zoom bản đồ
- **Drag**: Di chuyển bản đồ

---

### Quy Trình Làm Việc

```mermaid
graph TD
    A[Mở Website] --> B[Tải Location.csv]
    B --> C[Tải Accelerometer.csv]
    C --> D[Cấu hình tham số trong Sidebar]
    D --> E[Nhấn Generate Visualization]
    E --> F[Chờ xử lý 70-100s]
    F --> G[Xem thống kê]
    G --> H[Khám phá bản đồ]
    H --> I{Tương tác}
    I -->|Hover waveform| J[Xem % rung động]
    I -->|Click waveform| K[Xem biểu đồ gia tốc]
    I -->|Hover camera| L[Xem info ảnh]
    I -->|Click camera| M[Xem street view]
    I -->|Hover point| N[Xem speed & vibration]
    K --> O[Phân tích tín hiệu]
    M --> P[Xác nhận tình trạng đường]
    O --> Q[Tải HTML Map]
    P --> Q
    Q --> R[Tải Metadata CSV]
    R --> S[Hoàn thành]
```

---

## 3. Các Kịch Bản Sử Dụng Website

### 3.1 Upload File Thành Công

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Website
    participant S as Server
    
    U->>W: Mở trang web
    W->>U: Hiển thị giao diện upload
    U->>W: Click "Browse files" (Location.csv)
    W->>U: Mở dialog chọn file
    U->>W: Chọn Location.csv
    W->>W: Đọc file, hiển thị preview
    W->>U: ✅ "2,150 rows loaded"
    U->>W: Click "Browse files" (Accelerometer.csv)
    W->>U: Mở dialog chọn file
    U->>W: Chọn Accelerometer.csv
    W->>W: Đọc file, hiển thị preview
    W->>U: ✅ "215,000 rows loaded"
    U->>W: Điều chỉnh sidebar (threshold 40%, radius 10m)
    U->>W: Click "🚀 Generate Visualization"
    W->>S: Gửi dữ liệu xử lý
    S->>S: Xử lý dữ liệu (5-10s)
    S->>U: Cập nhật progress bar 25%
    S->>S: Lọc điểm rung cao (1s)
    S->>U: Cập nhật progress bar 50%
    S->>S: Tìm ảnh Mapillary (60-90s)
    S->>U: Cập nhật progress bar 75%
    S->>S: Tạo bản đồ (2-3s)
    S->>U: Cập nhật progress bar 100%
    W->>U: Hiển thị bản đồ + thống kê
    U->>W: Khám phá bản đồ tương tác
```

**Mô tả:** Kịch bản lý tưởng khi người dùng upload đúng định dạng file và hệ thống xử lý thành công.

**Điều kiện tiên quyết:**
- File CSV có header đúng
- Timestamp ở định dạng Unix nanoseconds
- Kết nối internet ổn định

**Kết quả:**
- ✅ Bản đồ hiển thị đầy đủ waveforms và camera icons
- ✅ Thống kê chính xác
- ✅ Có thể tải HTML map và CSV metadata

---

### 3.2 Upload File Lỗi Format

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Website
    
    U->>W: Click "Browse files" (Location.csv)
    U->>W: Chọn file sai format (Excel, TXT)
    W->>W: Kiểm tra định dạng file
    W->>U: ❌ "Please upload CSV file"
    U->>W: Chọn lại Location.csv đúng
    W->>W: Đọc file, kiểm tra columns
    alt File thiếu cột bắt buộc
        W->>U: ❌ "Missing required columns: time, latitude, longitude"
        U->>W: Sửa file CSV
        U->>W: Upload lại
    else File đúng format
        W->>U: ✅ "2,150 rows loaded"
    end
    U->>W: Click "🚀 Generate Visualization"
    W->>W: Validate dữ liệu
    alt Dữ liệu không hợp lệ
        W->>U: ❌ "Invalid timestamp format"
        U->>W: Kiểm tra file
    else Dữ liệu hợp lệ
        W->>U: Bắt đầu xử lý
    end
```

**Mô tả:** Xử lý các lỗi upload file không đúng định dạng hoặc thiếu cột dữ liệu.

**Các lỗi thường gặp:**
- ❌ File không phải CSV
- ❌ Thiếu cột: time, latitude, longitude (Location.csv)
- ❌ Thiếu cột: time, x, y, z (Accelerometer.csv)
- ❌ Timestamp không đúng định dạng
- ❌ Tọa độ nằm ngoài phạm vi (-90 đến 90, -180 đến 180)

**Thông báo lỗi:**
```
"Error: No columns to parse from file"
"Error: Missing required columns: latitude, longitude"
"Error: Invalid timestamp format (expected Unix nanoseconds)"
"Error: Latitude must be between -90 and 90"
```

---

### 3.3 Xem Chi Tiết Waveform

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant M as Bản đồ
    participant S as Sidebar
    
    U->>M: Di chuột qua waveform
    M->>U: Hiển thị tooltip "Vibration: 67.5%"
    U->>M: Click vào waveform màu đỏ
    M->>S: Mở sidebar bên phải
    S->>U: Hiển thị biểu đồ Plotly 3 trục
    Note over S: 🔴 X-axis (ngang)<br/>🟢 Y-axis (tiến/lùi)<br/>🔵 Z-axis (dọc)
    U->>S: Zoom vào biểu đồ (kéo chuột)
    S->>U: Phóng to vùng chọn
    U->>S: Pan biểu đồ (Shift + kéo)
    S->>U: Di chuyển viewport
    U->>S: Double click
    S->>U: Reset zoom về mặc định
    U->>M: Click waveform khác màu vàng
    S->>U: Cập nhật biểu đồ mới (vùng mượt hơn)
    U->>S: Nhấn phím ESC
    S->>M: Đóng sidebar
    M->>U: Hiển thị toàn bộ bản đồ
```

**Mô tả:** Người dùng khám phá chi tiết tín hiệu gia tốc tại các điểm rung động khác nhau.

**Tương tác:**
- **Hover waveform**: Xem % rung động
- **Click waveform**: Mở biểu đồ 3 trục
- **Zoom**: Kéo chuột trên biểu đồ
- **Pan**: Shift + kéo chuột
- **Reset**: Double click
- **Đóng**: Phím ESC hoặc nút ×

**Phân tích pattern:**
- Đường bằng phẳng → Đường mượt
- Đường có đinh nhọn → Va chạm mạnh
- Dao động đều → Rung nhẹ liên tục
- Spike Z-axis cao → Ổ gà/gờ giảm tốc

---

### 3.4 Xem Street View Mapillary

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant M as Bản đồ
    participant S as Sidebar
    participant A as Mapillary API
    
    U->>M: Di chuột qua camera icon 📷
    M->>U: Hiển thị tooltip<br/>"Creator: hn_front_1<br/>Date: 2023-12-15<br/>Distance: 3.2m"
    U->>M: Click camera icon xanh dương
    M->>S: Mở sidebar
    S->>A: Request ảnh từ Mapillary
    A->>S: Trả về ảnh và metadata
    S->>U: Hiển thị ảnh đường phố trong iframe
    Note over S: Ảnh thường (không xoay được)
    U->>M: Click camera icon xanh lơ (360°)
    S->>A: Request ảnh panorama
    A->>S: Trả về ảnh 360°
    S->>U: Hiển thị ảnh panorama
    Note over S: Có thể xoay 360°, zoom in/out
    U->>S: Kéo chuột để xoay ảnh
    S->>U: Cập nhật góc nhìn
    U->>S: Click mũi tên điều hướng →
    S->>A: Request ảnh kế tiếp
    A->>S: Trả về ảnh tiếp theo
    S->>U: Hiển thị ảnh mới
    U->>S: Nhấn phím ESC
    S->>M: Đóng sidebar
```

**Mô tả:** Người dùng xem ảnh đường phố tại các điểm rung động cao để xác nhận tình trạng thực tế.

**Phân biệt loại ảnh:**
- 📷 **Icon xanh dương (30px)**: Ảnh thường (góc cố định)
- 📷 **Icon xanh lơ (34px)**: Ảnh 360° panorama (xoay được)

**Thông tin hiển thị:**
- Người chụp (creator)
- Ngày chụp (captured_at)
- Khoảng cách từ điểm rung động (distance)
- Loại ảnh (Regular/360°)

**Điều hướng Mapillary:**
- ← → Xem ảnh trước/sau
- Kéo chuột: Xoay 360° (chỉ panorama)
- Scroll: Zoom in/out

---

### 3.5 Xuất Dữ Liệu HTML & CSV

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Website
    participant B as Browser
    
    Note over U,B: Sau khi bản đồ được tạo
    U->>W: Cuộn xuống phần Export
    W->>U: Hiển thị 2 nút tải
    
    rect rgb(200, 255, 200)
        Note over U,W: Tải HTML Map
        U->>W: Click "📥 Download HTML Map"
        W->>W: Tạo file HTML standalone
        W->>B: Trigger download
        B->>U: Lưu file "road_safety_map_20251222_143052.html"
        U->>B: Mở file HTML bằng trình duyệt
        B->>U: Hiển thị bản đồ tương tác (offline)
        Note over U: ✅ Bản đồ hoạt động không cần internet<br/>✅ Có thể chia sẻ qua email/USB
    end
    
    rect rgb(200, 220, 255)
        Note over U,W: Tải Metadata CSV
        U->>W: Click "📥 Download Metadata CSV"
        W->>W: Tạo file CSV với camera info
        W->>B: Trigger download
        B->>U: Lưu file "mapillary_images_metadata.csv"
        U->>B: Mở file CSV bằng Excel
        B->>U: Hiển thị bảng dữ liệu
        Note over U: Các cột: index, image_id, lat, lon,<br/>distance, creator, captured_at, is_pano
    end
```

**Mô tả:** Người dùng tải xuống kết quả phân tích để lưu trữ hoặc chia sẻ.

**File HTML Map:**
- Tên file: `road_safety_map_[timestamp].html`
- Kích thước: ~500KB - 2MB (tùy số điểm)
- Chứa: Bản đồ Leaflet + tất cả waveforms + camera icons + biểu đồ
- Ưu điểm:
  - ✅ Hoạt động offline (không cần internet)
  - ✅ Có thể chia sẻ qua email
  - ✅ Mở được trên mọi trình duyệt
  - ✅ Tương tác đầy đủ (zoom, click, sidebar)

**File Metadata CSV:**
- Tên file: `mapillary_images_metadata.csv`
- Format:
```csv
original_index,image_id,lat,lon,distance,creator,captured_at,is_pano
45,123456789,21.028511,105.834160,3.2,hn_front_1,2023-12-15,False
46,123456790,21.028523,105.834175,4.5,user123,2023-12-16,True
```
- Ứng dụng:
  - 📊 Phân tích thêm trong Excel
  - 🗺️ Import vào GIS (QGIS, ArcGIS)
  - 🔗 Tạo link trực tiếp đến Mapillary: `https://www.mapillary.com/app/?pKey={image_id}`
  - 📈 Vẽ biểu đồ phân bố camera

---

### 3.6 Cấu Hình Tham Số Tìm Kiếm

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant S as Sidebar
    participant W as Website
    
    U->>S: Mở sidebar cấu hình
    S->>U: Hiển thị 4 thanh trượt
    
    rect rgb(255, 240, 200)
        Note over U,S: Điều chỉnh Threshold
        U->>S: Kéo "High Vibration Threshold" → 60%
        S->>U: Hiển thị giá trị 60%
        Note over U: Chỉ tìm điểm rung động ≥60%<br/>→ Giảm số điểm, tăng tốc độ
    end
    
    rect rgb(200, 240, 255)
        Note over U,S: Điều chỉnh Radius
        U->>S: Kéo "Search Radius" → 15m
        S->>U: Hiển thị giá trị 15m
        Note over U: Tìm ảnh trong bán kính 15m<br/>→ Nhiều ảnh hơn nhưng có thể xa
    end
    
    rect rgb(240, 200, 255)
        Note over U,S: Điều chỉnh Lookback
        U->>S: Kéo "Lookback Points" → 4
        S->>U: Hiển thị giá trị 4
        Note over U: Nhìn lại 4 điểm GPS<br/>→ Tốt cho tốc độ cao (cao tốc)
    end
    
    rect rgb(200, 255, 200)
        Note over U,S: Toggle Mapillary
        U->>S: Click "Enable Mapillary Search" OFF
        S->>U: Ẩn thanh trượt Radius & Lookback
        Note over U: Bỏ qua tìm ảnh<br/>→ Xử lý nhanh ~10s thay vì 90s
    end
    
    U->>W: Click "🚀 Generate Visualization"
    W->>U: Xử lý với cấu hình mới
```

**Mô tả:** Người dùng điều chỉnh tham số để phù hợp với nhu cầu và tốc độ xử lý mong muốn.

**Tham số:**

| Tham số | Phạm vi | Mặc định | Ảnh hưởng |
|---------|---------|----------|-----------|
| **High Vibration Threshold** | 30-70% | 40% | Số điểm tìm kiếm ảnh |
| **Search Radius** | 5-20m | 10m | Độ chính xác vị trí ảnh |
| **Lookback Points** | 0-5 | 2 | Góc chụp phù hợp |
| **Enable Mapillary** | ON/OFF | ON | Có tìm ảnh hay không |

**Chiến lược cấu hình:**

**Xử lý nhanh (không cần ảnh):**
- ⬜ Mapillary: OFF
- Thời gian: ~10 giây

**Đường thành phố:**
- ✅ Mapillary: ON
- Threshold: 40%
- Radius: 10m
- Lookback: 2

**Đường cao tốc:**
- ✅ Mapillary: ON
- Threshold: 50%
- Radius: 20m
- Lookback: 4-5

**Đường đi bộ/xe đạp:**
- ✅ Mapillary: ON
- Threshold: 30%
- Radius: 5m
- Lookback: 0-1

---

### 3.7 Sử Dụng Chế Độ Fullscreen

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant M as Bản đồ
    participant B as Browser
    
    Note over U,M: Bản đồ đang hiển thị bình thường
    U->>M: Di chuột qua góc phải trên
    M->>U: Highlight nút fullscreen ⛶
    U->>M: Click nút fullscreen
    M->>B: Request Fullscreen API
    B->>B: Enter fullscreen mode
    B->>U: Bản đồ chiếm toàn màn hình
    M->>M: Icon thay đổi ⛶ → ⛝
    Note over U,M: Chế độ fullscreen
    U->>M: Zoom in/out bản đồ
    U->>M: Click waveform
    M->>U: Sidebar hiển thị bên phải
    U->>M: Click camera icon
    M->>U: Sidebar hiển thị street view
    
    alt Thoát bằng nút
        U->>M: Click nút exit fullscreen ⛝
        M->>B: Exit fullscreen
    else Thoát bằng phím ESC
        U->>B: Nhấn phím ESC
        B->>M: Exit fullscreen event
    end
    
    B->>U: Trở về chế độ bình thường
    M->>M: Icon đổi lại ⛝ → ⛶
```

**Mô tả:** Người dùng mở rộng bản đồ ra toàn màn hình để xem chi tiết tốt hơn.

**Kích hoạt fullscreen:**
- Click nút ⛶ góc phải trên bản đồ
- Icon thay đổi: ⛶ (expand) → ⛝ (collapse)

**Tính năng trong fullscreen:**
- ✅ Zoom/pan bản đồ
- ✅ Click waveform xem biểu đồ
- ✅ Click camera xem street view
- ✅ Sidebar vẫn hoạt động
- ✅ Tất cả tương tác bình thường

**Thoát fullscreen:**
- Click nút ⛝
- Nhấn phím ESC
- F11 (toggle fullscreen trình duyệt)

**Ưu điểm:**
- 📺 Sử dụng toàn bộ diện tích màn hình
- 🔍 Xem chi tiết waveform tốt hơn
- 📊 Biểu đồ rộng rãi hơn
- 👥 Trình diễn/thuyết trình hiệu quả

---

### 3.8 Xử Lý Lỗi Mất Kết Nối

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Website
    participant A as Mapillary API
    
    U->>W: Click "🚀 Generate Visualization"
    W->>W: Xử lý dữ liệu (OK)
    W->>A: Tìm ảnh (điểm 1/50)
    A->>W: ✅ Trả về 6 ảnh
    W->>A: Tìm ảnh (điểm 2/50)
    
    alt Mất kết nối internet
        A--xW: ❌ Timeout (10s)
        W->>U: Hiển thị warning<br/>"Connection timeout for point 2"
        W->>A: Retry lần 1
        A--xW: ❌ Timeout
        W->>A: Retry lần 2
        A--xW: ❌ Timeout
        W->>U: ❌ "Failed to collect images.<br/>Check internet connection."
        W->>U: Hiển thị bản đồ không có camera icons
        Note over W: Waveforms vẫn hiển thị bình thường
    else Kết nối phục hồi
        A->>W: ✅ Trả về ảnh
        W->>A: Tiếp tục điểm 3/50
        W->>U: Hoàn thành bình thường
    end
```

**Mô tả:** Hệ thống xử lý lỗi khi mất kết nối internet trong quá trình tìm ảnh Mapillary.

**Các lỗi có thể xảy ra:**

**1. Timeout kết nối:**
- ⏱️ Thời gian chờ: 10 giây/request
- 🔄 Retry: 2 lần
- ❌ Sau 3 lần thất bại: Dừng tìm ảnh, hiển thị bản đồ không có camera

**2. API rate limit:**
- 🚫 Mapillary giới hạn: 500 requests/hour
- ⚠️ Thông báo: "Rate limit exceeded. Try again in 1 hour."

**3. Không tìm thấy ảnh:**
- 📍 Khu vực không có ảnh Mapillary
- ⚠️ Thông báo: "No images found within {radius}m"
- ✅ Vẫn hiển thị waveforms

**4. File CSV lỗi:**
- ❌ Header sai
- ❌ Timestamp không đúng format
- ❌ Thiếu cột bắt buộc
- ⚠️ Thông báo cụ thể: "Missing column: latitude"

**Khắc phục:**
- 🔌 Kiểm tra kết nối internet
- 🔄 Refresh trang và thử lại
- 📊 Giảm threshold để giảm số điểm tìm kiếm
- ⬜ Tắt Mapillary để xử lý nhanh
