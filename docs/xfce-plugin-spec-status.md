# Đặc tả cho plugin C: Khay và trạng thái trên Xfce

Khối 4 của `docs/building-blocks-gap.md` thêm phần "Khay và trạng thái" (`status`). Trên Cinnamon, CaramOS Looks tự
làm phần này, bằng CSS và các bản vá của bản chép Control Center. Trên Xfce, các biểu tượng trạng thái do nút Control
Center vẽ. Nút đó nằm trong plugin `caramos-control-center` của gói `xfce4-caramos-plugin`, viết bằng C từ bản 2.0.0
(`src/control-center/cc-indicator.c`). CaramOS Looks không sửa plugin. Tài liệu này nói plugin cần có gì để CaramOS
Looks dùng được.

Đặc tả này viết cho bản C (2.0.0 trở đi). Bản Python 1.x (CaramOS đến 1.5.4.x) giữ nguyên: trên máy chạy bản đó,
CaramOS Looks ẩn các lựa chọn của phần này trên Xfce, như các lựa chọn `"xfce": false` hôm nay.

## 1. Cách CaramOS Looks báo cho plugin

**Nơi ghi.** Mỗi lựa chọn là một thuộc tính xfconf của chính plugin, trong kênh `xfce4-panel`:
`/plugins/plugin-<id>/<tên>`. `<id>` là số của plugin `caramos-control-center` trên thanh. Đây là chỗ mọi plugin Xfce
lưu thiết lập (`xfce_panel_plugin_get_property_base`).

**Cách đọc.** Plugin nối mỗi thuộc tính vào một thuộc tính GObject của `CcIndicator` bằng `xfconf_g_property_bind`.
Khi CaramOS Looks ghi bằng `xfconf-query`, nút đổi ngay, không cần chạy lại thanh tác vụ.

**Khi thiếu.** Thiếu thuộc tính nào thì dùng giá trị mặc định ở bảng dưới. Mặc định là hình dáng của nút hôm nay. Máy
chưa từng mở CaramOS Looks không thấy gì khác.

**Báo là đã có.** Gói cài thêm tệp `/usr/share/xfce4-caramos-plugin/features`, mỗi dòng một tên. Bản có đặc tả này ghi
dòng `status-1`. CaramOS Looks đọc tệp đó: có `status-1` thì hiện các lựa chọn trên Xfce, không có thì ẩn. Sau này có
thêm tính năng thì thêm dòng, ví dụ `status-2`, `appname-1`.

## 2. Các thuộc tính

| Thuộc tính xfconf | Kiểu | Giá trị | Mặc định (như hôm nay) |
|---|---|---|---|
| `show-network` | bool | | `true` |
| `show-volume` | bool | | `true` |
| `show-bluetooth` | string | `never`, `on` (khi Bluetooth bật), `connected` (khi có thiết bị đang nối) | `never` |
| `show-vpn` | string | `active` (khi VPN đang nối), `never` | `active` |
| `show-mic` | string | `active` (khi có ứng dụng đang ghi âm), `never` | `active` |
| `volume-percent` | bool | số % cạnh biểu tượng âm lượng | `false` |
| `battery-percent` | string | `always`, `low` (chỉ khi pin yếu hoặc đang sạc), `never` (chỉ biểu tượng), `only` (chỉ số) | `always` |
| `battery-charging` | string | `icon` (biểu tượng có tia sét), `green`, `bolt`, `green_bolt` | `icon` |
| `battery-low` | string | `none`, `orange`, `red` | `none` |
| `battery-low-at` | uint | 10–40 (%) | `20` |
| `notify-count` | string | `number`, `pill`, `bell` | `number` |
| `notify-summary` | bool | | `false` |

Giá trị lạ (chữ sai, số ngoài khoảng) thì dùng mặc định. Không báo lỗi lên màn hình.

## 3. Cách vẽ

**Không đổi:**
- Thứ tự các biểu tượng: yên lặng, USB, mạng, VPN, micro, âm lượng, pin (`children[]` trong `cc_indicator_init`).
- Cỡ 16 px và lớp `caramos-cc-panel-icon`.

**Hiện hay ẩn:**
- `show-network = false` ẩn `network_icon`. Chữ khi trỏ chuột vào nút vẫn nói tình trạng mạng.
- `show-volume = false` ẩn `volume`. Lăn chuột trên nút vẫn đổi âm lượng.
- `show-bluetooth`: thêm một biểu tượng `bluetooth-active-symbolic` sau VPN, theo `CcBluetoothBackend` (`powered`, và
  thiết bị đang nối trong `devices`). `never` thì không tạo biểu tượng đó.
- `show-vpn = never` và `show-mic = never` ẩn hẳn hai biểu tượng đó.

**Âm lượng.** `volume-percent = true` thêm một nhãn sau biểu tượng âm lượng.
- Nhãn có lớp `caramos-cc-panel-volume`, chữ là `"%d%%"` theo mức của thiết bị ra.
- Tắt tiếng thì nhãn ghi `0%`.
- Nhãn đổi cùng lúc với biểu tượng (`cc_indicator_update`).

**Pin, số %:**
- `battery-percent = always`: như hôm nay.
- `low`: số chỉ hiện khi `percentage < battery-low-at` hoặc `charging`.
- `never`: ẩn `battery_label`.
- `only`: ẩn `battery_icon`, số luôn hiện.

**Pin, đang sạc:**
- `icon`: như hôm nay. Biểu tượng `battery->icon` đã có tia sét.
- `green`: thêm lớp `caramos-cc-battery-charging` vào `battery_box` khi `charging`.
- `bolt`: thêm một tia sét nhỏ (10 px) sau số, chỉ khi `charging`. Ảnh `caramos-cc-bolt-symbolic.svg` đi kèm gói
  (`data/icons/hicolor/scalable/status/`). Biểu tượng pin khi đó dùng hình không có tia sét: bỏ `-charging` khỏi tên.
