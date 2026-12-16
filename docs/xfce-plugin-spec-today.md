# Đặc tả cho plugin C: "Hôm nay" trên Xfce

Mục 11 của `docs/building-blocks-gap.md`: "Hôm nay" là ô ở đầu thanh kiểu Windows, chỗ Windows 11 đặt ô thời tiết. Ô này
có hình trăng, thứ và ngày, ngày âm ở dòng dưới. Bấm vào thì mở lịch.

Trên Cinnamon, ô này là applet `caramos-today@caramos` của CaramOS Looks (`look/caramos-today/applet.js`). Nó có hai lựa
chọn: "Ngày âm lịch" và "Thứ". Xfce chưa có gì tương ứng, nên trang Hôm nay đang ẩn (`engine.XFCE_SLOTS_OFF`). Tài liệu
này nói plugin C cần thêm gì để Xfce có ô này.

Đặc tả viết cho bản C (2.9.0 trở đi). Cách ghi, cách đọc và tệp `features` như `docs/xfce-plugin-spec-status.md`
(mục 1). Bản có đặc tả này ghi dòng `today-1`.

## 1. Plugin mới

Thêm một plugin panel mới, `caramos-today`, trong cùng gói, như `caramos-clock` (`clock-2`):
- tệp `.desktop` riêng trong thư mục plugin của Xfce;
- CaramOS Looks đặt nó ở đầu thanh, với id cố định 241 (`caramos-clock` là 240).

Không có `today-1` thì CaramOS Looks không thêm plugin này vào thanh.

## 2. Các thuộc tính

Thuộc tính xfconf của plugin, kênh `xfce4-panel`, `/plugins/plugin-241/<tên>`:

| Thuộc tính | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `lunar` | bool | hiện dòng ngày âm | `true` |
| `weekday` | string | `full` ("Thứ Tư", "Wednesday"); `short` ("T4", "Wed") | `full` |

**Quy tắc:**
- CaramOS Looks chỉ ghi thuộc tính nào khác mặc định. Thuộc tính về mặc định thì CaramOS Looks gỡ nó đi.
- Plugin theo dõi thay đổi khi đang chạy, không phải khởi động lại panel.
- Giá trị lạ (`weekday` khác `full`, `short`) thì dùng mặc định.

## 3. Cách vẽ

Giống applet Cinnamon. Mỗi phần có tên widget để CSS của CaramOS Looks chọn:

| Phần | Tên widget | Nội dung |
|---|---|---|
| Nút | `caramos-today` | hình trăng bên trái, hai dòng chữ bên phải, cách nhau 9 px |
| Trăng | `caramos-today-moon` | đĩa tròn 22 px, pha trăng theo ngày âm (mùng 1 là trăng non, rằm là trăng tròn) |
| Dòng ngày | `caramos-today-day` | xem bên dưới, cỡ chữ 9pt |
| Dòng âm | `caramos-today-lunar` | xem bên dưới, cỡ chữ 8.5pt, màu nhạt hơn |

**Hình trăng:**
- Pha bằng (ngày âm − 1) / 29.53.
- Phần sáng màu vàng ấm (0.98, 0.80, 0.36), phần tối xanh đêm (0.20, 0.27, 0.42, độ đục 0.92).
- Phần sáng ở bên phải khi trăng đang lớn.
- Viền 1 px màu vàng ấm, độ đục 0.55.
- Cách vẽ đầy đủ ở `_drawMoon` của `look/caramos-today/applet.js`. Plugin C vẽ lại bằng cairo.

**Dòng ngày:**
- Tiếng Việt: `"<thứ>, <ngày>/<tháng>"`, ví dụ "Thứ Tư, 16/12" hay "T4, 16/12".
- Ngôn ngữ khác: `"<thứ>, <ngày> <tên tháng viết tắt>"`, ví dụ "Wednesday, 16 Dec" hay "Wed, 16 Dec".
- Tên thứ đầy đủ: Chủ nhật, Thứ Hai … Thứ Bảy. Viết tắt: CN, T2 … T7.

