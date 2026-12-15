# Đặc tả cho plugin C: đồng hồ có ngày âm trên Xfce

Khối 5 của `docs/building-blocks-gap.md` cho chỉnh đồng hồ: 12 hay 24 giờ, giây, kiểu ngày, ngày âm, chuỗi riêng.

Trên Xfce, đồng hồ của thanh tác vụ là của plugin `caramos-control-center` (`src/control-center/cc-clock.c`, ticket
H-1178), vì plugin clock của Xfce không có ngày âm.
- **Không bật ngày âm:** CaramOS Looks dùng plugin clock của Xfce, chỉnh qua XML (`digital-time-format`). Plugin C tự ẩn
  đồng hồ của nó khi thanh có plugin clock (`CcPanelClock`). Trường hợp này không cần sửa plugin.
- **Bật ngày âm:** đồng hồ phải là của plugin C. Tài liệu này nói plugin cần thêm gì để đồng hồ đó nhận định dạng của
  CaramOS Looks.

Đặc tả viết cho bản C (2.0.0 trở đi). Cách ghi, cách đọc và tệp `features` như `docs/xfce-plugin-spec-status.md` (mục 1).
Bản có đặc tả này ghi dòng `clock-1`.

## 1. Các thuộc tính

Thuộc tính xfconf của plugin, kênh `xfce4-panel`, `/plugins/plugin-<id>/<tên>`:

| Thuộc tính | Kiểu | Giá trị | Mặc định (như hôm nay) |
|---|---|---|---|
| `clock-format` | string | chuỗi định dạng của `g_date_time_format`, tối đa 40 ký tự | `""`: chữ của `cc_time_label` như hôm nay |
| `clock-lunar` | string | `none`; `short` ("8/11 âm"); `long` ("mùng 8 tháng 11") | `none` |
| `clock-seconds` | bool | đồng hồ chạy theo giây | `false` |

CaramOS Looks dựng `clock-format` từ các lựa chọn `hours`, `seconds`, `date` hoặc `custom`, ví dụ `%a %d/%m  %H:%M`.
Plugin không tự hiểu các lựa chọn đó. Nó chỉ nhận chuỗi.

**Giá trị lạ:**
- Chuỗi rỗng, dài quá 40 ký tự, hoặc làm `g_date_time_format` trả về `NULL`: dùng mặc định.
- Ký tự xuống dòng thì bỏ đi.

## 2. Cách vẽ

**Chữ trên nút:**
- `clock-format` khác rỗng: chữ là `g_date_time_format (now, clock-format)`.
- Có ngày âm: nối thêm sau một khoảng trắng:
  - `short`: `"%d/%d âm"` (ngày/tháng âm);
  - `long`: chữ như dòng âm lịch, bỏ phần năm ("mùng 8 tháng 11", "15 tháng Chạp").
- Ngày âm ở một nhãn riêng, lớp `caramos-cc-clock-lunar`, để CSS tô nhạt hơn như trên Cinnamon. Mùng 1 và rằm thêm lớp
  `caramos-cc-clock-lunar-mark`, để CaramOS Looks tô cam.
- Ngôn ngữ không phải tiếng Việt: `short` là `"%d/%d"`, `long` là "day %d of month %d".

**Chữ khi trỏ chuột:** không đổi (`cc_long_date` và dòng âm lịch đầy đủ).

**Nhịp:**
- `clock-seconds = true`: cập nhật mỗi giây, cũng tính theo đầu giây như `cc_clock_update` đang tính theo đầu phút.
- Tắt thì giữ nhịp phút.
- Sau khi máy thức dậy vẫn cập nhật ngay (`PrepareForSleep`).

**Phông và đậm:** plugin không làm gì. CaramOS Looks dùng CSS trên `#clock-button label`, tên mà `panel-islands.css` đã
dùng.

## 3. Test

Thêm vào `tests/` của gói (C, `make -C src check`):

**Hàm thuần.** Một hàm nhận `GDateTime`, `clock-format`, `clock-lunar` và ngôn ngữ, trả về hai chuỗi (giờ, âm). Test với:
- chuỗi rỗng: bằng `cc_time_label`;
- `%H:%M:%S`;
- `%I:%M %p`;
- chuỗi 41 ký tự: về mặc định;
- ngày mùng 1, ngày rằm (có `mark`), ngày thường;
- tiếng Anh.

**Xfconf.** Dưới `xvfb` và `xfconfd`: ghi `clock-seconds = true`, kiểm nhịp đổi mà không tạo lại nút.

## 4. Thử trên máy ảo

Thử trên bản Xfce mới nhất, ở 1366x768 và 1920x1080:
- `clock-format = "%a %d/%m  %H:%M"`, `clock-lunar = short`. Chụp thanh.
- Đổi đồng hồ máy ảo sang ngày rằm, kiểm số âm màu cam (lớp `caramos-cc-clock-lunar-mark`, CSS của CaramOS Looks).
- `clock-seconds = true`: ghi màn hình 5 giây, kiểm số giây chạy đều.
- Gỡ hết thuộc tính: chữ về như bản 2.0.0.

## 5. Việc của CaramOS Looks sau khi plugin có `clock-1`

- Bật ngày âm trên Xfce:
  - bỏ plugin clock của Xfce khỏi thanh, để đồng hồ của plugin C hiện;
  - ghi ba thuộc tính trên.
- Tắt ngày âm: dùng plugin clock của Xfce (XML), gỡ ba thuộc tính.
- Chưa có `clock-1`: lựa chọn `lunar` của khối 5 ẩn trên Xfce. Các lựa chọn khác vẫn có, qua plugin clock của Xfce.