- `green_bolt`: cả hai.

**Pin yếu:**
- `none`: không thêm gì.
- `orange`: lớp `caramos-cc-battery-low` khi `percentage < battery-low-at` và không sạc.
- `red`: như `orange`. Thêm nữa, khi `percentage < battery-low-at / 2`, dùng lớp `caramos-cc-battery-critical` thay cho
  `caramos-cc-battery-low`.

**Plugin chỉ gắn lớp, không tô màu.** Màu do CSS của CaramOS Looks quyết định:
- xanh: `@success_color`;
- cam: `#e8930c`;
- đỏ: `@error_color`.

`data/style.css` của plugin không tô ba lớp này, để theme và CaramOS Looks tô.

**Thông báo.** Xfce hôm nay chỉ có biểu tượng "yên lặng". Phần này là mới.
- Số thông báo chưa đọc lấy từ nhật ký của `xfce4-notifyd`. Trên Ubuntu 24.04, `xfce4-notifyd` 0.9.x giữ nhật ký trong
  `$XDG_CACHE_HOME/xfce4/notifyd/`. **Thử**: tên tệp, cách nó đánh dấu "đã đọc", và có tín hiệu D-Bus khi đổi hay
  không. Không có tín hiệu thì theo dõi tệp bằng `GFileMonitor`, không hỏi định kỳ.
- `notify-count = number`: khi có thông báo chưa đọc, hiện chuông `preferences-system-notifications-symbolic` và số.
  Số nằm trong nhãn lớp `caramos-cc-notify-count`.
- `pill`: thay chuông và số bằng nhãn "%d thông báo mới". Lớp `caramos-cc-notify-pill`. Chữ qua gettext, domain
  `caramos-control-center`.
- `bell`: chỉ chuông, không số.
- `notify-summary = true`: một cửa sổ nhỏ không viền nổi ngay trên thanh, bên phải, ghi "%d thông báo mới". Lớp
  `caramos-cc-notify-summary`. Bấm vào thì mở bảng Control Center ở phần thông báo. Đọc hết thì cửa sổ tự ẩn. Tắt
  thông báo ("yên lặng") cũng ẩn nó.

Không chặn vòng lặp chính của thanh tác vụ (README của gói): đọc nhật ký bất đồng bộ.

## 4. Tên CSS mới

| Lớp | Gắn vào | Khi nào |
|---|---|---|
| `caramos-cc-panel-volume` | nhãn % âm lượng | `volume-percent = true` |
| `caramos-cc-battery-charging` | `battery_box` | đang sạc, `battery-charging` là `green` hoặc `green_bolt` |
| `caramos-cc-battery-low` | `battery_box` | pin yếu, `battery-low` khác `none` |
| `caramos-cc-battery-critical` | `battery_box` | dưới nửa mức yếu, `battery-low = red` |
| `caramos-cc-notify-count` | nhãn số thông báo | `notify-count = number` |
| `caramos-cc-notify-pill` | nhãn "N thông báo mới" | `notify-count = pill` |
| `caramos-cc-notify-summary` | cửa sổ nổi | `notify-summary = true` |

Ba lớp của `battery_box` cũng dùng được trên nhãn và biểu tượng bên trong (`.caramos-cc-battery-low label`), nên
CSS tô được cả số lẫn biểu tượng.

## 5. Test

Thêm vào `tests/` của gói (C, chạy bằng `make -C src check`):

**Bảng giá trị → hiện/ẩn.** Một hàm thuần nhận `CcBattery`, thiết lập pin và mức yếu, trả về những gì hiện và lớp nào
được gắn. Test hàm đó với:
- 100 %, không sạc;
- 15 %, không sạc (yếu);
- 8 %, không sạc (dưới nửa mức yếu);
- 50 %, đang sạc;
- không có pin (`present = FALSE`).

**Thuộc tính.** Ghi giá trị lạ, kiểm là dùng mặc định.

**Xfconf.** Dưới `xvfb` và `xfconfd` (đã có trong test hôm nay): ghi
`/plugins/plugin-<id>/battery-percent = never`, kiểm `battery_label` ẩn mà không tạo lại nút.

## 6. Thử trên máy ảo

Thử trên bản Xfce mới nhất, ở 1366x768 và 1920x1080.

- **Pin giả:**
  - `upower` không có pin trong máy ảo. Dùng `umockdev` hoặc một dịch vụ `org.freedesktop.UPower` giả trên session
    bus như test của gói, rồi đổi mức 100 → 15 → 8 và bật tắt sạc.
  - Chụp nút ở mỗi bước, với `battery-low = red` và `battery-charging = green_bolt`.
- **Âm lượng:** `volume-percent = true`. Đổi âm lượng bằng phím, kiểm số đổi theo.
- **Thông báo:** `notify-send` ba lần. Kiểm chuông có số 3, rồi `pill`, rồi `notify-summary`. Mở bảng, đọc hết, kiểm
  cửa sổ nổi ẩn.
- **Máy chưa có các thuộc tính:** nút y như bản 2.0.0.

## 7. Việc của CaramOS Looks sau khi plugin có `status-1`

- Module `status/caramos` có các lựa chọn ở bảng 2, cùng tên nhưng dùng gạch dưới (`battery_percent`...).
- `xfce.py` ghi chúng vào `/plugins/plugin-<id>/` (tìm `<id>` theo tên plugin, như `xfce_layout` đã làm).
- CSS Xfce của module tô các lớp ở bảng 4.
- Giao diện riêng ("CaramOS cổ điển") gỡ các thuộc tính đó, nút về như cũ.