**Dòng âm** (ẩn khi `lunar = false`; hình trăng vẫn còn):
- Mùng 1: "Mùng 1 tháng <tháng>".
- Rằm (15): "Rằm tháng <tháng>".
- Ngày khác: "<ngày>/<tháng> âm lịch".
- Tháng 1 là "Giêng", tháng 12 là "Chạp". Tháng nhuận thêm " nhuận".
- Ngôn ngữ khác: "Lunar month <tháng> begins", "Full moon, lunar month <tháng>", "Lunar month <tháng>, day <ngày>". Tháng
  nhuận thêm " (leap)".
- Ngày âm lấy từ `cc-lunar.c` có sẵn.

**Chữ khi trỏ chuột:** dòng âm lịch đầy đủ, như tooltip của đồng hồ (`caramosLunarText`).

**Nhịp:**
- Kiểm mỗi phút, chỉ vẽ lại khi ngày đổi.
- Cập nhật ngay sau khi máy thức dậy (`PrepareForSleep`).

**Bấm:**
- Mở lịch có ngày âm, cùng lịch mà đồng hồ của plugin mở ra, và neo lịch vào nút này.
- Bấm lần nữa thì đóng lịch.

**Màu:** plugin không tự tô màu chữ. CaramOS Looks đặt màu cho `#caramos-today-day` và `#caramos-today-lunar` bằng CSS,
theo bộ màu của look (như `style.css` của module `today` trên Cinnamon). Không dùng màu cam ở đây.

## 4. Test

Thêm vào `tests/` của gói (C, `make -C src check`):

**Hàm thuần.** Một hàm nhận `GDateTime`, `weekday` và ngôn ngữ, trả về hai chuỗi (dòng ngày, dòng âm). Test với:
- thứ Tư 16/12/2026: "Thứ Tư, 16/12" và "8/11 âm lịch"; với `short` là "T4, 16/12";
- Chủ nhật: "Chủ nhật" và "CN";
- một ngày mùng 1 và một ngày rằm;
- tháng Giêng, tháng Chạp, một tháng nhuận;
- tiếng Anh, cả `full` lẫn `short`;
- `weekday = "abc"`: như `full`.

**Pha trăng.** Một hàm nhận ngày âm, trả về pha. Mùng 1 là 0, rằm gần 0.47.

**Xfconf.** Dưới `xvfb` và `xfconfd`: ghi `lunar = false`, kiểm dòng âm ẩn mà không tạo lại nút. Gỡ thuộc tính thì dòng âm
hiện lại.

## 5. Thử trên máy ảo

Thử trên bản Xfce mới nhất, ở 1366x768 và 1920x1080:
- Thêm `caramos-today` (id 241) vào đầu thanh, không đặt thuộc tính nào. Chụp thanh và so với applet trên Cinnamon.
- `weekday = short`, rồi `lunar = false`. Chụp sau mỗi lần đổi.
- Đổi đồng hồ máy ảo sang mùng 1, rồi sang rằm. Kiểm dòng âm và hình trăng.
- Bấm vào ô: lịch mở ngay trên ô, bấm lần nữa thì đóng.
- Cho máy ảo ngủ qua nửa đêm, đánh thức: ngày đổi ngay.

## 6. Việc của CaramOS Looks sau khi plugin có `today-1`

- `engine.XFCE_SLOT_FEATURES["today"] = "today-1"`, để trang Hôm nay hiện trên Xfce.
- Thanh kiểu Windows trên Xfce có `caramos-today` (id 241) ở đầu khi chọn module `today`. Việc này thuộc phần bố cục
  thanh trong `xfce.py`, do người làm phần thanh tác vụ đảm nhận.
- Ghi `lunar` và `weekday` theo `engine.today_options`, chỉ khi khác mặc định; gỡ đi khi về mặc định hay khi bỏ module.
- CSS cho `#caramos-today-day` và `#caramos-today-lunar`, lấy màu `TEXT` và `SUBTEXT` như trên Cinnamon.
