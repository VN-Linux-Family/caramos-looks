# Đặc tả cho plugin C: bảng ứng dụng chỉnh được trên Xfce

Khối 7 của `docs/building-blocks-gap.md` cho chỉnh menu Start: kiểu lưới hay danh sách, số cột, cỡ biểu tượng, chỗ mở,
cỡ bảng, hàng "Mở gần đây", cách nhóm, kiểu chọn, viền, độ trong.

Trên Xfce, kiểu CaramOS mới dùng bảng ứng dụng viết bằng C:
- plugin `caramos-launcher` trong `xfce4-caramos-plugin`, CaramOS PR #199;
- mã ở `src/launcher/`: `ln-window.c`, `ln-model.c`, `ln-plugin.c`;
- hôm nay mọi thứ cố định trong `ln-window.h`: `LN_WIDTH` 624, `LN_HEIGHT` 656, `LN_COLS` 5, `LN_RECENT` 5, bo góc 24.

Tài liệu này nói plugin cần thêm gì để CaramOS Looks chỉnh được nó. Whisker (kiểu cổ điển và các kiểu khác) thì CaramOS
Looks chỉnh bằng XML, không cần tài liệu này.

Cách báo cho CaramOS Looks qua tệp `features` như `docs/xfce-plugin-spec-status.md` (mục 1). Bản có đặc tả này ghi dòng
`launcher-1`.

## 1. Các thuộc tính

Plugin đã đọc thiết lập dưới `/plugins/plugin-<id>` (`button-icon`, `recent`). Thêm các thuộc tính sau, cùng chỗ. Mặc
định là bảng như hôm nay:

| Thuộc tính | Kiểu | Giá trị | Mặc định |
|---|---|---|---|
| `view` | string | `grid`: lưới biểu tượng; `list`: danh sách chữ | `grid` |
| `columns` | uint | 1–8 | `5` ở `grid`, `1` ở `list` (từ `launcher-3`; CaramOS Looks luôn ghi số cột của `list`) |
| `icon-size` | uint | 0 (chỉ chữ, chỉ khi `list`), 16, 24, 32, 48, 64 | `48` ở `grid`, `24` ở `list` |
| `place` | string | `corner`: cạnh nút Start, cách mép và thanh 8 px; `center`: giữa màn hình | `corner` |
| `size` | string | `small` (0,85 lần), `normal`, `large` (1,2 lần), so với 624 x 656 | `normal` |
| `show-recent` | bool | hàng "Mở gần đây" | `true` |
| `groups` | string | `folders`: thư mục theo nhóm; `sidebar`: cột nhóm bên trái; `flat`: không nhóm | `folders` |
| `opacity` | uint | 60–100 (%) | `100` |

**Giá trị lạ:** dùng mặc định.

**Cỡ bảng không vượt màn hình.** Với `large` mà màn hình thấp (1366x768), chiều cao bảng là
`min(656 x 1,2, cao màn hình − thanh − 2 x 8)`.

**Đọc ngay khi đổi.** Plugin theo dõi các thuộc tính này như đang theo dõi `button-icon` (`property-changed`). Bảng đang
mở thì đóng lại và dựng lại. Bảng đang đóng thì dựng lại ngay. Lần mở sau chỉ việc hiện ra, như hôm nay.

## 2. Cách vẽ

**`grid`:** như hôm nay, với số cột và cỡ biểu tượng mới.
- Ô rộng `(chiều rộng bảng − 2 x 12 − 12) / columns`.
- Tấm thư mục (4 biểu tượng con) lớn theo `icon-size`, thay cho 48 px cố định.

**`list`:** mỗi ứng dụng một dòng: biểu tượng `icon-size` (không có khi 0), rồi tên.
- `columns` là số cột dòng.
- Với `groups = folders`, mỗi nhóm là một dòng tiêu đề (lớp `caramos-ln-title`). Ứng dụng của nhóm chảy theo cột bên
  dưới. Chủ dự án muốn giữ nhóm ở mọi menu (15/12).

**`sidebar`:** một cột bên trái liệt kê các nhóm (lớp `caramos-ln-sidebar`). Bấm một nhóm thì phần bên phải chỉ hiện
nhóm đó. "Mở gần đây" là mục đầu.

**`flat`:** mọi ứng dụng theo bảng chữ cái, không thư mục. CaramOS Looks chỉ cho chọn ở "Nâng cao".

**Tìm kiếm:** luôn là một danh sách phẳng, như hôm nay.

**`opacity`:** độ đục của nền bảng (lớp `.caramos-ln`). Plugin nhân nó vào màu nền trong `launcher.css`, và thêm lớp
`opaque` khi bằng 100, như lớp `opaque` đang có.

**Màu, viền, kiểu chọn và phông** do CSS của CaramOS Looks quyết định, trên các lớp đã có:
- `.caramos-ln`;
- `button.caramos-ln-tile`, `.selected`;
- `.caramos-ln-search`;
- `.caramos-ln-line`.

Plugin không thêm thuộc tính cho chúng. Hai lớp mới là `caramos-ln-list` (bảng ở kiểu `list`) và `caramos-ln-sidebar`.
CSS của CaramOS Looks dùng chúng để nhắm riêng từng kiểu.

## 3. Test

Thêm vào `tests/` của gói. Đã có `tests/fixtures/launcher/` với các tệp `.desktop` và thư mục giả.

**Hàm thuần:**
- Hàm tính cỡ bảng và cỡ ô từ thuộc tính và cỡ màn hình. Test với `small`, `normal`, `large` ở 1366x768 và 1920x1080,
  và `columns` 1, 5, 8.
- Hàm sắp ứng dụng cho `folders`, `sidebar`, `flat` từ model giả. Kiểm thứ tự và nhóm, nhóm CaramOS đứng đầu như hôm nay.

**Dưới `xvfb`:** ghi `view = list`, `columns = 3`. Kiểm bảng dựng lại với ba cột mà không tạo lại plugin.

## 4. Thử trên máy ảo

Thử trên bản Xfce mới nhất, ở 1366x768 và 1920x1080. Với mỗi bộ dưới đây: mở bảng, chụp, gõ tìm "fi", chụp.
- mặc định;
- `view = list` + `groups = folders`;
- `columns = 7` + `icon-size = 32`;
- `place = center` + `size = large`;
- `groups = sidebar`;
- `show-recent = false`;
- `opacity = 80` (cần compositor của xfwm4, bật sẵn).

## 5. Việc của CaramOS Looks sau khi plugin có `launcher-1`

- Các module menu Start dùng bảng ứng dụng C trên Xfce (kiểu CaramOS mới) ghi thuộc tính ở mục 1 theo lựa chọn của khối
  7.
- `select` (tô nền hay viền màu nhấn) và `border` viết bằng CSS trên các lớp ở mục 2.
- Giao diện riêng ("CaramOS cổ điển") dùng Whisker. Bảng ứng dụng C không có trên thanh, nên không cần gỡ gì.
- Chưa có `launcher-1`: các lựa chọn của khối 7 ẩn trên Xfce khi menu là bảng ứng dụng C, như `"xfce": false` hôm nay.
