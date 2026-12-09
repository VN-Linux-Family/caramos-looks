# caramos-looks

Kiểu giao diện của [CaramOS](https://github.com/VN-Linux-Family/CaramOS) và ứng dụng **Tùy biến**.

Mỗi phần của màn hình là một module riêng: thanh tác vụ, thanh trên, nút Start, menu Start, Control Center, ô "Hôm nay", đồng hồ, cửa sổ, icon, con trỏ chuột, hình nền, trình quản lý tệp. Mỗi phần chọn một module, rồi chỉnh tùy chọn của module đó.

Kiểu chọn nhanh (macOS, Windows, Unity xưa...) chỉ chọn sẵn module cho mọi phần. Chọn xong vẫn đổi từng phần được. Ví dụ giữ thanh tác vụ kiểu Windows mà vẫn bật thanh trên.

Bản này đang thử trên Cinnamon của CaramOS 1.5, chưa có trong bản phát hành.

## Trong repo có gì

| Thư mục | Nội dung |
|---|---|
| `look/engine.py` | Đọc module và kiểu chọn nhanh, dựng stylesheet và bố cục panel |
| `look/apply.py` | Đổi phiên Cinnamon sang bố cục đó: panel, applet, theme, icon, con trỏ, hình nền |
| `look/customize.py` | Ứng dụng Tùy biến (GTK 4, libadwaita). Mọi màn hình dựng từ `module.json` |
| `look/modules/<phần>/<mã>/` | Các module |
| `look/presets/` | Kiểu chọn nhanh |
| `look/launchpad.js`, `look/winstart.js` | Bảng ứng dụng toàn màn hình và menu Start kiểu Windows 11, chạy trong Cinnamenu |
| `look/caramos-today/` | Applet "Hôm nay" (ngày dương, ngày âm) ở đầu trái thanh tác vụ |
| `look/cc-tahoe/` | Hình kính cho Control Center kiểu macOS |
| `look/extension/` | Extension Cinnamon nạp stylesheet của các module |
| `applets/` | Applet cài vào thư mục applet của Cinnamon (tên ứng dụng trên thanh trên) |
| `assets/` | Logo khế, ảnh gốc của logo nút Start, hình nền |
| `tools/build.py` | Dựng thư mục cài `dist/look` |
| `tests/` | Kiểm tra module, kiểu chọn nhanh, mọi giá trị tùy chọn |

## Dựng và kiểm tra

Cần Python 3, Pillow và pytest (`sudo apt install python3-pil python3-pytest`).

```bash
make build   # ra dist/look và dist/applets
make test    # dựng rồi chạy test
```

## Thử trên máy CaramOS

```bash
make build
mkdir -p ~/.local/share/caramos
cp -r dist/look ~/.local/share/caramos/
cp -r dist/applets/* ~/.local/share/cinnamon/applets/
python3 ~/.local/share/caramos/look/customize.py          # mở Tùy biến
python3 ~/.local/share/caramos/look/engine.py preset mac-light   # hoặc đổi thẳng
python3 ~/.local/share/caramos/look/engine.py preset caramos     # trả về giao diện CaramOS
```

Lần đổi đầu tiên lưu cài đặt riêng của bạn vào `~/.local/share/caramos/look/orig.json`. Kiểu `caramos` đặt lại đúng các cài đặt đó.

Theme cửa sổ, bộ icon và con trỏ kiểu macOS và Windows (`caramos-mactahoe-*`, `caramos-fluent-*`) chưa nằm trong repo này. Chúng được dựng từ các fork của VN-Linux-Family, nhánh `caramos`, ở bước sau. Thiếu chúng, module cửa sổ và icon tương ứng không đổi được theme.

## Viết một module

Một module là một thư mục `look/modules/<phần>/<mã>/` có `module.json`:

```json
{
  "schema": 1,
  "slot": "taskbar",
  "id": "dock",
  "name": {"vi": "Dock", "en": "Dock"},
  "description": {"vi": "Dock nổi ở giữa đáy màn hình", "en": "..."},
  "options": [
    {"key": "icon", "type": "int", "label": {"vi": "Cỡ icon"}, "default": 48, "min": 32, "max": 64, "step": 4, "unit": "px"},
    {"key": "glass", "type": "choice", "label": {"vi": "Nhấn góc (viền kính 3D)"}, "default": "soft",
     "choices": [{"value": "none", "label": {"vi": "Không"}}, {"value": "soft", "label": {"vi": "Nhẹ"}}]}
  ],
  "css": "style.css"
}
```

- Kiểu tùy chọn: `int`, `switch`, `choice`, `color`, `image` (chọn tệp trong `folder`), `file`. `"advanced": true` đưa tùy chọn vào mục nâng cao.
- `default` có thể là `{"light": ..., "dark": ...}`.
- `css` (stylesheet Cinnamon) và `gtk` (CSS GTK 3 cho tệp `~/.config/gtk-3.0/gtk.css`) là mẫu. Mọi tệp `*.in` khác trong thư mục cũng là mẫu, dựng ra cạnh stylesheet (`@ASSETS@`).
- Phần thanh tác vụ và thanh trên có `layout` (applet ở trái, giữa, phải, theo tên trong `ITEMS` của `engine.py`) và `panel` (chiều cao, cỡ icon từng vùng).
- Module cửa sổ có `set` (theme, phông) và `palette` (màu dùng chung cho mọi mẫu).

Cú pháp mẫu:

- `@tên@`: giá trị tùy chọn, màu trong `palette`, hoặc `ASSETS`, `THEMEDIR`, `VARIANT`.
- `@{ biểu thức }@`: số, chuỗi, `+ - * / // %`, so sánh, `and`/`or`/`not`, `x if c else y`, `rgba(màu, độ trong)`, `min`, `max`, `round`, `int`.
- Dòng `/*@if biểu thức@*/`, `/*@else@*/`, `/*@end@*/` giữ hoặc bỏ các dòng ở giữa.

Test dựng mọi module với mọi giá trị của từng tùy chọn, ở cả sáng và tối. Mẫu nào còn sót `@...@` hoặc vẽ ra SVG hỏng thì test đỏ.

## Không đưa vào repo

Logo Apple, logo Windows, icon Finder, icon App Store, phông SF và Segoe. Kiểu giao diện chỉ giống cách bố trí. Logo trên nút Start luôn là khế của CaramOS. Test có danh sách tên bị cấm, gặp là đỏ.

## Giấy phép

GPL-3.0, như CaramOS. Logo khế và hình nền thuộc dự án CaramOS, dùng cùng giấy phép.

---

## English

CaramOS looks and the **Customize** app. Every part of the desktop (taskbar, top bar, Start button and menu, Control Center, windows, icons, cursor, wallpaper, file manager) is a module with its own `module.json`, stylesheet templates and options. Presets (macOS-like, Windows-like, classic Unity) only pick modules; any part can be changed afterwards.

`make build` creates `dist/look` (installed to `~/.local/share/caramos/look`); `make test` builds and checks every module, preset and option value. Window themes, icon packs and cursors for the macOS and Windows looks will come from VN-Linux-Family forks (branch `caramos`). No Apple or Windows logos, and no SF or Segoe fonts, are ever shipped. Licence: GPL-3.0.
